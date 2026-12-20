"""OpenAI-Compatible Offline Batch Inference Queue (/v1/batches).

Zero-dependency Python 3.12 stdlib implementation of an offline batch queue
for Inference North Star. Each submitted batch invokes the analytical serving
planner (`precision_spec_planner.optimize_serving_plan`) with high-throughput
batch sizing (`batch_size=max(32, len(requests))`, triggering
`COMPUTE_BOUND_BATCH_CUTOFF`), applies a 50% off-peak batch discount against
interactive serving cost, enforces sovereignty locks for `air_gapped` tiers,
and tags all analytical outputs with an explicit epistemic boundary.
"""

from __future__ import annotations

import copy
import hashlib
import json
import threading
import time
import uuid
from typing import Any

from precision_spec_planner import optimize_serving_plan

OFF_PEAK_BATCH_DISCOUNT_RATE: float = 0.50
MIN_OFFLINE_BATCH_SIZE: int = 32
DEFAULT_MODEL_PARAMS_B: float = 120.0
DEFAULT_BATCH_TARGET_TPOT_MS: float = 25.0
SOVEREIGN_LOCK_AIR_GAPPED: str = "ENFORCED_ON_PREM_NEVER_SPILL"
SOVEREIGN_LOCK_STANDARD: str = "MULTI_REGION_ELIGIBLE"

_DEFAULT_PROMPT_TOKENS: int = 128
_DEFAULT_COMPLETION_TOKENS: int = 256


def _estimate_request_tokens(request: dict[str, Any]) -> tuple[int, int]:
    """Deterministically estimate (prompt_tokens, completion_tokens) for a request."""
    body = request.get("body") if isinstance(request.get("body"), dict) else request

    # 1. Prompt tokens
    raw_prompt_tokens = body.get("prompt_tokens", request.get("prompt_tokens"))
    if isinstance(raw_prompt_tokens, int) and not isinstance(raw_prompt_tokens, bool) and raw_prompt_tokens >= 0:
        prompt_tokens = raw_prompt_tokens
    else:
        text_chunks: list[str] = []
        messages = body.get("messages")
        if isinstance(messages, list):
            for msg in messages:
                if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                    text_chunks.append(msg["content"])
        prompt = body.get("prompt")
        if isinstance(prompt, str):
            text_chunks.append(prompt)

        combined = " ".join(text_chunks).strip()
        if combined:
            # ~4 chars per token heuristic with a minimum floor of 16 tokens.
            prompt_tokens = max(16, (len(combined) + 3) // 4)
        else:
            prompt_tokens = _DEFAULT_PROMPT_TOKENS

    # 2. Completion tokens
    raw_completion_tokens = body.get("completion_tokens", request.get("completion_tokens"))
    if (
        isinstance(raw_completion_tokens, int)
        and not isinstance(raw_completion_tokens, bool)
        and raw_completion_tokens >= 0
    ):
        completion_tokens = raw_completion_tokens
    else:
        max_toks = body.get("max_completion_tokens", body.get("max_tokens"))
        if isinstance(max_toks, int) and not isinstance(max_toks, bool) and max_toks > 0:
            completion_tokens = max_toks
        else:
            completion_tokens = _DEFAULT_COMPLETION_TOKENS

    return prompt_tokens, completion_tokens


def _compute_batch_sha256(
    *,
    tenant_id: str,
    model: str,
    sovereign_tier: str,
    requests: list[dict[str, Any]],
) -> str:
    """Compute a deterministic SHA-256 digest of the canonicalized batch payload."""
    canonical_payload = {
        "tenant_id": tenant_id,
        "model": model,
        "sovereign_tier": sovereign_tier,
        "requests": requests,
    }
    encoded = json.dumps(
        canonical_payload,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class BatchQueueManager:
    """Thread-safe manager for OpenAI-compatible offline batch inference jobs."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._batches: dict[str, dict[str, Any]] = {}

    def submit_batch(
        self,
        *,
        tenant_id: str = "default",
        model: str = "gpt-oss-120b",
        requests: list[dict[str, Any]],
        sovereign_tier: str = "global",
    ) -> dict[str, Any]:
        """Submit an offline batch job and return an OpenAI-compatible batch object.

        Raises:
            ValueError: If `requests` is empty, not a list of dicts, or if
                `tenant_id` / `model` is blank.
        """
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must be a non-empty string")
        if not isinstance(requests, list) or len(requests) == 0:
            raise ValueError("requests must be a non-empty list of request dicts")
        for idx, req in enumerate(requests):
            if not isinstance(req, dict):
                raise ValueError(f"requests[{idx}] must be a dict, got {type(req).__name__}")

        planned_batch_size = max(MIN_OFFLINE_BATCH_SIZE, len(requests))
        serving_result = optimize_serving_plan(
            model_params_b=DEFAULT_MODEL_PARAMS_B,
            batch_size=planned_batch_size,
            target_tpot_ms=DEFAULT_BATCH_TARGET_TPOT_MS,
        )
        recommended_plan = serving_result["recommended_plan"]
        if recommended_plan is None:
            raise RuntimeError("No feasible serving plan found for offline batch configuration")

        total_prompt_tokens = 0
        total_completion_tokens = 0
        for req in requests:
            p_tok, c_tok = _estimate_request_tokens(req)
            total_prompt_tokens += p_tok
            total_completion_tokens += c_tok
        total_tokens = total_prompt_tokens + total_completion_tokens

        interactive_cost_per_1m_usd = float(recommended_plan["cost_per_1m_tokens_usd"])
        batch_cost_per_1m_usd = interactive_cost_per_1m_usd * (1.0 - OFF_PEAK_BATCH_DISCOUNT_RATE)

        interactive_estimated_cost_usd = (total_tokens / 1_000_000.0) * interactive_cost_per_1m_usd
        estimated_batch_cost_usd = (total_tokens / 1_000_000.0) * batch_cost_per_1m_usd
        savings_usd = interactive_estimated_cost_usd - estimated_batch_cost_usd

        sovereign_lock = (
            SOVEREIGN_LOCK_AIR_GAPPED
            if sovereign_tier == "air_gapped"
            else SOVEREIGN_LOCK_STANDARD
        )

        now_ts = int(time.time())
        batch_id = f"batch_ns_{uuid.uuid4().hex[:12]}"
        batch_sha256 = _compute_batch_sha256(
            tenant_id=tenant_id,
            model=model,
            sovereign_tier=sovereign_tier,
            requests=requests,
        )

        num_requests = len(requests)
        batch_record: dict[str, Any] = {
            "id": batch_id,
            "object": "batch",
            "endpoint": "/v1/batches",
            "completion_window": "24h",
            "status": "completed",
            "created_at": now_ts,
            "completed_at": now_ts,
            "tenant_id": tenant_id,
            "model": model,
            "sovereign_tier": sovereign_tier,
            "sovereign_lock": sovereign_lock,
            "request_counts": {
                "total": num_requests,
                "completed": num_requests,
                "failed": 0,
            },
            "north_star_batch_plan": {
                "precision": recommended_plan["precision"],
                "effective_speculation": recommended_plan["effective_speculation"],
                "speculation_active": recommended_plan["speculation_active"],
                "reason": recommended_plan["reason"],
                "planned_batch_size": planned_batch_size,
                "num_gpus": recommended_plan["num_gpus"],
                "effective_tpot_ms": recommended_plan["effective_tpot_ms"],
                "system_throughput_tok_s": recommended_plan["system_throughput_tok_s"],
                "interactive_cost_per_1m_tokens_usd": round(interactive_cost_per_1m_usd, 6),
                "batch_discount_pct": round(OFF_PEAK_BATCH_DISCOUNT_RATE * 100.0, 2),
                "batch_cost_per_1m_tokens_usd": round(batch_cost_per_1m_usd, 6),
                "total_prompt_tokens": total_prompt_tokens,
                "total_completion_tokens": total_completion_tokens,
                "total_tokens": total_tokens,
                "interactive_estimated_cost_usd": round(interactive_estimated_cost_usd, 8),
                "estimated_batch_cost_usd": round(estimated_batch_cost_usd, 8),
                "savings_usd": round(savings_usd, 8),
                "sovereign_tier": sovereign_tier,
                "sovereign_lock": sovereign_lock,
                "recommended_plan": recommended_plan,
            },
            "batch_sha256": batch_sha256,
            "epistemic_boundary": {
                "checked_in_simulation": True,
                "measured_on_silicon": False,
            },
        }

        with self._lock:
            self._batches[batch_id] = copy.deepcopy(batch_record)

        return copy.deepcopy(batch_record)

    def get_batch(self, batch_id: str) -> dict[str, Any] | None:
        """Retrieve a submitted batch by ID, or None if not found."""
        with self._lock:
            record = self._batches.get(batch_id)
            return copy.deepcopy(record) if record is not None else None

    def list_batches(self) -> list[dict[str, Any]]:
        """Return all submitted batches in insertion order."""
        with self._lock:
            return [copy.deepcopy(record) for record in self._batches.values()]


GLOBAL_BATCH_QUEUE = BatchQueueManager()
