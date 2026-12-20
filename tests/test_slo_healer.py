"""Comprehensive tests for Closed-Loop Autonomous SLO Self-Healer."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from slo_healer import (
    PRIMARY_US_CLUSTER_ID,
    VALID_INCIDENTS,
    VALID_SOVEREIGN_TIERS,
    heal_slo_incident,
)


def _recompute_receipt_sha256(receipt: dict) -> str:
    payload = {
        k: v
        for k, v in receipt.items()
        if k not in ("remediation_sha256", "receipt_path")
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@pytest.mark.parametrize("incident_type", list(VALID_INCIDENTS))
def test_all_four_incidents_heal_with_epistemic_boundary_and_sha256(
    incident_type: str,
) -> None:
    res = heal_slo_incident(
        incident_type=incident_type,
        sovereign_tier="global",
        batch_size=4,
        write_receipt=False,
    )
    assert res["incident_type"] == incident_type
    assert res["remediation_status"] == "HEALED"
    assert res["sovereignty_preserved"] is True
    assert res["air_gapped_leaks"] == 0
    assert isinstance(res["actions_taken"], list) and len(res["actions_taken"]) >= 2
    assert res["epistemic_boundary"]["checked_in_simulation"] is True
    assert res["epistemic_boundary"]["measured_on_silicon"] is False
    assert len(res["remediation_sha256"]) == 64
    assert res["remediation_sha256"] == _recompute_receipt_sha256(res)
    assert "receipt_path" not in res


def test_p99_tpot_spike_selects_speculation_at_low_batch_and_cutoff_at_high_batch() -> None:
    low_batch = heal_slo_incident(
        incident_type="p99_tpot_spike",
        sovereign_tier="global",
        batch_size=4,
        write_receipt=False,
    )
    low_plan = low_batch["details"]["recommended_plan"]
    assert low_plan["feasible"] is True
    assert low_plan["effective_tpot_ms"] <= 12.0
    assert low_plan["precision"] in ("nvfp4", "mxfp4")
    assert low_plan["speculation_active"] is True
    assert low_plan["effective_speculation"] in ("eagle3", "mtp")
    assert any("SPECULATION" in a for a in low_batch["actions_taken"])

    high_batch = heal_slo_incident(
        incident_type="p99_tpot_spike",
        sovereign_tier="global",
        batch_size=32,
        write_receipt=False,
    )
    high_plan = high_batch["details"]["recommended_plan"]
    assert high_batch["remediation_status"] == "HEALED"
    assert high_plan["speculation_active"] is False
    assert high_plan["effective_speculation"] == "none"
    assert high_plan["reason"] == "COMPUTE_BOUND_BATCH_CUTOFF"
    assert any("COMPUTE_BOUND_BATCH_CUTOFF" in a for a in high_batch["actions_taken"])


def test_hbm_kv_saturation_spillover_global_and_pins_air_gapped_zero_leaks() -> None:
    global_res = heal_slo_incident(
        incident_type="hbm_kv_saturation",
        sovereign_tier="global",
        write_receipt=False,
    )
    assert global_res["remediation_status"] == "HEALED"
    assert global_res["sovereignty_preserved"] is True
    assert global_res["air_gapped_leaks"] == 0
    assert global_res["details"]["fault_injected"] == "h100_ecc_fault"
    assert "CLOUD_SPILLOVER_ACTIVATED_BY_ROUTER_XRAY" in global_res["actions_taken"]

    air_res = heal_slo_incident(
        incident_type="hbm_kv_saturation",
        sovereign_tier="air_gapped",
        write_receipt=False,
    )
    assert air_res["remediation_status"] == "HEALED"
    assert air_res["sovereignty_preserved"] is True
    assert air_res["air_gapped_leaks"] == 0
    assert "PINNED_ON_SURVIVING_H100_ON_PREM" in air_res["actions_taken"]
    assert not any("CLOUD_SPILLOVER_ACTIVATED" in a for a in air_res["actions_taken"])

    eu_res = heal_slo_incident(
        incident_type="hbm_kv_saturation",
        sovereign_tier="eu_sovereign",
        write_receipt=False,
    )
    assert eu_res["remediation_status"] == "HEALED"
    assert eu_res["sovereignty_preserved"] is True
    assert eu_res["air_gapped_leaks"] == 0
    assert any("EU_SOVEREIGN" in a for a in eu_res["actions_taken"])


def test_accuracy_drift_alert_aborts_canary_at_5_pct_and_locks_champion() -> None:
    res = heal_slo_incident(
        incident_type="accuracy_drift_alert",
        sovereign_tier="global",
        write_receipt=False,
    )
    assert res["remediation_status"] == "HEALED"
    assert res["sovereignty_preserved"] is True
    assert res["details"]["preset_key"] == "kimi-k3-mla"
    assert res["details"]["aborted_at_pct"] == 5
    assert res["details"]["stages_completed"] == 1
    assert res["details"]["final_decision"] == "ABORTED_AND_ROLLED_BACK_AT_5_PCT"
    assert res["details"]["first_stage"]["stage_status"] == "ABORT_ROLLBACK"
    assert "ABORTED_AND_ROLLED_BACK_AT_5_PCT" in res["actions_taken"]
    assert any("LOCKED_CHAMPION_KERNEL" in a for a in res["actions_taken"])


def test_region_outage_fails_over_global_and_preserves_eu_and_air_gapped_residency() -> None:
    global_res = heal_slo_incident(
        incident_type="region_outage",
        sovereign_tier="global",
        write_receipt=False,
    )
    global_route = global_res["details"]["selected_route"]
    assert global_res["remediation_status"] == "HEALED"
    assert global_res["sovereignty_preserved"] is True
    assert global_res["details"]["failed_cluster_id"] == PRIMARY_US_CLUSTER_ID
    assert global_route["cluster_id"] != PRIMARY_US_CLUSTER_ID
    assert global_route["cluster_id"] == "us-east-etched-01"

    eu_res = heal_slo_incident(
        incident_type="region_outage",
        sovereign_tier="eu_sovereign",
        write_receipt=False,
    )
    eu_route = eu_res["details"]["selected_route"]
    assert eu_res["remediation_status"] == "HEALED"
    assert eu_res["sovereignty_preserved"] is True
    assert eu_route["jurisdiction"] == "EU"
    assert eu_route["cluster_id"] == "eu-central-gdpr-01"

    air_res = heal_slo_incident(
        incident_type="region_outage",
        sovereign_tier="air_gapped",
        write_receipt=False,
    )
    air_route = air_res["details"]["selected_route"]
    assert air_res["remediation_status"] == "HEALED"
    assert air_res["sovereignty_preserved"] is True
    assert air_route["is_air_gapped"] is True
    assert air_route["jurisdiction"] == "ONPREM"
    assert air_route["cluster_id"] == "onprem-hipaa-01"


@pytest.mark.parametrize("sovereign_tier", list(VALID_SOVEREIGN_TIERS))
@pytest.mark.parametrize("incident_type", list(VALID_INCIDENTS))
def test_sovereignty_preserved_across_all_incident_and_tier_combinations(
    incident_type: str,
    sovereign_tier: str,
) -> None:
    res = heal_slo_incident(
        incident_type=incident_type,
        sovereign_tier=sovereign_tier,
        write_receipt=False,
    )
    assert res["remediation_status"] == "HEALED"
    assert res["sovereignty_preserved"] is True
    assert res["air_gapped_leaks"] == 0


def test_receipt_persistence_writes_verified_sha256_file() -> None:
    res = heal_slo_incident(
        incident_type="region_outage",
        sovereign_tier="eu_sovereign",
        write_receipt=True,
    )
    receipt_path = Path(res["receipt_path"])
    assert receipt_path.name == "slo_remediation_receipt.json"
    assert receipt_path.parent.name == "evidence"
    assert receipt_path.exists()

    persisted = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert persisted["remediation_sha256"] == res["remediation_sha256"]
    assert persisted["remediation_sha256"] == _recompute_receipt_sha256(persisted)
    assert persisted["remediation_status"] == "HEALED"
    assert persisted["sovereignty_preserved"] is True
    assert persisted["epistemic_boundary"]["checked_in_simulation"] is True
    assert persisted["epistemic_boundary"]["measured_on_silicon"] is False


def test_invalid_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError, match="Unknown incident_type"):
        heal_slo_incident(incident_type="unknown_fault", write_receipt=False)

    with pytest.raises(ValueError, match="Unknown sovereign_tier"):
        heal_slo_incident(
            incident_type="region_outage",
            sovereign_tier="mars_sovereign",
            write_receipt=False,
        )

    with pytest.raises(ValueError, match="batch_size"):
        heal_slo_incident(
            incident_type="p99_tpot_spike",
            batch_size=0,
            write_receipt=False,
        )
