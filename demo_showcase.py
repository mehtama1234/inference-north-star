"""Zero-dependency Python 3.12 stdlib 6-Act Live Executive Demo Runner.

Built for Eastlink Capital & Design-Partner technical diligence calls.
Orchestrates live end-to-end execution across the entire Inference North Star stack:
  - Act 1: Cross-repo ecosystem health + Sense-to-Silicon 52-pack / 18,201-run ledger
  - Act 2: AFD 120B simulation + Kimi-K3 Gated MLA kernel verification
  - Act 3: OpenAI Gateway `model="auto"` + hard `air_gapped` sovereignty lock
  - Act 4: Canary 5% drift abort + Partner Accuracy Eval harness
  - Act 5: 32-Node GPU-SPV Credit Underwriting + 4-Node 20kW Air-Cooled Rack Audit
  - Act 6: Customer Pilot Kit (3-Gate LOI) + Epistemic Honesty summary (`measured_on_silicon: False`)

Signs the complete transcript with SHA-256 (`demo_sha256`) and persists it to
`evidence/live_demo_transcript.json` when `write_transcript=True`.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from afd_compiler import compile_and_verify
from bridge_engine import get_ecosystem_health, run_unified_simulation
from canary_engine import run_canary_rollout
from eval_harness import run_partner_eval
from gateway_proxy import handle_chat_completion
from pilot_kit_generator import generate_customer_pilot_kit
from rack_physics import audit_rack_physics
from spv_underwriter import underwrite_spv_facility

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"
TRANSCRIPT_FILENAME = "live_demo_transcript.json"


def _compute_sha256(payload: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest over a JSON-serializable dict."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def run_executive_demo(write_transcript: bool = True) -> dict[str, Any]:
    """Execute all 6 live executive demo acts, sign with SHA-256, and optionally persist transcript."""
    started_ts = int(time.time())

    # -------------------------------------------------------------------------
    # Act 1: Cross-repo ecosystem health + Sense-to-Silicon ledger
    # -------------------------------------------------------------------------
    health = get_ecosystem_health()
    s2s = health["repos"]["ai_hardware_analysis"]
    act_1: dict[str, Any] = {
        "title": "Act 1: Cross-Repo Ecosystem Health & Sense-to-Silicon Ledger",
        "status": health["status"],
        "repos_connected": {
            name: bool(info.get("connected", False))
            for name, info in health["repos"].items()
        },
        "sense_to_silicon_ledger": {
            "connected": bool(s2s.get("connected", False)),
            "pack_count": int(s2s.get("pack_count", 0)),
            "grand_total_signed_runs": int(s2s.get("grand_total_signed_runs", 0)),
            "evidence_rung": s2s.get("evidence_rung"),
            "checked_in_simulation": bool(s2s.get("checked_in_simulation", True)),
            "measured_on_silicon": bool(s2s.get("measured_on_silicon", False)),
        },
        "ecosystem_health": health,
    }

    # -------------------------------------------------------------------------
    # Act 2: AFD 120B simulation + Kimi-K3 MLA kernel verification
    # -------------------------------------------------------------------------
    afd_sim = run_unified_simulation(
        model_params_b=120.0,
        context_k=4,
        batch_size=4,
        roofline_pct=97.0,
    )
    kimi_verify = compile_and_verify(
        preset_key="kimi-k3-mla",
        batch_size=4,
        inject_drift=False,
        write_receipt=False,
    )
    act_2: dict[str, Any] = {
        "title": "Act 2: AFD 120B Simulation & Kimi-K3 MLA Kernel Verification",
        "afd_120b_simulation": {
            "metrics": afd_sim["metrics"],
            "conflict": afd_sim["conflict"],
            "kernel_gate": afd_sim["live_repo_evidence"]["kernel_verification_gate"],
        },
        "kimi_k3_mla_verification": {
            "preset_key": kimi_verify["preset_key"],
            "preset_label": kimi_verify["preset_label"],
            "numerical_verification": kimi_verify["numerical_verification"],
            "final_roofline_pct": kimi_verify["synthesis_trace"][-1]["roofline_pct"],
            "partition_layers": kimi_verify["partition_plan"]["total_layers"],
            "receipt_sha256": kimi_verify["receipt_sha256"],
            "measured_on_silicon": kimi_verify["epistemic_boundary"]["measured_on_silicon"],
        },
    }

    # -------------------------------------------------------------------------
    # Act 3: OpenAI Gateway model="auto" + air_gapped sovereignty lock
    # -------------------------------------------------------------------------
    gw_body, gw_headers = handle_chat_completion(
        {
            "model": "auto",
            "sovereign_tier": "air_gapped",
            "tenant_id": "eastlink-demo-partner",
            "messages": [
                {
                    "role": "user",
                    "content": (
                        "Verify sovereign air-gapped AFD inference routing and kernel gate "
                        "for Eastlink Capital technical diligence."
                    ),
                }
            ],
            "max_tokens": 128,
        }
    )
    gw_telemetry = gw_body["north_star_telemetry"]
    act_3: dict[str, Any] = {
        "title": "Act 3: OpenAI Gateway Auto-Routing & Air-Gapped Sovereignty Lock",
        "response_id": gw_body["id"],
        "requested_model": gw_body["model"],
        "bandit_arm": gw_headers["X-NorthStar-Bandit-Arm"],
        "sovereign_tier": gw_telemetry["sovereign_tier"],
        "sovereign_lock": gw_telemetry["sovereign_lock"],
        "placement": gw_telemetry["placement"],
        "kernel_gate_passed": gw_telemetry["kernel_gate_passed"],
        "afd_decode_tok_s": gw_telemetry["afd_decode_tok_s"],
        "speedup_vs_8xh100": gw_telemetry["speedup_vs_8xh100"],
        "usage": gw_body["usage"],
        "headers": gw_headers,
        "measured_on_silicon": gw_telemetry["measured_on_silicon"],
    }

    # -------------------------------------------------------------------------
    # Act 4: Canary 5% drift abort + Partner Accuracy Eval
    # -------------------------------------------------------------------------
    canary_abort = run_canary_rollout(
        preset_key="kimi-k3-mla",
        inject_drift=True,
        write_receipt=False,
    )
    partner_eval = run_partner_eval(
        preset_key="kimi-k3-mla",
        inject_drift=False,
        write_receipt=False,
    )
    act_4: dict[str, Any] = {
        "title": "Act 4: Canary 5% Drift Abort & Partner Accuracy Eval",
        "canary_drift_abort": {
            "preset_key": canary_abort["preset_key"],
            "inject_drift": canary_abort["inject_drift"],
            "final_decision": canary_abort["final_decision"],
            "aborted_at_pct": canary_abort["aborted_at_pct"],
            "stages_completed": canary_abort["stages_completed"],
            "stage_1_status": canary_abort["stages"][0]["stage_status"],
            "stage_1_cosine_similarity": canary_abort["stages"][0]["cosine_similarity"],
            "canary_sha256": canary_abort["canary_sha256"],
            "measured_on_silicon": canary_abort["epistemic_boundary"]["measured_on_silicon"],
        },
        "partner_eval": {
            "preset_key": partner_eval["preset_key"],
            "total_tasks": partner_eval["total_tasks"],
            "champion_accuracy_pct": partner_eval["champion_accuracy_pct"],
            "candidate_accuracy_pct": partner_eval["candidate_accuracy_pct"],
            "accuracy_delta_pct": partner_eval["accuracy_delta_pct"],
            "json_schema_pass_rate": partner_eval["json_schema_pass_rate"],
            "eval_passed": partner_eval["eval_passed"],
            "action": partner_eval["action"],
            "eval_sha256": partner_eval["eval_sha256"],
            "measured_on_silicon": partner_eval["epistemic_boundary"]["measured_on_silicon"],
        },
    }

    # -------------------------------------------------------------------------
    # Act 5: 32-Node GPU-SPV Credit Underwriting + 4-Node 20kW Air-Cooled Rack Audit
    # -------------------------------------------------------------------------
    spv = underwrite_spv_facility(
        nodes=32,
        ltv=0.65,
        annual_coupon=0.09,
        term_months=36,
        write_receipt=False,
    )
    rack = audit_rack_physics(
        nodes_per_rack=4,
        rack_breaker_kw=20.0,
        write_receipt=False,
    )
    act_5: dict[str, Any] = {
        "title": "Act 5: 32-Node GPU-SPV Credit Underwriting & 4-Node 20kW Rack Audit",
        "spv_underwriting": {
            "nodes": spv["facility_terms"]["nodes"],
            "capex_saved_usd": spv["base_case"]["capex_saved_usd"],
            "base_dscr_monolithic": spv["base_case"]["monolithic_8xh100"]["dscr"],
            "base_dscr_afd": spv["base_case"]["heterogeneous_afd"]["dscr"],
            "dscr_advantage_x": spv["base_case"]["dscr_advantage_x"],
            "base_equity_moic_afd": spv["base_case"]["heterogeneous_afd"]["three_year_equity_moic"],
            "stress_dscr_monolithic": spv["price_compression_stress_test"]["monolithic_8xh100"]["dscr"],
            "stress_dscr_afd": spv["price_compression_stress_test"]["heterogeneous_afd"]["dscr"],
            "stress_covenant_afd": spv["price_compression_stress_test"]["heterogeneous_afd"]["covenant_status"],
            "underwriting_sha256": spv["underwriting_sha256"],
            "measured_on_silicon": spv["epistemic_boundary"]["measured_on_silicon"],
        },
        "rack_physics_audit": {
            "nodes_per_rack": rack["parameters"]["nodes_per_rack"],
            "rack_breaker_kw": rack["parameters"]["rack_breaker_kw"],
            "monolithic_power_kw": rack["nominal"]["monolithic_8xh100"]["rack_it_power_kw"],
            "afd_power_kw": rack["nominal"]["heterogeneous_afd"]["rack_it_power_kw"],
            "afd_fits_20kw_breaker": rack["nominal"]["heterogeneous_afd"]["fits_enterprise_breaker"],
            "afd_cooling_regime": rack["nominal"]["heterogeneous_afd"]["cooling_regime"],
            "tok_per_watt_advantage_x": rack["nominal"]["tok_per_watt_advantage_x"],
            "heat_wave_afd_safe": rack["heat_wave_stress_test"]["afd_remains_thermally_safe"],
            "audit_sha256": rack["audit_sha256"],
            "measured_on_silicon": rack["epistemic_boundary"]["measured_on_silicon"],
        },
    }

    # -------------------------------------------------------------------------
    # Act 6: Customer Pilot Kit + Epistemic Honesty Summary
    # -------------------------------------------------------------------------
    pilot_kit = generate_customer_pilot_kit(
        customer_name="Eastlink Design Partner",
        monthly_spend_usd=120000.0,
        sovereign_tier="air_gapped",
        preset_key="gpt-oss-120b",
        write_disk=False,
    )

    all_sub_measured_flags = [
        act_1["sense_to_silicon_ledger"]["measured_on_silicon"],
        act_2["kimi_k3_mla_verification"]["measured_on_silicon"],
        act_3["measured_on_silicon"],
        act_4["canary_drift_abort"]["measured_on_silicon"],
        act_4["partner_eval"]["measured_on_silicon"],
        act_5["spv_underwriting"]["measured_on_silicon"],
        act_5["rack_physics_audit"]["measured_on_silicon"],
        pilot_kit["measured_on_silicon"],
    ]
    measured_on_silicon = any(all_sub_measured_flags)

    epistemic_honesty: dict[str, Any] = {
        "checked_in_simulation": True,
        "measured_on_silicon": measured_on_silicon,
        "all_subsystems_simulation_only": not measured_on_silicon,
        "sense_to_silicon_rung": act_1["sense_to_silicon_ledger"]["evidence_rung"] or "R3_SPICE_GATE",
        "note": (
            "All 6 executive demo acts execute live analytical, numerical, cryptographic, "
            "and financial models in simulation. Physical silicon rack measurements require "
            "on-premise hardware bring-up during the 30-day pilot."
        ),
    }

    act_6: dict[str, Any] = {
        "title": "Act 6: Customer Pilot Kit (3-Gate LOI) & Epistemic Honesty",
        "pilot_kit": {
            "customer_name": pilot_kit["customer_name"],
            "sovereign_tier": pilot_kit["sovereign_tier"],
            "preset_key": pilot_kit["preset_key"],
            "written_to_disk": pilot_kit["written_to_disk"],
            "commercial_economics": pilot_kit["commercial_economics"],
            "sovereign_route": pilot_kit["sovereign_route"],
            "three_gate_loi": pilot_kit["three_gate_loi"],
            "html_bytes": len(pilot_kit["html_content"].encode("utf-8")),
            "pilot_kit_sha256": pilot_kit["pilot_kit_sha256"],
            "measured_on_silicon": pilot_kit["measured_on_silicon"],
        },
        "epistemic_honesty": epistemic_honesty,
    }

    transcript: dict[str, Any] = {
        "schema": "inference_north_star.executive_demo_transcript.v1",
        "generated_unix_ts": started_ts,
        "audience": "Eastlink Capital & Design-Partner Calls",
        "acts_count": 6,
        "measured_on_silicon": measured_on_silicon,
        "epistemic_boundary": epistemic_honesty,
        "acts": {
            "act_1_ecosystem_and_ledger": act_1,
            "act_2_afd_sim_and_kernel_verify": act_2,
            "act_3_openai_gateway_sovereign": act_3,
            "act_4_canary_abort_and_partner_eval": act_4,
            "act_5_spv_credit_and_rack_physics": act_5,
            "act_6_pilot_kit_and_epistemic_honesty": act_6,
        },
    }

    transcript["demo_sha256"] = _compute_sha256(transcript)

    if write_transcript:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / TRANSCRIPT_FILENAME
        out_path.write_text(json.dumps(transcript, indent=2), encoding="utf-8")
        transcript["transcript_path"] = str(out_path)

    return transcript


def format_executive_summary(transcript: dict[str, Any]) -> str:
    """Format a crisp 6-act executive summary for terminal presentation."""
    acts = transcript["acts"]
    a1 = acts["act_1_ecosystem_and_ledger"]
    a2 = acts["act_2_afd_sim_and_kernel_verify"]
    a3 = acts["act_3_openai_gateway_sovereign"]
    a4 = acts["act_4_canary_abort_and_partner_eval"]
    a5 = acts["act_5_spv_credit_and_rack_physics"]
    a6 = acts["act_6_pilot_kit_and_epistemic_honesty"]

    s2s = a1["sense_to_silicon_ledger"]
    sim_m = a2["afd_120b_simulation"]["metrics"]
    kimi_nv = a2["kimi_k3_mla_verification"]["numerical_verification"]
    canary = a4["canary_drift_abort"]
    peval = a4["partner_eval"]
    spv = a5["spv_underwriting"]
    rack = a5["rack_physics_audit"]
    pilot = a6["pilot_kit"]
    econ = pilot["commercial_economics"]

    lines = [
        "=" * 78,
        "INFERENCE NORTH STAR :: 6-ACT LIVE EXECUTIVE DEMO (EASTLINK & DESIGN PARTNERS)",
        "=" * 78,
        (
            f"[Act 1] Ecosystem Health: {a1['status'].upper()} | "
            f"S2S Ledger: {s2s['pack_count']} packs / {s2s['grand_total_signed_runs']:,} signed runs "
            f"({s2s['evidence_rung']})"
        ),
        (
            f"[Act 2] AFD 120B Sim: {sim_m['afd_decode_tok_s']} tok/s "
            f"({sim_m['speedup_vs_8xh100']}x vs 8xH100, {sim_m['savings_vs_monolithic_pct']}% COGS savings) | "
            f"Kimi-K3 MLA: {kimi_nv['action']} (cos={kimi_nv['cosine_similarity']}, "
            f"roofline={a2['kimi_k3_mla_verification']['final_roofline_pct']}%)"
        ),
        (
            f"[Act 3] OpenAI Gateway (model={a3['requested_model']} -> {a3['bandit_arm']}): "
            f"Tier={a3['sovereign_tier']} | Lock={a3['sovereign_lock']} | "
            f"Gate={'PASS' if a3['kernel_gate_passed'] else 'FAIL'}"
        ),
        (
            f"[Act 4] Canary Drift Test: {canary['final_decision']} "
            f"(aborted@{canary['aborted_at_pct']}%, cos={canary['stage_1_cosine_similarity']}) | "
            f"Partner Eval: {peval['action']} ({peval['total_tasks']} tasks, "
            f"delta={peval['accuracy_delta_pct']}%, JSON={peval['json_schema_pass_rate']}%)"
        ),
        (
            f"[Act 5] 32-Node GPU-SPV: CapEx Saved=${spv['capex_saved_usd']:,.0f}, "
            f"Base DSCR={spv['base_dscr_afd']}x vs {spv['base_dscr_monolithic']}x "
            f"(Stress AFD={spv['stress_dscr_afd']}x [{spv['stress_covenant_afd']}]) | "
            f"4-Node Rack: {rack['afd_power_kw']}kW vs {rack['monolithic_power_kw']}kW "
            f"(20kW air-cooled={rack['afd_fits_20kw_breaker']}, {rack['tok_per_watt_advantage_x']}x tok/W)"
        ),
        (
            f"[Act 6] Pilot Kit ({pilot['customer_name']}): "
            f"LOI={pilot['three_gate_loi']['status']}, "
            f"Quoted Savings={econ['quoted_savings_pct']:.1f}% "
            f"(${econ['projected_annual_savings_usd']:,.0f}/yr) | "
            f"Epistemic: measured_on_silicon={transcript['measured_on_silicon']}"
        ),
        "-" * 78,
        f"Demo SHA-256: {transcript['demo_sha256']}",
    ]
    if "transcript_path" in transcript:
        lines.append(f"Transcript:   {transcript['transcript_path']}")
    lines.append("=" * 78)
    return "\n".join(lines)


if __name__ == "__main__":
    result = run_executive_demo(write_transcript=True)
    print(format_executive_summary(result))
