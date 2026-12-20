"""Pytest suite for the 6-Act Live Executive Demo Runner (demo_showcase.py)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from demo_showcase import (
    EVIDENCE_DIR,
    TRANSCRIPT_FILENAME,
    format_executive_summary,
    run_executive_demo,
)


def test_run_executive_demo_all_six_acts_and_persistence() -> None:
    transcript = run_executive_demo(write_transcript=True)

    assert transcript["schema"] == "inference_north_star.executive_demo_transcript.v1"
    assert transcript["acts_count"] == 6
    assert transcript["measured_on_silicon"] is False
    assert transcript["epistemic_boundary"]["checked_in_simulation"] is True
    assert transcript["epistemic_boundary"]["measured_on_silicon"] is False
    assert len(transcript["demo_sha256"]) == 64

    acts = transcript["acts"]
    assert len(acts) == 6

    # Act 1: Cross-repo health + Sense-to-Silicon 52-pack / 18,201-run ledger
    a1 = acts["act_1_ecosystem_and_ledger"]
    assert a1["status"] == "ok"
    assert a1["repos_connected"]["inferlens_bench"] is True
    assert a1["repos_connected"]["llm_router_xray"] is True
    s2s = a1["sense_to_silicon_ledger"]
    assert s2s["connected"] is True
    assert s2s["pack_count"] == 52
    assert s2s["grand_total_signed_runs"] == 18201
    assert s2s["measured_on_silicon"] is False

    # Act 2: AFD 120B simulation + Kimi-K3 MLA kernel verification
    a2 = acts["act_2_afd_sim_and_kernel_verify"]
    sim_m = a2["afd_120b_simulation"]["metrics"]
    assert sim_m["afd_decode_tok_s"] > 0
    assert sim_m["speedup_vs_8xh100"] > 1.0
    assert sim_m["fits_in_hbm"] is True
    kimi = a2["kimi_k3_mla_verification"]
    assert kimi["preset_key"] == "kimi-k3-mla"
    assert kimi["numerical_verification"]["numerical_gate_passed"] is True
    assert kimi["numerical_verification"]["cosine_similarity"] >= 0.995
    assert kimi["final_roofline_pct"] >= 95.0
    assert len(kimi["receipt_sha256"]) == 64
    assert kimi["measured_on_silicon"] is False

    # Act 3: OpenAI Gateway model="auto" + air_gapped lock
    a3 = acts["act_3_openai_gateway_sovereign"]
    assert a3["requested_model"] == "auto"
    assert a3["bandit_arm"].endswith(":auto")
    assert a3["sovereign_tier"] == "air_gapped"
    assert a3["sovereign_lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
    assert a3["headers"]["X-NorthStar-Sovereign-Lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
    assert a3["kernel_gate_passed"] is True
    assert a3["measured_on_silicon"] is False

    # Act 4: Canary 5% drift abort + Partner Eval
    a4 = acts["act_4_canary_abort_and_partner_eval"]
    canary = a4["canary_drift_abort"]
    assert canary["inject_drift"] is True
    assert canary["aborted_at_pct"] == 5
    assert canary["stages_completed"] == 1
    assert canary["final_decision"] == "ABORTED_AND_ROLLED_BACK_AT_5_PCT"
    assert canary["stage_1_status"] == "ABORT_ROLLBACK"
    assert canary["measured_on_silicon"] is False

    peval = a4["partner_eval"]
    assert peval["total_tasks"] == 12
    assert peval["eval_passed"] is True
    assert peval["accuracy_delta_pct"] <= 1.0
    assert peval["json_schema_pass_rate"] == 100.0
    assert peval["action"] == "APPROVED_FOR_PRODUCTION"
    assert peval["measured_on_silicon"] is False

    # Act 5: 32-Node GPU-SPV Credit Underwriting + 4-Node 20kW Air-Cooled Rack Audit
    a5 = acts["act_5_spv_credit_and_rack_physics"]
    spv = a5["spv_underwriting"]
    assert spv["nodes"] == 32
    assert spv["capex_saved_usd"] == 3_680_000.0
    assert spv["base_dscr_afd"] > spv["base_dscr_monolithic"]
    assert spv["stress_dscr_afd"] > spv["stress_dscr_monolithic"]
    assert spv["measured_on_silicon"] is False

    rack = a5["rack_physics_audit"]
    assert rack["nodes_per_rack"] == 4
    assert rack["rack_breaker_kw"] == 20.0
    assert rack["afd_power_kw"] <= 20.0
    assert rack["monolithic_power_kw"] > 20.0
    assert rack["afd_fits_20kw_breaker"] is True
    assert rack["tok_per_watt_advantage_x"] > 1.0
    assert rack["heat_wave_afd_safe"] is True
    assert rack["measured_on_silicon"] is False

    # Act 6: Customer Pilot Kit + Epistemic Honesty summary
    a6 = acts["act_6_pilot_kit_and_epistemic_honesty"]
    pilot = a6["pilot_kit"]
    assert pilot["written_to_disk"] is False
    assert pilot["sovereign_tier"] == "air_gapped"
    assert pilot["three_gate_loi"]["all_gates_passed"] is True
    assert pilot["three_gate_loi"]["status"] == "LOI_READY_FOR_SIGNATURE"
    assert pilot["commercial_economics"]["quoted_savings_pct"] <= 42.0
    assert pilot["html_bytes"] > 1000
    assert pilot["measured_on_silicon"] is False
    assert a6["epistemic_honesty"]["measured_on_silicon"] is False
    assert a6["epistemic_honesty"]["all_subsystems_simulation_only"] is True

    # Transcript file persistence and SHA-256 verification
    expected_path = EVIDENCE_DIR / TRANSCRIPT_FILENAME
    assert Path(transcript["transcript_path"]) == expected_path
    assert expected_path.exists()

    on_disk = json.loads(expected_path.read_text(encoding="utf-8"))
    assert on_disk["demo_sha256"] == transcript["demo_sha256"]
    assert on_disk["measured_on_silicon"] is False

    unsigned = {k: v for k, v in on_disk.items() if k != "demo_sha256"}
    recomputed = hashlib.sha256(
        json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    assert recomputed == on_disk["demo_sha256"]


def test_run_executive_demo_no_write_and_summary_format() -> None:
    transcript = run_executive_demo(write_transcript=False)
    assert "transcript_path" not in transcript
    assert len(transcript["demo_sha256"]) == 64
    assert transcript["measured_on_silicon"] is False

    summary = format_executive_summary(transcript)
    for act_num in range(1, 7):
        assert f"[Act {act_num}]" in summary
    assert "measured_on_silicon=False" in summary
    assert transcript["demo_sha256"] in summary
