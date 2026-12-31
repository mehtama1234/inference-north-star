"""Seed Investor 3-Year Operating & Financial Model (`inference-north-star`).

Zero-dependency Python 3.12 financial projection engine modeling a $4.5M Seed
Round across three scenarios (conservative, base, upside) over 36 months
(Years 1-3) across three revenue engines:
  1. Open-Source Core (Apache-2.0 free funnel driving 30-day shadow-mode trials)
  2. Enterprise Neutral Control & Privacy License (75%-85% gross margin;
     priced per managed server cabinet/cluster)
  3. Automated Chip-Code Safety Auditing & Lender Telemetry (70%-88% gross
     margin; priced per chip-code safety audit + ongoing rack-health feed)

Epistemic Boundary:
  - model_type: "SEED_OPERATING_PROJECTION"
  - measured_on_silicon: false
  - gateway_http_measured_locally: true

CLI usage:
  python financial_model.py
  python financial_model.py --output evidence/seed_financial_model.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"
DEFAULT_OUTPUT_PATH = EVIDENCE_DIR / "seed_financial_model.json"

SEED_ROUND_USD = 4_500_000.0
LAB_BENCH_BUDGET_USD = 350_000.0
HORIZON_MONTHS = 36


@dataclass(frozen=True)
class UseOfFundsItem:
    category: str
    plain_english_purpose: str
    amount_usd: float
    share_pct: float


@dataclass(frozen=True)
class PricingAssumptions:
    oss_core_annual_usd: float = 0.0
    enterprise_license_annual_per_cluster_usd: float = 60_000.0
    lender_telemetry_annual_per_cluster_usd: float = 18_000.0
    chip_safety_audit_fee_usd: float = 25_000.0
    lender_telemetry_attach_rate: float = 0.60


@dataclass(frozen=True)
class HeadcountCosts:
    engineering_monthly_usd: float = 18_500.0
    hardware_bench_monthly_usd: float = 17_500.0
    enterprise_sales_monthly_usd: float = 16_500.0


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    label: str
    # End-of-year paid enterprise clusters (Months 12, 24, 36)
    eoy_clusters: tuple[int, int, int]
    # Annual chip-code safety audits completed in Years 1, 2, 3
    annual_chip_audits: tuple[int, int, int]
    # End-of-year active free Apache-2.0 installs & shadow-mode trials
    eoy_oss_installs: tuple[int, int, int]
    eoy_shadow_trials: tuple[int, int, int]
    # Gross margins (fraction kept per $1 of sales)
    enterprise_license_gross_margin: float  # must be in [0.75, 0.85]
    auditing_telemetry_gross_margin: float  # must be in [0.70, 0.88]
    # Headcount plan by period: (M1-6, M7-12, M13-24, M25-36)
    # Each tuple is (engineering, hardware_bench, enterprise_sales)
    headcount_plan: tuple[
        tuple[int, int, int],
        tuple[int, int, int],
        tuple[int, int, int],
        tuple[int, int, int],
    ]
    # Monthly non-payroll operating overhead by year (Y1, Y2, Y3)
    non_payroll_monthly_opex: tuple[float, float, float]


@dataclass(frozen=True)
class MonthlyRecord:
    month: int
    year: int
    active_oss_installs: int
    active_shadow_trials: int
    paid_clusters: int
    telemetry_clusters: int
    chip_audits_completed: float
    engineering_headcount: int
    hardware_bench_headcount: int
    enterprise_sales_headcount: int
    total_headcount: int
    oss_revenue_usd: float
    enterprise_license_revenue_usd: float
    auditing_telemetry_revenue_usd: float
    total_revenue_usd: float
    cogs_usd: float
    gross_profit_usd: float
    gross_margin_pct: float
    payroll_opex_usd: float
    non_payroll_opex_usd: float
    total_opex_usd: float
    lab_bench_capex_usd: float
    gross_burn_usd: float
    net_burn_usd: float
    ending_cash_usd: float
    arr_usd: float


@dataclass(frozen=True)
class AnnualSummary:
    year: int
    eoy_oss_installs: int
    eoy_shadow_trials: int
    eoy_paid_clusters: int
    eoy_telemetry_clusters: int
    chip_audits_total: int
    eoy_headcount: dict[str, int]
    enterprise_license_revenue_usd: float
    auditing_telemetry_revenue_usd: float
    total_revenue_usd: float
    cogs_usd: float
    gross_profit_usd: float
    blended_gross_margin_pct: float
    total_opex_usd: float
    lab_bench_capex_usd: float
    ebitda_usd: float
    net_cash_change_usd: float
    ending_cash_usd: float
    ending_arr_usd: float
    avg_monthly_gross_burn_usd: float
    avg_monthly_net_burn_usd: float


@dataclass(frozen=True)
class ScenarioProjection:
    name: str
    label: str
    seed_round_usd: float
    lab_bench_budget_usd: float
    enterprise_license_gross_margin_pct: float
    auditing_telemetry_gross_margin_pct: float
    cash_runway_months: int
    survives_36m_horizon: bool
    cash_flow_positive_month: int | None
    peak_monthly_net_burn_usd: float
    minimum_cash_balance_usd: float
    annual_summaries: list[AnnualSummary]
    monthly_records: list[MonthlyRecord]


@dataclass(frozen=True)
class SensitivityRow:
    case_id: str
    description: str
    sales_cycle_delay_months: int
    deal_size_multiplier: float
    year1_arr_usd: float
    year2_arr_usd: float
    year3_arr_usd: float
    year3_revenue_usd: float
    blended_gross_margin_y3_pct: float
    cash_runway_months: int
    ending_cash_y2_usd: float
    delta_y3_arr_vs_base_usd: float
    delta_runway_months_vs_base: int


def build_use_of_funds() -> list[UseOfFundsItem]:
    """Exact $4.5M Seed Round Use of Funds allocation summing to 100.0%."""
    items = [
        UseOfFundsItem(
            category="Core Engineering & Chip-Code Safety Team",
            plain_english_purpose=(
                "Systems engineers building the neutral multi-chip router, automated "
                "chip-code safety verifier, and local air-gapped privacy lock."
            ),
            amount_usd=2_160_000.0,
            share_pct=48.0,
        ),
        UseOfFundsItem(
            category="Enterprise Sales & Design-Partner Pilots",
            plain_english_purpose=(
                "Founding enterprise sellers and field engineers converting free "
                "30-day shadow-mode trials into paid annual cluster licenses."
            ),
            amount_usd=945_000.0,
            share_pct=21.0,
        ),
        UseOfFundsItem(
            category="Dedicated Physical Lab Bench & Qualification Rig",
            plain_english_purpose=(
                "20 kW air-cooled test cabinet, mixed-chip server nodes, calibrated "
                "power meters, and thermal probes required to pass all 5 hardware gates."
            ),
            amount_usd=LAB_BENCH_BUDGET_USD,
            share_pct=7.8,
        ),
        UseOfFundsItem(
            category="Security Audits, Compliance & Legal",
            plain_english_purpose=(
                "Independent SOC2 Type II audit, HIPAA security validation, "
                "Apache-2.0 and enterprise contract legal counsel, and IP filings."
            ),
            amount_usd=405_000.0,
            share_pct=9.0,
        ),
        UseOfFundsItem(
            category="Cloud CI Infrastructure, Operations & Cash Reserve",
            plain_english_purpose=(
                "Automated test infrastructure, customer demo environments, "
                "accounting, insurance, and operating cash buffer."
            ),
            amount_usd=640_000.0,
            share_pct=14.2,
        ),
    ]
    return items


def default_scenario_configs() -> dict[str, ScenarioConfig]:
    """Conservative, Base, and Upside 36-month operating assumptions."""
    return {
        "conservative": ScenarioConfig(
            name="conservative",
            label="Conservative (Slower Enterprise Ramp, Lean Hiring)",
            eoy_clusters=(2, 10, 28),
            annual_chip_audits=(2, 6, 14),
            eoy_oss_installs=(140, 520, 1_350),
            eoy_shadow_trials=(14, 52, 130),
            enterprise_license_gross_margin=0.78,
            auditing_telemetry_gross_margin=0.74,
            headcount_plan=(
                (3, 1, 1),  # Months 1-6: 5 total
                (4, 1, 1),  # Months 7-12: 6 total
                (5, 2, 2),  # Months 13-24: 9 total
                (6, 2, 3),  # Months 25-36: 11 total
            ),
            non_payroll_monthly_opex=(18_000.0, 24_000.0, 30_000.0),
        ),
        "base": ScenarioConfig(
            name="base",
            label="Base Case (3 Pilot Rooms Y1 -> 18 Clusters Y2 -> 50 Clusters Y3)",
            eoy_clusters=(3, 18, 50),
            annual_chip_audits=(4, 12, 28),
            eoy_oss_installs=(250, 1_000, 2_800),
            eoy_shadow_trials=(25, 95, 240),
            enterprise_license_gross_margin=0.82,
            auditing_telemetry_gross_margin=0.78,
            headcount_plan=(
                (4, 1, 1),  # Months 1-6: 6 total
                (5, 2, 1),  # Months 7-12: 8 total
                (6, 2, 2),  # Months 13-24: 10 total
                (8, 2, 4),  # Months 25-36: 14 total
            ),
            non_payroll_monthly_opex=(22_000.0, 28_000.0, 38_000.0),
        ),
        "upside": ScenarioConfig(
            name="upside",
            label="Upside (Fast Partner Co-Sell & Challenger-Chip Demand)",
            eoy_clusters=(5, 28, 75),
            annual_chip_audits=(6, 18, 40),
            eoy_oss_installs=(400, 1_650, 4_500),
            eoy_shadow_trials=(40, 160, 400),
            enterprise_license_gross_margin=0.84,
            auditing_telemetry_gross_margin=0.83,
            headcount_plan=(
                (4, 1, 1),  # Months 1-6: 6 total
                (5, 2, 2),  # Months 7-12: 9 total
                (7, 2, 4),  # Months 13-24: 13 total
                (10, 3, 5),  # Months 25-36: 18 total
            ),
            non_payroll_monthly_opex=(24_000.0, 34_000.0, 46_000.0),
        ),
    }


def _interpolate_series(eoy_targets: tuple[int, int, int], month: int) -> int:
    """Linearly ramp integer counts across Months 1-36 using EOY anchors."""
    y1, y2, y3 = eoy_targets
    if month <= 12:
        # First paid conversions start in Month 4 after initial 30-day shadow trials
        if month < 4:
            return 0
        progress = (month - 3) / 9.0
        return int(round(y1 * progress))
    if month <= 24:
        progress = (month - 12) / 12.0
        return int(round(y1 + (y2 - y1) * progress))
    progress = (month - 24) / 12.0
    return int(round(y2 + (y3 - y2) * progress))


def _interpolate_oss_series(eoy_targets: tuple[int, int, int], month: int) -> int:
    """Ramp free Apache-2.0 installs and shadow trials starting in Month 1."""
    y1, y2, y3 = eoy_targets
    if month <= 12:
        return max(1, int(round(y1 * (month / 12.0))))
    if month <= 24:
        return int(round(y1 + (y2 - y1) * ((month - 12) / 12.0)))
    return int(round(y2 + (y3 - y2) * ((month - 24) / 12.0)))


def _headcount_for_month(config: ScenarioConfig, month: int) -> tuple[int, int, int]:
    if month <= 6:
        return config.headcount_plan[0]
    if month <= 12:
        return config.headcount_plan[1]
    if month <= 24:
        return config.headcount_plan[2]
    return config.headcount_plan[3]


def _lab_bench_capex_for_month(month: int) -> float:
    """Deploy the $350,000 physical lab bench budget evenly across Months 2-8."""
    if 2 <= month <= 8:
        return LAB_BENCH_BUDGET_USD / 7.0
    return 0.0


def simulate_scenario(
    config: ScenarioConfig,
    *,
    pricing: PricingAssumptions | None = None,
    headcount_costs: HeadcountCosts | None = None,
    seed_round_usd: float = SEED_ROUND_USD,
    sales_cycle_delay_months: int = 0,
    deal_size_multiplier: float = 1.0,
) -> ScenarioProjection:
    """Run a 36-month operating, P&L, and cash-runway simulation."""
    pricing = pricing or PricingAssumptions()
    headcount_costs = headcount_costs or HeadcountCosts()

    if not (0.75 <= config.enterprise_license_gross_margin <= 0.85):
        raise ValueError("Enterprise license gross margin must be between 75% and 85%.")
    if not (0.70 <= config.auditing_telemetry_gross_margin <= 0.88):
        raise ValueError("Auditing & telemetry gross margin must be between 70% and 88%.")

    monthly_enterprise_price = (
        pricing.enterprise_license_annual_per_cluster_usd / 12.0
    ) * deal_size_multiplier
    monthly_telemetry_price = (
        pricing.lender_telemetry_annual_per_cluster_usd / 12.0
    ) * deal_size_multiplier
    effective_audit_fee = pricing.chip_safety_audit_fee_usd * deal_size_multiplier

    cash_balance = seed_round_usd
    cash_runway_months: int | None = None
    cash_flow_positive_month: int | None = None
    peak_monthly_net_burn = 0.0
    minimum_cash_balance = seed_round_usd

    monthly_records: list[MonthlyRecord] = []

    for month in range(1, HORIZON_MONTHS + 1):
        year = (month - 1) // 12 + 1
        effective_sales_month = max(0, month - sales_cycle_delay_months)

        oss_installs = _interpolate_oss_series(config.eoy_oss_installs, month)
        shadow_trials = _interpolate_oss_series(config.eoy_shadow_trials, month)

        paid_clusters = (
            _interpolate_series(config.eoy_clusters, effective_sales_month)
            if effective_sales_month > 0
            else 0
        )
        telemetry_clusters = int(round(paid_clusters * pricing.lender_telemetry_attach_rate))

        # Chip-code safety audits follow the delayed sales ramp as well
        if effective_sales_month < 4:
            audits_this_month = 0.0
        else:
            audit_year_idx = min(2, (effective_sales_month - 1) // 12)
            active_months_in_year = 9.0 if audit_year_idx == 0 else 12.0
            audits_this_month = config.annual_chip_audits[audit_year_idx] / active_months_in_year

        eng_hc, hw_hc, sales_hc = _headcount_for_month(config, month)
        total_hc = eng_hc + hw_hc + sales_hc

        # Revenue across the 3 engines
        oss_rev = 0.0
        ent_rev = paid_clusters * monthly_enterprise_price
        telemetry_rev = telemetry_clusters * monthly_telemetry_price
        audit_rev = audits_this_month * effective_audit_fee
        auditing_telemetry_rev = telemetry_rev + audit_rev
        total_rev = oss_rev + ent_rev + auditing_telemetry_rev

        # Direct cost of delivering service (COGS)
        ent_cogs = ent_rev * (1.0 - config.enterprise_license_gross_margin)
        aud_tel_cogs = auditing_telemetry_rev * (1.0 - config.auditing_telemetry_gross_margin)
        total_cogs = ent_cogs + aud_tel_cogs
        gross_profit = total_rev - total_cogs
        gross_margin_pct = (gross_profit / total_rev * 100.0) if total_rev > 0 else 0.0

        # Operating expenses & lab bench capital spend
        payroll_opex = (
            eng_hc * headcount_costs.engineering_monthly_usd
            + hw_hc * headcount_costs.hardware_bench_monthly_usd
            + sales_hc * headcount_costs.enterprise_sales_monthly_usd
        )
        non_payroll_opex = config.non_payroll_monthly_opex[year - 1]
        total_opex = payroll_opex + non_payroll_opex
        lab_capex = _lab_bench_capex_for_month(month)

        gross_burn = total_cogs + total_opex + lab_capex
        net_burn = gross_burn - total_rev

        if net_burn > peak_monthly_net_burn:
            peak_monthly_net_burn = net_burn
        if net_burn <= 0 and cash_flow_positive_month is None:
            cash_flow_positive_month = month

        prev_cash = cash_balance
        cash_balance = prev_cash - net_burn
        if cash_balance < minimum_cash_balance:
            minimum_cash_balance = cash_balance

        if cash_runway_months is None and cash_balance <= 0:
            cash_runway_months = month - 1

        # Annualized Recurring Run-Rate (ARR):
        # 12x recurring enterprise cluster licenses + 12x rack-health telemetry feeds
        # + annualized chip-code safety audit contract run-rate
        arr_usd = (ent_rev + telemetry_rev + audit_rev) * 12.0

        monthly_records.append(
            MonthlyRecord(
                month=month,
                year=year,
                active_oss_installs=oss_installs,
                active_shadow_trials=shadow_trials,
                paid_clusters=paid_clusters,
                telemetry_clusters=telemetry_clusters,
                chip_audits_completed=round(audits_this_month, 2),
                engineering_headcount=eng_hc,
                hardware_bench_headcount=hw_hc,
                enterprise_sales_headcount=sales_hc,
                total_headcount=total_hc,
                oss_revenue_usd=round(oss_rev, 2),
                enterprise_license_revenue_usd=round(ent_rev, 2),
                auditing_telemetry_revenue_usd=round(auditing_telemetry_rev, 2),
                total_revenue_usd=round(total_rev, 2),
                cogs_usd=round(total_cogs, 2),
                gross_profit_usd=round(gross_profit, 2),
                gross_margin_pct=round(gross_margin_pct, 2),
                payroll_opex_usd=round(payroll_opex, 2),
                non_payroll_opex_usd=round(non_payroll_opex, 2),
                total_opex_usd=round(total_opex, 2),
                lab_bench_capex_usd=round(lab_capex, 2),
                gross_burn_usd=round(gross_burn, 2),
                net_burn_usd=round(net_burn, 2),
                ending_cash_usd=round(cash_balance, 2),
                arr_usd=round(arr_usd, 2),
            )
        )

    # Cap reported runway at the 36-month modeled horizon when cash stays positive
    survives_36m_horizon = cash_runway_months is None
    if cash_runway_months is None:
        cash_runway_months = HORIZON_MONTHS

    annual_summaries: list[AnnualSummary] = []
    for year in (1, 2, 3):
        year_rows = [r for r in monthly_records if r.year == year]
        last = year_rows[-1]
        ent_rev_yr = sum(r.enterprise_license_revenue_usd for r in year_rows)
        aud_tel_rev_yr = sum(r.auditing_telemetry_revenue_usd for r in year_rows)
        total_rev_yr = sum(r.total_revenue_usd for r in year_rows)
        cogs_yr = sum(r.cogs_usd for r in year_rows)
        gp_yr = sum(r.gross_profit_usd for r in year_rows)
        blended_gm_pct = (gp_yr / total_rev_yr * 100.0) if total_rev_yr > 0 else 0.0
        opex_yr = sum(r.total_opex_usd for r in year_rows)
        capex_yr = sum(r.lab_bench_capex_usd for r in year_rows)
        ebitda_yr = gp_yr - opex_yr
        net_cash_change = -sum(r.net_burn_usd for r in year_rows)
        avg_gross_burn = sum(r.gross_burn_usd for r in year_rows) / 12.0
        avg_net_burn = sum(r.net_burn_usd for r in year_rows) / 12.0

        annual_summaries.append(
            AnnualSummary(
                year=year,
                eoy_oss_installs=last.active_oss_installs,
                eoy_shadow_trials=last.active_shadow_trials,
                eoy_paid_clusters=last.paid_clusters,
                eoy_telemetry_clusters=last.telemetry_clusters,
                chip_audits_total=int(round(sum(r.chip_audits_completed for r in year_rows))),
                eoy_headcount={
                    "engineering": last.engineering_headcount,
                    "hardware_bench": last.hardware_bench_headcount,
                    "enterprise_sales": last.enterprise_sales_headcount,
                    "total": last.total_headcount,
                },
                enterprise_license_revenue_usd=round(ent_rev_yr, 2),
                auditing_telemetry_revenue_usd=round(aud_tel_rev_yr, 2),
                total_revenue_usd=round(total_rev_yr, 2),
                cogs_usd=round(cogs_yr, 2),
                gross_profit_usd=round(gp_yr, 2),
                blended_gross_margin_pct=round(blended_gm_pct, 2),
                total_opex_usd=round(opex_yr, 2),
                lab_bench_capex_usd=round(capex_yr, 2),
                ebitda_usd=round(ebitda_yr, 2),
                net_cash_change_usd=round(net_cash_change, 2),
                ending_cash_usd=round(last.ending_cash_usd, 2),
                ending_arr_usd=round(last.arr_usd, 2),
                avg_monthly_gross_burn_usd=round(avg_gross_burn, 2),
                avg_monthly_net_burn_usd=round(avg_net_burn, 2),
            )
        )

    return ScenarioProjection(
        name=config.name,
        label=config.label,
        seed_round_usd=seed_round_usd,
        lab_bench_budget_usd=LAB_BENCH_BUDGET_USD,
        enterprise_license_gross_margin_pct=round(
            config.enterprise_license_gross_margin * 100.0, 2
        ),
        auditing_telemetry_gross_margin_pct=round(
            config.auditing_telemetry_gross_margin * 100.0, 2
        ),
        cash_runway_months=cash_runway_months,
        survives_36m_horizon=survives_36m_horizon,
        cash_flow_positive_month=cash_flow_positive_month,
        peak_monthly_net_burn_usd=round(peak_monthly_net_burn, 2),
        minimum_cash_balance_usd=round(minimum_cash_balance, 2),
        annual_summaries=annual_summaries,
        monthly_records=monthly_records,
    )


def build_sensitivity_table(
    base_config: ScenarioConfig,
    base_projection: ScenarioProjection,
    *,
    pricing: PricingAssumptions | None = None,
    headcount_costs: HeadcountCosts | None = None,
) -> list[SensitivityRow]:
    """Stress-test Base Case for slower enterprise sales and smaller deal sizes."""
    cases = [
        ("base_baseline", "Base Case (No Delay, Full Deal Size)", 0, 1.00),
        (
            "sales_delay_3m",
            "Enterprise Sales Take 3 Months Longer (+3 mo delay)",
            3,
            1.00,
        ),
        (
            "deal_size_minus_25pct",
            "Average Deal Size 25% Smaller (0.75x pricing)",
            0,
            0.75,
        ),
        (
            "combined_stress",
            "Combined Stress (+3 mo delay AND 25% smaller deals)",
            3,
            0.75,
        ),
    ]

    base_y3_arr = base_projection.annual_summaries[2].ending_arr_usd
    base_runway = base_projection.cash_runway_months

    rows: list[SensitivityRow] = []
    for case_id, desc, delay_m, deal_mult in cases:
        proj = simulate_scenario(
            base_config,
            pricing=pricing,
            headcount_costs=headcount_costs,
            sales_cycle_delay_months=delay_m,
            deal_size_multiplier=deal_mult,
        )
        y1, y2, y3 = proj.annual_summaries
        rows.append(
            SensitivityRow(
                case_id=case_id,
                description=desc,
                sales_cycle_delay_months=delay_m,
                deal_size_multiplier=deal_mult,
                year1_arr_usd=y1.ending_arr_usd,
                year2_arr_usd=y2.ending_arr_usd,
                year3_arr_usd=y3.ending_arr_usd,
                year3_revenue_usd=y3.total_revenue_usd,
                blended_gross_margin_y3_pct=y3.blended_gross_margin_pct,
                cash_runway_months=proj.cash_runway_months,
                ending_cash_y2_usd=y2.ending_cash_usd,
                delta_y3_arr_vs_base_usd=round(y3.ending_arr_usd - base_y3_arr, 2),
                delta_runway_months_vs_base=proj.cash_runway_months - base_runway,
            )
        )
    return rows


def generate_seed_financial_model(
    *,
    write_output: bool = True,
    output_path: Path = DEFAULT_OUTPUT_PATH,
) -> dict[str, Any]:
    """Build the complete Seed Investor 3-Year Financial Model payload."""
    pricing = PricingAssumptions()
    headcount_costs = HeadcountCosts()
    configs = default_scenario_configs()
    use_of_funds = build_use_of_funds()

    projections = {
        name: simulate_scenario(cfg, pricing=pricing, headcount_costs=headcount_costs)
        for name, cfg in configs.items()
    }
    sensitivity = build_sensitivity_table(
        configs["base"],
        projections["base"],
        pricing=pricing,
        headcount_costs=headcount_costs,
    )

    payload: dict[str, Any] = {
        "schema": "inference_north_star.seed_financial_model.v1",
        "model_type": "SEED_OPERATING_PROJECTION",
        "measured_on_silicon": False,
        "gateway_http_measured_locally": True,
        "generated_unix_ts": int(time.time()),
        "epistemic_note": (
            "All 36-month customer ramps, revenue, burn, and runway numbers are "
            "pre-hardware operating projections (measured_on_silicon: false). "
            "Local control-plane software controls are verified live on host hardware "
            "(gateway_http_measured_locally: true)."
        ),
        "seed_round": {
            "raise_amount_usd": SEED_ROUND_USD,
            "horizon_months": HORIZON_MONTHS,
            "dedicated_lab_bench_budget_usd": LAB_BENCH_BUDGET_USD,
            "use_of_funds": [asdict(item) for item in use_of_funds],
        },
        "revenue_engines": [
            {
                "id": "engine_1_open_source_core",
                "name": "Open-Source Core (Apache-2.0)",
                "pricing_model": "Free ($0/year) self-hosted control plane driving 30-day shadow-mode trials",
                "target_gross_margin_band_pct": [0.0, 0.0],
                "role": "Top-of-funnel developer adoption and proof of savings on customer logs",
            },
            {
                "id": "engine_2_enterprise_neutral_control",
                "name": "Enterprise Neutral Control & Privacy License",
                "pricing_model": f"${int(pricing.enterprise_license_annual_per_cluster_usd):,}/year per managed server cabinet/cluster",
                "target_gross_margin_band_pct": [75.0, 85.0],
                "cents_kept_per_dollar_of_sales": "75c-85c kept per $1 of sales",
            },
            {
                "id": "engine_3_chip_audit_and_lender_telemetry",
                "name": "Automated Chip-Code Safety Auditing & Lender Telemetry",
                "pricing_model": (
                    f"${int(pricing.chip_safety_audit_fee_usd):,}/chip-code safety audit + "
                    f"${int(pricing.lender_telemetry_annual_per_cluster_usd):,}/year ongoing rack-health feed"
                ),
                "target_gross_margin_band_pct": [70.0, 88.0],
                "cents_kept_per_dollar_of_sales": "70c-88c kept per $1 of sales",
            },
        ],
        "assumptions": {
            "pricing": asdict(pricing),
            "headcount_monthly_fully_loaded_usd": asdict(headcount_costs),
        },
        "scenarios": {
            name: asdict(proj) for name, proj in projections.items()
        },
        "sensitivity_analysis": [asdict(row) for row in sensitivity],
    }

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    payload["model_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_output:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return payload


def _format_cli_summary(payload: dict[str, Any]) -> str:
    lines = [
        "=== Inference North Star: $4.5M Seed 3-Year Financial Model ===",
        f"model_type: {payload['model_type']} | measured_on_silicon: {payload['measured_on_silicon']}",
        f"Seed Raise: ${payload['seed_round']['raise_amount_usd']:,.0f} | "
        f"Lab Bench Budget: ${payload['seed_round']['dedicated_lab_bench_budget_usd']:,.0f}",
        "",
        "Scenario Summary (Year 1 / Year 2 / Year 3 ARR | Y3 Blended GM | Cash Runway):",
    ]
    for name in ("conservative", "base", "upside"):
        sc = payload["scenarios"][name]
        y1, y2, y3 = sc["annual_summaries"]
        lines.append(
            f"  - {name:<12}: "
            f"Y1 ARR ${y1['ending_arr_usd']:>10,.0f} | "
            f"Y2 ARR ${y2['ending_arr_usd']:>10,.0f} | "
            f"Y3 ARR ${y3['ending_arr_usd']:>10,.0f} | "
            f"Y3 GM {y3['blended_gross_margin_pct']:>5.1f}% | "
            f"Runway {sc['cash_runway_months']:>2d} mo"
        )
    lines.append("")
    lines.append("Base Case Sensitivity Table:")
    for row in payload["sensitivity_analysis"]:
        lines.append(
            f"  - {row['case_id']:<22}: "
            f"Y3 ARR ${row['year3_arr_usd']:>10,.0f} "
            f"(delta ${row['delta_y3_arr_vs_base_usd']:>+10,.0f}) | "
            f"Runway {row['cash_runway_months']:>2d} mo"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the $4.5M Seed 3-Year Financial Model and export JSON evidence."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT_PATH,
        help="Path to write structured JSON output (default: evidence/seed_financial_model.json)",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Print summary without writing JSON file.",
    )
    args = parser.parse_args()
    payload = generate_seed_financial_model(
        write_output=not args.no_write,
        output_path=args.output,
    )
    print(_format_cli_summary(payload))
    if not args.no_write:
        print(f"\nWrote: {args.output}")


if __name__ == "__main__":
    main()
