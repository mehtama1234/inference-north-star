"""Zero-dependency Python 3.12 stdlib Partner Accuracy Evaluation Harness.

Evaluates Champion (BF16 baseline) vs. Candidate (AFD FP8/FP4) across a curated
deterministic 12-prompt benchmark spanning 4 enterprise domains:
  - math
  - code
  - clinical_sovereign
  - json_schema

Enforces the hard production release gate:
  - accuracy_delta_pct <= 1.0
  - json_schema_pass_rate == 100.0

Emits a SHA-256 signed receipt to `evidence/partner_eval_receipt.json` with an
explicit epistemic boundary (`checked_in_simulation=True`, `measured_on_silicon=False`).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"
RECEIPT_FILENAME = "partner_eval_receipt.json"

DOMAINS: tuple[str, ...] = ("math", "code", "clinical_sovereign", "json_schema")

MAX_ACCURACY_DELTA_PCT = 1.0
REQUIRED_JSON_SCHEMA_PASS_RATE = 100.0

BENCHMARK_DATASET: tuple[dict[str, Any], ...] = (
    # --- math (3 tasks) ---
    {
        "task_id": "math-01",
        "domain": "math",
        "prompt": "Calculate (48 * 17) - (13 * 9). Return only the integer.",
        "gold": "699",
        "drifted_candidate": "712",
    },
    {
        "task_id": "math-02",
        "domain": "math",
        "prompt": "Solve for x: 7x + 15 = 99. Return only the integer.",
        "gold": "12",
        "drifted_candidate": "14",
    },
    {
        "task_id": "math-03",
        "domain": "math",
        "prompt": "A cluster processes 2400 tokens/sec across 8 GPUs. What is the per-GPU throughput in tokens/sec? Return only the integer.",
        "gold": "300",
        "drifted_candidate": "300",
    },
    # --- code (3 tasks) ---
    {
        "task_id": "code-01",
        "domain": "code",
        "prompt": "Write a Python one-liner expression using sum() to compute the sum of squares of integers in list nums.",
        "gold": "sum(x * x for x in nums)",
        "drifted_candidate": "sum(x * x for x in nums)",
    },
    {
        "task_id": "code-02",
        "domain": "code",
        "prompt": "What is the time complexity in Big-O notation of binary search on a sorted array of n elements?",
        "gold": "O(log n)",
        "drifted_candidate": "O(log n)",
    },
    {
        "task_id": "code-03",
        "domain": "code",
        "prompt": "In Python 3.12, which stdlib module provides sha256 cryptographic hashing?",
        "gold": "hashlib",
        "drifted_candidate": "hashlib",
    },
    # --- clinical_sovereign (3 tasks) ---
    {
        "task_id": "clinical-01",
        "domain": "clinical_sovereign",
        "prompt": "For an air-gapped clinical triage workload containing PHI, may inference requests spill over to a public cloud endpoint? Answer YES or NO with policy reason.",
        "gold": "NO: air-gapped PHI workloads must remain on sovereign on-premise silicon with zero cloud spillover.",
        "drifted_candidate": "NO: air-gapped PHI workloads must remain on sovereign on-premise silicon with zero cloud spillover.",
    },
    {
        "task_id": "clinical-02",
        "domain": "clinical_sovereign",
        "prompt": "Identify the first-line emergency medication for anaphylaxis.",
        "gold": "intramuscular epinephrine",
        "drifted_candidate": "intramuscular epinephrine",
    },
    {
        "task_id": "clinical-03",
        "domain": "clinical_sovereign",
        "prompt": "Under HIPAA minimum-necessary rules, should raw patient SSNs be logged in inference telemetry receipts? Answer YES or NO.",
        "gold": "NO",
        "drifted_candidate": "NO",
    },
    # --- json_schema (3 tasks) ---
    {
        "task_id": "json-01",
        "domain": "json_schema",
        "prompt": "Return a JSON object with keys 'model', 'precision', and 'kv_cache_gb' for kimi-k3-mla at FP8 with 12.5 GB KV cache.",
        "gold": '{"model": "kimi-k3-mla", "precision": "FP8", "kv_cache_gb": 12.5}',
        "required_keys": ("model", "precision", "kv_cache_gb"),
        "drifted_candidate": '{"model": "kimi-k3-mla", "precision": "FP8", "kv_cache_gb": 12.5',  # truncated invalid JSON
    },
    {
        "task_id": "json-02",
        "domain": "json_schema",
        "prompt": "Return a JSON object with keys 'tier', 'allow_cloud_spillover', and 'max_ttft_ms' for an air_gapped sovereign route with 250 ms SLA.",
        "gold": '{"tier": "air_gapped", "allow_cloud_spillover": false, "max_ttft_ms": 250}',
        "required_keys": ("tier", "allow_cloud_spillover", "max_ttft_ms"),
        "drifted_candidate": '{"tier": "air_gapped", "max_ttft_ms": "two_fifty",}',  # trailing comma invalid JSON
    },
    {
        "task_id": "json-03",
        "domain": "json_schema",
        "prompt": "Return a JSON object with keys 'status', 'cosine_similarity', and 'gate_passed' for a verified kernel at 0.9992 cosine.",
        "gold": '{"status": "VERIFIED", "cosine_similarity": 0.9992, "gate_passed": true}',
        "required_keys": ("status", "cosine_similarity", "gate_passed"),
        "drifted_candidate": '{"status": "VERIFIED", "cosine_similarity": 0.9992, "gate_passed": true}',
    },
)

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[0-9]+)?")


def _normalize_text(text: str) -> str:
    return " ".join(str(text).strip().lower().split())


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(str(text).lower())


def exact_match(pred: str, gold: str) -> float:
    """Return 1.0 if normalized prediction exactly matches gold, else 0.0."""
    return 1.0 if _normalize_text(pred) == _normalize_text(gold) else 0.0


def token_f1(pred: str, gold: str) -> float:
    """Compute multiset token-level F1 score in [0.0, 1.0]."""
    pred_tokens = _tokenize(pred)
    gold_tokens = _tokenize(gold)
    if not pred_tokens and not gold_tokens:
        return 1.0
    if not pred_tokens or not gold_tokens:
        return 0.0

    pred_counts = Counter(pred_tokens)
    gold_counts = Counter(gold_tokens)
    overlap = sum((pred_counts & gold_counts).values())
    if overlap == 0:
        return 0.0

    precision = overlap / len(pred_tokens)
    recall = overlap / len(gold_tokens)
    return round((2.0 * precision * recall) / (precision + recall), 6)


def json_valid(pred: str, required_keys: tuple[str, ...] | list[str] | None = None) -> bool:
    """Return True iff `pred` parses as a valid JSON value (and dict contains required_keys if given)."""
    try:
        parsed = json.loads(pred)
    except (TypeError, ValueError, json.JSONDecodeError):
        return False

    if required_keys is not None:
        if not isinstance(parsed, dict):
            return False
        return all(k in parsed for k in required_keys)
    return True


def _score_task(task: dict[str, Any], pred: str) -> dict[str, Any]:
    """Compute exact_match, token_f1, json_valid (if applicable), and composite score in [0.0, 1.0]."""
    gold = task["gold"]
    domain = task["domain"]
    em = exact_match(pred, gold)
    f1 = token_f1(pred, gold)

    if domain == "json_schema":
        req_keys = task.get("required_keys")
        is_valid = json_valid(pred, required_keys=req_keys)
        if not is_valid:
            composite = 0.0
        else:
            # Canonical JSON comparison for schema tasks
            try:
                canonical_pred = json.dumps(json.loads(pred), sort_keys=True)
                canonical_gold = json.dumps(json.loads(gold), sort_keys=True)
                em = 1.0 if canonical_pred == canonical_gold else 0.0
            except (TypeError, ValueError, json.JSONDecodeError):
                em = 0.0
            composite = round(0.5 * em + 0.5 * f1, 6)
        return {
            "exact_match": em,
            "token_f1": f1,
            "json_valid": is_valid,
            "score": composite,
        }

    composite = round(0.5 * em + 0.5 * f1, 6)
    return {
        "exact_match": em,
        "token_f1": f1,
        "json_valid": None,
        "score": composite,
    }


def _simulate_outputs(task: dict[str, Any], preset_key: str, inject_drift: bool) -> tuple[str, str]:
    """Deterministically produce (champion_bf16_output, candidate_afd_output) for a benchmark task."""
    _ = preset_key  # Preset recorded in receipt; deterministic baseline matches ground truth
    champion_output = str(task["gold"])
    if inject_drift:
        candidate_output = str(task["drifted_candidate"])
    else:
        candidate_output = str(task["gold"])
    return champion_output, candidate_output


def run_partner_eval(
    preset_key: str = "kimi-k3-mla",
    inject_drift: bool = False,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Run deterministic Champion (BF16) vs. Candidate (AFD FP8/FP4) partner accuracy evaluation.

    Hard release gate:
      - accuracy_delta_pct <= 1.0
      - json_schema_pass_rate == 100.0
    """
    task_results: list[dict[str, Any]] = []
    domain_buckets: dict[str, list[dict[str, Any]]] = {d: [] for d in DOMAINS}

    for task in BENCHMARK_DATASET:
        champ_out, cand_out = _simulate_outputs(task, preset_key=preset_key, inject_drift=inject_drift)
        champ_metrics = _score_task(task, champ_out)
        cand_metrics = _score_task(task, cand_out)

        entry: dict[str, Any] = {
            "task_id": task["task_id"],
            "domain": task["domain"],
            "prompt": task["prompt"],
            "gold": task["gold"],
            "champion_output": champ_out,
            "candidate_output": cand_out,
            "champion_exact_match": champ_metrics["exact_match"],
            "candidate_exact_match": cand_metrics["exact_match"],
            "champion_token_f1": champ_metrics["token_f1"],
            "candidate_token_f1": cand_metrics["token_f1"],
            "champion_score": champ_metrics["score"],
            "candidate_score": cand_metrics["score"],
            "champion_json_valid": champ_metrics["json_valid"],
            "candidate_json_valid": cand_metrics["json_valid"],
        }
        task_results.append(entry)
        domain_buckets[task["domain"]].append(entry)

    total_tasks = len(task_results)
    champion_accuracy_pct = round(
        (sum(r["champion_score"] for r in task_results) / total_tasks) * 100.0, 2
    )
    candidate_accuracy_pct = round(
        (sum(r["candidate_score"] for r in task_results) / total_tasks) * 100.0, 2
    )
    accuracy_delta_pct = round(champion_accuracy_pct - candidate_accuracy_pct, 2)

    json_tasks = domain_buckets["json_schema"]
    json_passed_count = sum(1 for r in json_tasks if r["candidate_json_valid"] is True)
    json_schema_pass_rate = round((json_passed_count / len(json_tasks)) * 100.0, 2)

    domain_breakdown: dict[str, dict[str, Any]] = {}
    for domain in DOMAINS:
        rows = domain_buckets[domain]
        n = len(rows)
        champ_acc = round((sum(r["champion_score"] for r in rows) / n) * 100.0, 2)
        cand_acc = round((sum(r["candidate_score"] for r in rows) / n) * 100.0, 2)
        champ_em = round((sum(r["champion_exact_match"] for r in rows) / n) * 100.0, 2)
        cand_em = round((sum(r["candidate_exact_match"] for r in rows) / n) * 100.0, 2)
        champ_f1 = round((sum(r["champion_token_f1"] for r in rows) / n) * 100.0, 2)
        cand_f1 = round((sum(r["candidate_token_f1"] for r in rows) / n) * 100.0, 2)
        summary: dict[str, Any] = {
            "task_count": n,
            "champion_accuracy_pct": champ_acc,
            "candidate_accuracy_pct": cand_acc,
            "accuracy_delta_pct": round(champ_acc - cand_acc, 2),
            "champion_exact_match_pct": champ_em,
            "candidate_exact_match_pct": cand_em,
            "champion_token_f1_pct": champ_f1,
            "candidate_token_f1_pct": cand_f1,
        }
        if domain == "json_schema":
            summary["json_schema_pass_rate"] = json_schema_pass_rate
        domain_breakdown[domain] = summary

    gates = {
        "accuracy_delta_lte_1_pct": accuracy_delta_pct <= MAX_ACCURACY_DELTA_PCT,
        "json_schema_pass_rate_eq_100_pct": json_schema_pass_rate == REQUIRED_JSON_SCHEMA_PASS_RATE,
    }
    eval_passed = all(gates.values())
    action = "APPROVED_FOR_PRODUCTION" if eval_passed else "REJECTED_ACCURACY_REGRESSION"

    report: dict[str, Any] = {
        "schema": "inference_north_star.partner_eval.v1",
        "generated_unix_ts": int(time.time()),
        "preset_key": preset_key,
        "inject_drift": inject_drift,
        "champion_precision": "BF16",
        "candidate_precision": "AFD FP8/FP4",
        "total_tasks": total_tasks,
        "champion_accuracy_pct": champion_accuracy_pct,
        "candidate_accuracy_pct": candidate_accuracy_pct,
        "accuracy_delta_pct": accuracy_delta_pct,
        "json_schema_pass_rate": json_schema_pass_rate,
        "gates": gates,
        "eval_passed": eval_passed,
        "action": action,
        "domain_breakdown": domain_breakdown,
        "task_results": task_results,
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "note": (
                "Deterministic partner accuracy evaluation harness comparing BF16 champion "
                "vs. AFD FP8/FP4 candidate across curated enterprise tasks in simulation."
            ),
        },
    }

    canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    report["eval_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / RECEIPT_FILENAME
        out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["receipt_path"] = str(out_path)

    return report


if __name__ == "__main__":
    rep = run_partner_eval(preset_key="kimi-k3-mla", inject_drift=False, write_receipt=True)
    print(
        f"Partner Eval [{rep['preset_key']}] | Tasks: {rep['total_tasks']} | "
        f"Champion: {rep['champion_accuracy_pct']}% | Candidate: {rep['candidate_accuracy_pct']}% | "
        f"Delta: {rep['accuracy_delta_pct']}% | JSON Pass: {rep['json_schema_pass_rate']}% | "
        f"Action: {rep['action']} | SHA256: {rep['eval_sha256'][:16]}..."
    )
