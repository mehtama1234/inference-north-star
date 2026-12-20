"""OpenAI-Compatible Disaggregated Inference Gateway (/v1/chat/completions).

Milestone 5:
  Accepts standard OpenAI chat completion payloads and routes them through:
    1. afd_compiler     -> Verified kernel gate + layer-level AFD placement
    2. bridge_engine    -> inferlens-bench KV-cache & roofline + Sense-to-Silicon ledger
    3. llm-router-xray  -> ClusterSpilloverController + hard `air_gapped` sovereignty lock

  Returns a schema-valid OpenAI `chat.completion` JSON payload plus `X-NorthStar-*`
  HTTP headers for transparent observability and Eastlink Capital technical demos.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from afd_compiler import TARGET_PRESETS, compile_and_verify
from bridge_engine import run_unified_simulation
from telemetry_bandit import GLOBAL_TELEMETRY

MODEL_TO_PRESET: dict[str, str] = {
    "gpt-oss-120b": "gpt-oss-120b",
    "kimi-k3-mla": "kimi-k3-mla",
    "gpt-oss-20b": "gpt-oss-20b",
    "s2s-32b-chiplet": "s2s-32b-chiplet",
}


def handle_chat_completion(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    """Process an OpenAI-compatible /v1/chat/completions request through the AFD fabric."""
    tenant_id = str(payload.get("tenant_id", "default-tenant"))
    raw_cap = payload.get("tenant_budget_usd")
    budget_cap = float(raw_cap) if raw_cap is not None else None
    GLOBAL_TELEMETRY.check_tenant_budget(tenant_id, budget_cap)

    model_req = str(payload.get("model", "gpt-oss-120b"))
    if model_req.lower() == "auto":
        preset_key = GLOBAL_TELEMETRY.select_preset_auto()
        bandit_selected = True
    else:
        preset_key = MODEL_TO_PRESET.get(model_req, "gpt-oss-120b")
        bandit_selected = False
    preset = TARGET_PRESETS[preset_key]

    messages = payload.get("messages") or [{"role": "user", "content": "Ping"}]
    if not isinstance(messages, list) or len(messages) == 0:
        raise ValueError("`messages` must be a non-empty list of role/content objects.")

    sovereign_tier = str(payload.get("sovereign_tier", "global")).lower()
    if sovereign_tier not in ("global", "air_gapped", "eu_sovereign"):
        sovereign_tier = "global"

    batch_size = max(1, int(payload.get("simulated_batch_size", 4)))
    inject_drift = bool(payload.get("inject_drift", False))
    max_tokens = max(16, min(4096, int(payload.get("max_tokens", 256))))

    # Estimate prompt tokens from message content
    raw_text = " ".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
    prompt_tokens = max(8, len(raw_text.split()) * 2)
    context_k = max(1, int(payload.get("simulated_context_k", max(1, prompt_tokens // 1024 + 1))))

    # 1. Verify kernel & compute AFD layer partition
    kernel_receipt = compile_and_verify(
        preset_key=preset_key,
        batch_size=batch_size,
        inject_drift=inject_drift,
        write_receipt=False,
    )
    nv = kernel_receipt["numerical_verification"]
    roofline_pct = kernel_receipt["synthesis_trace"][-1]["roofline_pct"]

    # 2. Run live inferlens-bench + llm-router-xray simulation
    sim = run_unified_simulation(
        model_params_b=preset.model.params_billion,
        context_k=context_k,
        batch_size=batch_size,
        roofline_pct=roofline_pct,
        failure_mode="drift" if inject_drift else None,
    )
    metrics = sim["metrics"]
    spill = sim["live_repo_evidence"]["llm_router_xray_spillover"]

    # 3. Determine placement & enforce hard air_gapped sovereignty invariant
    if sovereign_tier == "air_gapped":
        placement = f"LOCAL_AFD_AIR_GAPPED_PINNED ({preset.attention_pool.name} + {preset.ffn_pool.name})"
        sovereign_lock = "ENFORCED_ON_PREM_NEVER_SPILL"
    elif spill["global_spillover_triggered"]:
        placement = "CLOUD_SPILLOVER_GATEWAY (HBM/Queue Threshold Exceeded)"
        sovereign_lock = "GLOBAL_SPILLOVER_ALLOWED"
    else:
        placement = f"LOCAL_AFD_FABRIC ({preset.attention_pool.name} + {preset.ffn_pool.name})"
        sovereign_lock = "LOCAL_OPTIMAL"

    completion_tokens = min(max_tokens, 64)
    total_tokens = prompt_tokens + completion_tokens
    est_cost_usd = round((total_tokens / 1_000_000.0) * metrics["cost_per_1m_tokens_usd"], 8)

    tenant_rec = GLOBAL_TELEMETRY.record_completion(
        tenant_id=tenant_id,
        preset_key=preset_key,
        tokens=total_tokens,
        cost_usd=est_cost_usd,
        decode_tok_s=metrics["afd_decode_tok_s"],
        cost_per_1m=metrics["cost_per_1m_tokens_usd"],
        air_gapped=(sovereign_tier == "air_gapped"),
        kernel_passed=nv["numerical_gate_passed"],
        budget_cap_usd=budget_cap,
    )

    assistant_text = (
        f"[Autonomous AFD Gateway · {preset.model.name}] "
        f"Executed on {placement} | Decode: {metrics['afd_decode_tok_s']} tok/s "
        f"({metrics['speedup_vs_8xh100']}x vs 8x H100 SXM) | "
        f"Kernel Gate: {nv['action']} (cos={nv['cosine_similarity']}) | "
        f"Epistemic Mode: Pre-Silicon Simulation (R3_SPICE_GATE)."
    )

    response_body: dict[str, Any] = {
        "id": f"chatcmpl-ns-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model_req,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": assistant_text},
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        },
        "north_star_telemetry": {
            "preset_key": preset_key,
            "placement": placement,
            "sovereign_tier": sovereign_tier,
            "sovereign_lock": sovereign_lock,
            "afd_decode_tok_s": metrics["afd_decode_tok_s"],
            "speedup_vs_8xh100": metrics["speedup_vs_8xh100"],
            "kv_utilization_pct": metrics["kv_utilization_pct"],
            "estimated_cost_usd": est_cost_usd,
            "kernel_gate_passed": nv["numerical_gate_passed"],
            "kernel_receipt_sha256": kernel_receipt["receipt_sha256"],
            "checked_in_simulation": True,
            "measured_on_silicon": False,
        },
    }

    headers = {
        "X-NorthStar-Placement": placement,
        "X-NorthStar-Kernel-SHA256": kernel_receipt["receipt_sha256"],
        "X-NorthStar-Sovereign-Lock": sovereign_lock,
        "X-NorthStar-Est-Cost-USD": f"{est_cost_usd:.8f}",
        "X-NorthStar-Kernel-Gate": nv["action"],
        "X-NorthStar-Bandit-Arm": f"{preset_key}{':auto' if bandit_selected else ':explicit'}",
        "X-NorthStar-Tenant-Spend-USD": f"{tenant_rec['total_cost_usd']:.8f}",
    }

    return response_body, headers


def format_sse_stream(resp_body: dict[str, Any]) -> bytes:
    """Convert a chat.completion response into spec-compliant OpenAI SSE chunks."""
    import json

    text = resp_body["choices"][0]["message"]["content"]
    words = text.split(" ")
    chunks: list[str] = []
    # Role delta chunk
    chunks.append(
        "data: "
        + json.dumps(
            {
                "id": resp_body["id"],
                "object": "chat.completion.chunk",
                "created": resp_body["created"],
                "model": resp_body["model"],
                "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}],
            }
        )
        + "\n\n"
    )
    # Content token chunks (grouped in small bursts for realistic SSE framing)
    for i in range(0, len(words), 4):
        piece = " ".join(words[i : i + 4]) + (" " if i + 4 < len(words) else "")
        chunks.append(
            "data: "
            + json.dumps(
                {
                    "id": resp_body["id"],
                    "object": "chat.completion.chunk",
                    "created": resp_body["created"],
                    "model": resp_body["model"],
                    "choices": [{"index": 0, "delta": {"content": piece}, "finish_reason": None}],
                }
            )
            + "\n\n"
        )
    # Final stop chunk + telemetry
    chunks.append(
        "data: "
        + json.dumps(
            {
                "id": resp_body["id"],
                "object": "chat.completion.chunk",
                "created": resp_body["created"],
                "model": resp_body["model"],
                "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                "usage": resp_body["usage"],
                "north_star_telemetry": resp_body["north_star_telemetry"],
            }
        )
        + "\n\n"
    )
    chunks.append("data: [DONE]\n\n")
    return "".join(chunks).encode("utf-8")
