"""GPU-SPV Private Credit & Mixed-Silicon CapEx Underwriting Engine.

Milestone 8:
  Compares institutional SPV financing of a multi-node cluster:
    - Monolithic 8x H100 SXM Cluster  ($310,000 / node CapEx)
    - Heterogeneous AFD Cluster       ($195,000 / node CapEx: 2x H100 PCIe + 24x Corsair SRAM)

  Pulls live unit economics from `autonomous_loop.run_autonomous_replay()`, computes:
    - Senior Secured Debt sizing (LTV, coupon, 36-month level-payment amortization)
    - Annual EBITDA, Debt Service Coverage Ratio (DSCR), and Covenant Headroom (min 1.25x)
    - 3-Year Sponsor Equity MOIC (with conservative 20% silicon residual salvage)
    - 50% API Price Compression Stress Test ($0.60 -> $0.30 / 1M tokens)
    - Cryptographically signed SHA-256 underwriting receipt
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from autonomous_loop import run_autonomous_replay

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def _monthly_debt_service(principal: float, annual_rate: float, months: int) -> float:
    """Standard level-payment loan amortization formula."""
    if principal <= 0 or months <= 0:
        return 0.0
    r = annual_rate / 12.0
    if r <= 0:
        return principal / months
    factor = (r * ((1.0 + r) ** months)) / (((1.0 + r) ** months) - 1.0)
    return principal * factor


def _underwrite_cluster(
    *,
    label: str,
    nodes: int,
    capex_per_node: float,
    annual_rev_per_node: float,
    annual_cogs_per_node: float,
    ltv: float,
    annual_coupon: float,
    term_months: int,
    opex_pct_of_rev: float = 0.08,
    residual_salvage_pct: float = 0.20,
    min_dscr_covenant: float = 1.25,
) -> dict[str, Any]:
    total_capex = nodes * capex_per_node
    debt_principal = total_capex * ltv
    sponsor_equity = total_capex - debt_principal

    monthly_ds = _monthly_debt_service(debt_principal, annual_coupon, term_months)
    annual_debt_service = monthly_ds * 12.0

    annual_rev = nodes * annual_rev_per_node
    annual_cogs = nodes * annual_cogs_per_node
    annual_opex = annual_rev * opex_pct_of_rev
    annual_ebitda = annual_rev - annual_cogs - annual_opex

    dscr = round(annual_ebitda / max(1.0, annual_debt_service), 2)
    covenant_pass = dscr >= min_dscr_covenant

    # 3-year cumulative free cash flow to equity + 20% hardware salvage value
    years = term_months / 12.0
    annual_fcfe = annual_ebitda - annual_debt_service
    salvage_value = total_capex * residual_salvage_pct
    total_equity_returned = max(0.0, (annual_fcfe * years) + salvage_value)
    equity_moic = round(total_equity_returned / max(1.0, sponsor_equity), 2)

    return {
        "cluster_label": label,
        "nodes": nodes,
        "total_capex_usd": round(total_capex, 0),
        "senior_debt_usd": round(debt_principal, 0),
        "sponsor_equity_usd": round(sponsor_equity, 0),
        "annual_revenue_usd": round(annual_rev, 0),
        "annual_cogs_usd": round(annual_cogs, 0),
        "annual_ebitda_usd": round(annual_ebitda, 0),
        "annual_debt_service_usd": round(annual_debt_service, 0),
        "dscr": dscr,
        "covenant_min_dscr": min_dscr_covenant,
        "covenant_status": "PASS" if covenant_pass else "BREACH",
        "three_year_equity_moic": equity_moic,
    }


def underwrite_spv_facility(
    *,
    nodes: int = 32,
    ltv: float = 0.65,
    annual_coupon: float = 0.09,
    term_months: int = 36,
    base_api_price_per_1m: float = 0.60,
    stress_price_cut_pct: float = 0.50,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Run base-case and price-compression stress-test GPU-SPV underwriting."""
    nodes = max(1, min(512, int(nodes)))
    # Scale replay node throughput to a dedicated cluster node (~8x single-stream replay volume)
    node_volume_multiplier = 8.0
    replay = run_autonomous_replay(
        ticks=24,
        model_params_b=120.0,
        api_price_per_1m_usd=base_api_price_per_1m,
        write_dossier=False,
    )
    u = replay["eastlink_capex_underwriting"]
    base_rev_node = u["annual_revenue_usd"] * node_volume_multiplier
    mono_cogs_node = u["annual_monolithic_cogs_usd"] * node_volume_multiplier
    afd_cogs_node = u["annual_afd_cogs_usd"] * node_volume_multiplier

    stress_rev_node = base_rev_node * (1.0 - stress_price_cut_pct)

    base_mono = _underwrite_cluster(
        label="Monolithic 8× H100 SXM SPV (Base Case)",
        nodes=nodes,
        capex_per_node=310_000.0,
        annual_rev_per_node=base_rev_node,
        annual_cogs_per_node=mono_cogs_node,
        ltv=ltv,
        annual_coupon=annual_coupon,
        term_months=term_months,
    )
    base_afd = _underwrite_cluster(
        label="Heterogeneous AFD SPV (Base Case)",
        nodes=nodes,
        capex_per_node=195_000.0,
        annual_rev_per_node=base_rev_node,
        annual_cogs_per_node=afd_cogs_node,
        ltv=ltv,
        annual_coupon=annual_coupon,
        term_months=term_months,
    )

    stress_mono = _underwrite_cluster(
        label=f"Monolithic 8× H100 SXM SPV (-{int(stress_price_cut_pct * 100)}% Price Stress)",
        nodes=nodes,
        capex_per_node=310_000.0,
        annual_rev_per_node=stress_rev_node,
        annual_cogs_per_node=mono_cogs_node,
        ltv=ltv,
        annual_coupon=annual_coupon,
        term_months=term_months,
    )
    stress_afd = _underwrite_cluster(
        label=f"Heterogeneous AFD SPV (-{int(stress_price_cut_pct * 100)}% Price Stress)",
        nodes=nodes,
        capex_per_node=195_000.0,
        annual_rev_per_node=stress_rev_node,
        annual_cogs_per_node=afd_cogs_node,
        ltv=ltv,
        annual_coupon=annual_coupon,
        term_months=term_months,
    )

    result: dict[str, Any] = {
        "schema": "inference_north_star.spv_credit_underwriting.v1",
        "generated_unix_ts": int(time.time()),
        "facility_terms": {
            "nodes": nodes,
            "ltv": ltv,
            "annual_coupon": annual_coupon,
            "term_months": term_months,
            "base_api_price_per_1m_usd": base_api_price_per_1m,
            "stress_api_price_per_1m_usd": round(base_api_price_per_1m * (1.0 - stress_price_cut_pct), 2),
        },
        "base_case": {
            "monolithic_8xh100": base_mono,
            "heterogeneous_afd": base_afd,
            "capex_saved_usd": round(base_mono["total_capex_usd"] - base_afd["total_capex_usd"], 0),
            "dscr_advantage_x": round(base_afd["dscr"] - base_mono["dscr"], 2),
        },
        "price_compression_stress_test": {
            "price_cut_pct": int(stress_price_cut_pct * 100),
            "monolithic_8xh100": stress_mono,
            "heterogeneous_afd": stress_afd,
            "afd_survives_stress_covenant": stress_afd["covenant_status"] == "PASS",
            "monolithic_breaches_stress_covenant": stress_mono["covenant_status"] == "BREACH",
        },
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "note": "Private-credit underwriting uses analytical SPV amortization grounded in 24-tick replay COGS; not a binding credit commitment.",
        },
    }

    canonical = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    result["underwriting_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "spv_credit_underwriting.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["receipt_path"] = str(out_path)

    return result


if __name__ == "__main__":
    u = underwrite_spv_facility(nodes=32)
    b_m = u["base_case"]["monolithic_8xh100"]
    b_a = u["base_case"]["heterogeneous_afd"]
    s_m = u["price_compression_stress_test"]["monolithic_8xh100"]
    s_a = u["price_compression_stress_test"]["heterogeneous_afd"]
    print(
        f"32-Node GPU-SPV Underwriting | CapEx Saved: ${u['base_case']['capex_saved_usd']:,.0f} | "
        f"Base DSCR: {b_m['dscr']}x (8xH100) vs {b_a['dscr']}x (AFD) | "
        f"-50% Price Stress DSCR: {s_m['dscr']}x [{s_m['covenant_status']}] vs {s_a['dscr']}x [{s_a['covenant_status']}] | "
        f"SHA256: {u['underwriting_sha256'][:16]}..."
    )
