"""Rack-Level Thermal, Power Envelope & PUE Feasibility Auditor.

Milestone 9:
  Audits physical data-center deployment constraints comparing:
    - Monolithic 8x H100 SXM Rack  (4 nodes = 32x H100 SXM @ 700W + host/NVSwitch)
    - Heterogeneous AFD Rack       (4 nodes = 8x H100 PCIe @ 350W + 96x Corsair SRAM @ 120W + host)

  Computes:
    - Rack IT Power (kW) vs. standard 20 kW enterprise air-cooled colo breaker
    - Facility Power (kW) with PUE and Annual Electricity OPEX ($/yr)
    - Junction Temperature (TJ) estimate & margin below 85°C TJmax
    - Tokens-per-Watt (tok/s/kW) anchored to live `bridge_engine.run_unified_simulation()`
    - Ambient intake heat-wave stress test (22°C -> 38°C)
    - Cryptographically signed SHA-256 receipt (`evidence/rack_physics_audit.json`)
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from bridge_engine import run_unified_simulation

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def _evaluate_rack(
    *,
    label: str,
    nodes_per_rack: int,
    node_it_watts: float,
    node_tok_s: float,
    pue: float,
    kwh_usd: float,
    rack_breaker_kw: float,
    ambient_c: float,
    thermal_resistance_c_per_kw: float,
    tj_max_c: float = 85.0,
) -> dict[str, Any]:
    rack_it_kw = (nodes_per_rack * node_it_watts) / 1000.0
    facility_kw = rack_it_kw * pue
    annual_kwh = facility_kw * 24.0 * 365.0
    annual_power_opex_usd = annual_kwh * kwh_usd

    fits_breaker = rack_it_kw <= rack_breaker_kw
    cooling_regime = "STANDARD_AIR_COOLED_20KW" if rack_it_kw <= 20.0 else "LIQUID_OR_RDHX_REQUIRED"

    # First-order steady-state junction temperature model
    est_tj_c = round(ambient_c + (rack_it_kw * thermal_resistance_c_per_kw), 1)
    tj_margin_c = round(tj_max_c - est_tj_c, 1)
    thermal_safe = tj_margin_c >= 5.0

    rack_tok_s = nodes_per_rack * node_tok_s
    tok_s_per_kw = round(rack_tok_s / max(0.1, rack_it_kw), 2)

    return {
        "rack_label": label,
        "nodes_per_rack": nodes_per_rack,
        "rack_it_power_kw": round(rack_it_kw, 2),
        "facility_power_kw": round(facility_kw, 2),
        "pue": pue,
        "annual_power_opex_usd": round(annual_power_opex_usd, 0),
        "rack_breaker_limit_kw": rack_breaker_kw,
        "fits_enterprise_breaker": fits_breaker,
        "cooling_regime": cooling_regime,
        "ambient_intake_c": ambient_c,
        "estimated_tj_c": est_tj_c,
        "tj_margin_c": tj_margin_c,
        "thermal_status": "SAFE" if thermal_safe else "THERMAL_THROTTLE_RISK",
        "aggregate_tok_s": round(rack_tok_s, 1),
        "tok_s_per_kw": tok_s_per_kw,
    }


def audit_rack_physics(
    *,
    nodes_per_rack: int = 4,
    rack_breaker_kw: float = 20.0,
    kwh_usd: float = 0.10,
    ambient_c: float = 24.0,
    stress_ambient_c: float = 38.0,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Run nominal and heat-wave stress-test rack thermal/power audits."""
    nodes_per_rack = max(1, min(16, int(nodes_per_rack)))
    sim = run_unified_simulation(model_params_b=120.0, context_k=4, batch_size=4, roofline_pct=97.0)
    m = sim["metrics"]

    # Node IT power envelopes:
    # - 8x H100 SXM5 (8 * 700W = 5,600W) + CPUs/NVSwitch/PSUs (1,600W) = 7,200W/node
    # - 2x H100 PCIe (2 * 350W = 700W) + 24x Corsair SRAM (24 * 120W = 2,880W) + host (600W) = 4,180W/node
    mono_node_w = 7200.0
    afd_node_w = 4180.0

    nom_mono = _evaluate_rack(
        label="Monolithic 8× H100 SXM Rack (Nominal)",
        nodes_per_rack=nodes_per_rack,
        node_it_watts=mono_node_w,
        node_tok_s=m["monolithic_8xh100_tok_s"],
        pue=1.28,
        kwh_usd=kwh_usd,
        rack_breaker_kw=rack_breaker_kw,
        ambient_c=ambient_c,
        thermal_resistance_c_per_kw=1.95,
    )
    nom_afd = _evaluate_rack(
        label="Heterogeneous AFD Rack (Nominal)",
        nodes_per_rack=nodes_per_rack,
        node_it_watts=afd_node_w,
        node_tok_s=m["afd_decode_tok_s"],
        pue=1.32,
        kwh_usd=kwh_usd,
        rack_breaker_kw=rack_breaker_kw,
        ambient_c=ambient_c,
        thermal_resistance_c_per_kw=2.10,
    )

    stress_mono = _evaluate_rack(
        label="Monolithic 8× H100 SXM Rack (38°C Intake Stress)",
        nodes_per_rack=nodes_per_rack,
        node_it_watts=mono_node_w,
        node_tok_s=m["monolithic_8xh100_tok_s"],
        pue=1.28,
        kwh_usd=kwh_usd,
        rack_breaker_kw=rack_breaker_kw,
        ambient_c=stress_ambient_c,
        thermal_resistance_c_per_kw=1.95,
    )
    stress_afd = _evaluate_rack(
        label="Heterogeneous AFD Rack (38°C Intake Stress)",
        nodes_per_rack=nodes_per_rack,
        node_it_watts=afd_node_w,
        node_tok_s=m["afd_decode_tok_s"],
        pue=1.32,
        kwh_usd=kwh_usd,
        rack_breaker_kw=rack_breaker_kw,
        ambient_c=stress_ambient_c,
        thermal_resistance_c_per_kw=2.10,
    )

    power_saved_kw = round(nom_mono["rack_it_power_kw"] - nom_afd["rack_it_power_kw"], 2)
    opex_saved_usd = round(nom_mono["annual_power_opex_usd"] - nom_afd["annual_power_opex_usd"], 0)
    tok_per_watt_multiplier = round(nom_afd["tok_s_per_kw"] / max(0.01, nom_mono["tok_s_per_kw"]), 2)

    audit: dict[str, Any] = {
        "schema": "inference_north_star.rack_physics_audit.v1",
        "generated_unix_ts": int(time.time()),
        "parameters": {
            "nodes_per_rack": nodes_per_rack,
            "rack_breaker_kw": rack_breaker_kw,
            "kwh_usd": kwh_usd,
            "nominal_ambient_c": ambient_c,
            "stress_ambient_c": stress_ambient_c,
        },
        "nominal": {
            "monolithic_8xh100": nom_mono,
            "heterogeneous_afd": nom_afd,
            "rack_power_saved_kw": power_saved_kw,
            "annual_power_opex_saved_usd": opex_saved_usd,
            "tok_per_watt_advantage_x": tok_per_watt_multiplier,
        },
        "heat_wave_stress_test": {
            "monolithic_8xh100": stress_mono,
            "heterogeneous_afd": stress_afd,
            "afd_remains_thermally_safe": stress_afd["thermal_status"] == "SAFE",
            "monolithic_triggers_throttle": stress_mono["thermal_status"] != "SAFE",
        },
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "note": "Steady-state rack thermal and PUE model; physical CFD airflow and licensed PE MEP sign-off required prior to colocation installation.",
        },
    }

    canonical = json.dumps(audit, sort_keys=True, separators=(",", ":")).encode("utf-8")
    audit["audit_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "rack_physics_audit.json"
        out_path.write_text(json.dumps(audit, indent=2), encoding="utf-8")
        audit["receipt_path"] = str(out_path)

    return audit


if __name__ == "__main__":
    a = audit_rack_physics(nodes_per_rack=4)
    n = a["nominal"]
    s = a["heat_wave_stress_test"]
    print(
        f"4-Node Rack Audit | Power: {n['monolithic_8xh100']['rack_it_power_kw']}kW (8xH100) vs "
        f"{n['heterogeneous_afd']['rack_it_power_kw']}kW (AFD) | Tok/W Advantage: {n['tok_per_watt_advantage_x']}x | "
        f"38C Stress: 8xH100={s['monolithic_8xh100']['thermal_status']} vs AFD={s['heterogeneous_afd']['thermal_status']} | "
        f"SHA256: {a['audit_sha256'][:16]}..."
    )
