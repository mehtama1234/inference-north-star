"""Track-B Hardware Bring-Up Qualification Gate (Pre-Silicon -> Measured Silicon).

Milestone 19:
  Enforces the strict epistemic contract required to ever flip `measured_on_silicon`
  from `False` to `True` on real hardware (AMD MI300X, d-Matrix Corsair, Etched Sohu,
  or Sense-to-Silicon physical bring-up boards).

  Requires ALL 5 verifiable lab attestation gates:
    1. Non-empty physical `board_serial_id` and `lab_timestamp_iso`
    2. Measured decode throughput (`measured_tok_s > 0`)
    3. Measured on-silicon numerical equivalence (`measured_cosine_similarity >= 0.995`)
    4. Measured rack/board power draw (`0 < measured_power_watts <= 20000`)
    5. All 4 independent specialist sign-offs attested (`len(specialist_signoffs) >= 4`)

  If ANY gate is missing or fails, `measured_on_silicon` stays strictly `False`
  and the status is `BLOCKED_PRE_SILICON`.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"

REQUIRED_ROLES = {
    "hardware_systems_architect",
    "kernel_numerical_verifier",
    "distributed_inference_lead",
    "investor_or_qa_auditor",
}


def evaluate_silicon_bringup_gate(
    attestation: dict[str, Any],
    *,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Evaluate whether a physical hardware lab attestation qualifies for `measured_on_silicon`."""
    board_serial = str(attestation.get("board_serial_id", "")).strip()
    lab_ts = str(attestation.get("lab_timestamp_iso", "")).strip()
    measured_tok_s = float(attestation.get("measured_tok_s", 0.0))
    measured_cosine = float(attestation.get("measured_cosine_similarity", 0.0))
    measured_watts = float(attestation.get("measured_power_watts", 0.0))
    signoffs = {str(r).strip().lower() for r in (attestation.get("specialist_signoffs") or [])}

    gates = {
        "physical_board_serial_and_timestamp": bool(board_serial) and bool(lab_ts),
        "measured_throughput_positive": measured_tok_s > 0.0,
        "measured_numerical_cosine_gte_0995": measured_cosine >= 0.995,
        "measured_power_within_20kw_envelope": 0.0 < measured_watts <= 20000.0,
        "all_4_specialist_signoffs_present": REQUIRED_ROLES.issubset(signoffs),
    }
    qualified = all(gates.values())

    result: dict[str, Any] = {
        "schema": "inference_north_star.silicon_bringup_gate.v1",
        "evaluated_unix_ts": int(time.time()),
        "target_silicon": str(attestation.get("target_silicon", "unspecified")),
        "board_serial_id": board_serial or None,
        "gates": gates,
        "qualified_for_measured_silicon": qualified,
        "measured_on_silicon": qualified,
        "status": "QUALIFIED_FOR_MEASURED_SILICON" if qualified else "BLOCKED_PRE_SILICON",
        "missing_specialist_roles": sorted(REQUIRED_ROLES - signoffs),
    }

    canonical = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    result["qualification_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "silicon_bringup_qualification.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["receipt_path"] = str(out_path)

    return result


if __name__ == "__main__":
    # Default run proves pre-silicon payload is strictly blocked
    blocked = evaluate_silicon_bringup_gate({"target_silicon": "d-Matrix Corsair + H100"}, write_receipt=True)
    print(
        f"Bring-Up Gate (Pre-Silicon Check): {blocked['status']} | "
        f"measured_on_silicon={blocked['measured_on_silicon']} | SHA256: {blocked['qualification_sha256'][:16]}..."
    )
