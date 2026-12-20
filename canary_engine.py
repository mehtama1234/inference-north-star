"""Automated Canary Rollout & Shadow A/B Kernel Promotion Engine.

Milestone 12:
  Safely promotes newly AI-synthesized hardware kernels through staged traffic splits
  (5% -> 25% -> 100%) by evaluating 3 hard gates at every stage:
    1. Numerical Equivalence Gate (real FP32-vs-FP8 cosine >= 0.995, max_err <= 0.015)
    2. P99 TTFT Non-Regression Gate (candidate TTFT <= champion TTFT * 1.05)
    3. Throughput Gain Gate (candidate decode tok/s >= champion decode tok/s)

  If any gate fails at 5%, rollout immediately halts and rolls back to Champion,
  preventing silent accuracy drift or tail-latency regressions from reaching 100% traffic.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from afd_compiler import TARGET_PRESETS, run_numerical_kernel_verification
from bridge_engine import run_unified_simulation

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def run_canary_rollout(
    *,
    preset_key: str = "kimi-k3-mla",
    champion_roofline_pct: float = 89.0,
    candidate_roofline_pct: float = 97.1,
    inject_drift: bool = False,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Execute staged 5% -> 25% -> 100% shadow/canary rollout and sign SHA-256 receipt."""
    if preset_key not in TARGET_PRESETS:
        raise ValueError(f"Unknown preset '{preset_key}'. Valid: {list(TARGET_PRESETS.keys())}")
    preset = TARGET_PRESETS[preset_key]

    champ_sim = run_unified_simulation(
        model_params_b=preset.model.params_billion,
        context_k=4,
        batch_size=4,
        roofline_pct=champion_roofline_pct,
    )
    cand_sim = run_unified_simulation(
        model_params_b=preset.model.params_billion,
        context_k=4,
        batch_size=4,
        roofline_pct=candidate_roofline_pct,
        failure_mode="drift" if inject_drift else None,
    )

    stages_spec = [(5, 202601), (25, 202602), (100, 202603)]
    stage_results: list[dict[str, Any]] = []
    final_decision = "PROMOTED_TO_100_PCT"
    aborted_at_pct: int | None = None

    champ_m = champ_sim["metrics"]
    cand_m = cand_sim["metrics"]

    for pct, seed in stages_spec:
        nv = run_numerical_kernel_verification(
            preset=preset,
            seed=seed,
            inject_drift=inject_drift,
        )
        gate_num = nv["numerical_gate_passed"]
        gate_ttft = cand_m["estimated_ttft_ms"] <= (champ_m["estimated_ttft_ms"] * 1.05)
        gate_tps = cand_m["afd_decode_tok_s"] >= champ_m["afd_decode_tok_s"]
        stage_pass = gate_num and gate_ttft and gate_tps

        stage_results.append(
            {
                "traffic_pct": pct,
                "seed": seed,
                "champion_tok_s": champ_m["afd_decode_tok_s"],
                "candidate_tok_s": cand_m["afd_decode_tok_s"],
                "speedup_pct": round(
                    ((cand_m["afd_decode_tok_s"] - champ_m["afd_decode_tok_s"]) / max(1.0, champ_m["afd_decode_tok_s"]))
                    * 100.0,
                    2,
                ),
                "champion_ttft_ms": champ_m["estimated_ttft_ms"],
                "candidate_ttft_ms": cand_m["estimated_ttft_ms"],
                "cosine_similarity": nv["cosine_similarity"],
                "max_abs_error": nv["max_abs_error"],
                "gates": {
                    "numerical_equivalence": gate_num,
                    "p99_ttft_no_regression": gate_ttft,
                    "throughput_gain": gate_tps,
                },
                "stage_status": "PASS" if stage_pass else "ABORT_ROLLBACK",
            }
        )

        if not stage_pass:
            final_decision = f"ABORTED_AND_ROLLED_BACK_AT_{pct}_PCT"
            aborted_at_pct = pct
            break

    receipt: dict[str, Any] = {
        "schema": "inference_north_star.canary_rollout_receipt.v1",
        "generated_unix_ts": int(time.time()),
        "preset_key": preset.key,
        "preset_label": preset.label,
        "champion_roofline_pct": champion_roofline_pct,
        "candidate_roofline_pct": candidate_roofline_pct,
        "inject_drift": inject_drift,
        "final_decision": final_decision,
        "aborted_at_pct": aborted_at_pct,
        "stages_completed": len(stage_results),
        "stages": stage_results,
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "note": "Canary rollout gates run real FP32-vs-FP8 numerical verification and analytical roofline comparisons in simulation.",
        },
    }

    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt["canary_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "canary_rollout_receipt.json"
        out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
        receipt["receipt_path"] = str(out_path)

    return receipt


if __name__ == "__main__":
    ok = run_canary_rollout(preset_key="kimi-k3-mla", inject_drift=False)
    bad = run_canary_rollout(preset_key="kimi-k3-mla", inject_drift=True, write_receipt=False)
    print(
        f"Canary Clean: {ok['final_decision']} ({ok['stages_completed']}/3 stages, "
        f"+{ok['stages'][-1]['speedup_pct']}% tok/s) | "
        f"Canary Drift: {bad['final_decision']} ({bad['stages_completed']}/3 stages) | "
        f"SHA256: {ok['canary_sha256'][:16]}..."
    )
