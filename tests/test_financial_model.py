"""Automated financial math invariants and data-room checks for Deliverable 3."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from financial_model import (
    LAB_BENCH_BUDGET_USD,
    SEED_ROUND_USD,
    build_use_of_funds,
    generate_seed_financial_model,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOM_MD = REPO_ROOT / "docs" / "SEED-INVESTOR-DATA-ROOM.md"
EVIDENCE_JSON = REPO_ROOT / "evidence" / "seed_financial_model.json"

BANNED_TERMS = [
    "warehouse",
    "factory floor",
    "supply road",
    "highway",
    "hallway",
    "shelves",
    "scratchpad",
    "kitchen",
    "library",
    "chef",
    "game-changer",
    "unlock massive",
    "supercharge",
    "breakthrough",
    "paradigm",
    "inflection",
    "drastically",
    "seamless",
    "next-gen",
    "revolutionary",
    "ecosystem",
    "moat",
]


def test_seed_round_and_use_of_funds_sum_to_4_5m() -> None:
    items = build_use_of_funds()
    total_usd = sum(item.amount_usd for item in items)
    total_pct = sum(item.share_pct for item in items)
    assert total_usd == pytest.approx(SEED_ROUND_USD, abs=1e-6)
    assert total_pct == pytest.approx(100.0, abs=1e-6)
    assert any(item.amount_usd == LAB_BENCH_BUDGET_USD for item in items)


def test_financial_model_invariants_and_json_output(tmp_path: Path) -> None:
    out_file = tmp_path / "seed_financial_model.json"
    payload = generate_seed_financial_model(write_output=True, output_path=out_file)

    # Required epistemic and model tags
    assert payload["model_type"] == "SEED_OPERATING_PROJECTION"
    assert payload["measured_on_silicon"] is False
    assert payload["gateway_http_measured_locally"] is True
    assert payload["seed_round"]["raise_amount_usd"] == 4_500_000.0
    assert payload["seed_round"]["dedicated_lab_bench_budget_usd"] == 350_000.0

    # Valid JSON written to disk
    assert out_file.is_file()
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert loaded["model_sha256"] == payload["model_sha256"]
    assert len(loaded["revenue_engines"]) == 3

    scenarios = loaded["scenarios"]
    assert set(scenarios.keys()) == {"conservative", "base", "upside"}

    # Verify 36 monthly records and 3 annual summaries per scenario
    for name, sc in scenarios.items():
        assert len(sc["monthly_records"]) == 36, f"{name} must cover 36 months"
        assert len(sc["annual_summaries"]) == 3, f"{name} must cover 3 years"

        # Dedicated $350k physical lab bench budget spent in Year 1
        total_lab_capex = sum(m["lab_bench_capex_usd"] for m in sc["monthly_records"])
        assert total_lab_capex == pytest.approx(350_000.0, abs=0.01)

        # Gross margin bounds: Engine 2 in [75%, 85%], Engine 3 in [70%, 88%],
        # and blended gross margin in [70%, 88%] across every year
        assert 75.0 <= sc["enterprise_license_gross_margin_pct"] <= 85.0
        assert 70.0 <= sc["auditing_telemetry_gross_margin_pct"] <= 88.0
        for ann in sc["annual_summaries"]:
            assert 70.0 <= ann["blended_gross_margin_pct"] <= 88.0, (
                f"{name} Year {ann['year']} blended GM {ann['blended_gross_margin_pct']}% out of 70%-88%"
            )

    # Strict monotonicity: upside > base > conservative ARR in Years 1, 2, and 3
    for year_idx in range(3):
        cons_arr = scenarios["conservative"]["annual_summaries"][year_idx]["ending_arr_usd"]
        base_arr = scenarios["base"]["annual_summaries"][year_idx]["ending_arr_usd"]
        up_arr = scenarios["upside"]["annual_summaries"][year_idx]["ending_arr_usd"]
        assert up_arr > base_arr > cons_arr > 0, (
            f"Year {year_idx + 1} ARR ordering violated: upside={up_arr}, base={base_arr}, conservative={cons_arr}"
        )

    # Base case customer ramp matches 3 -> 18 -> 50 clusters
    base_clusters = [
        ann["eoy_paid_clusters"] for ann in scenarios["base"]["annual_summaries"]
    ]
    assert base_clusters == [3, 18, 50]

    # Positive 18+ month cash runway in Base case
    assert scenarios["base"]["cash_runway_months"] >= 18
    assert scenarios["base"]["annual_summaries"][1]["ending_cash_usd"] > 0


def test_sensitivity_invariants() -> None:
    payload = generate_seed_financial_model(write_output=False)
    rows = {r["case_id"]: r for r in payload["sensitivity_analysis"]}
    assert set(rows.keys()) == {
        "base_baseline",
        "sales_delay_3m",
        "deal_size_minus_25pct",
        "combined_stress",
    }

    base = rows["base_baseline"]
    delay = rows["sales_delay_3m"]
    smaller = rows["deal_size_minus_25pct"]
    combined = rows["combined_stress"]

    # Stress cases must reduce Year 3 ARR and stay below or equal to Base runway
    assert delay["year3_arr_usd"] < base["year3_arr_usd"]
    assert smaller["year3_arr_usd"] < base["year3_arr_usd"]
    assert combined["year3_arr_usd"] < delay["year3_arr_usd"]
    assert combined["year3_arr_usd"] < smaller["year3_arr_usd"]
    assert delay["cash_runway_months"] <= base["cash_runway_months"]
    assert smaller["cash_runway_months"] <= base["cash_runway_months"]
    assert combined["cash_runway_months"] <= base["cash_runway_months"]
    assert combined["cash_runway_months"] >= 18


def test_cli_generates_valid_evidence_json() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "financial_model.py")],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "SEED_OPERATING_PROJECTION" in proc.stdout
    assert EVIDENCE_JSON.is_file()
    data = json.loads(EVIDENCE_JSON.read_text(encoding="utf-8"))
    assert data["model_type"] == "SEED_OPERATING_PROJECTION"
    assert data["measured_on_silicon"] is False


def test_seed_investor_data_room_doc_quality_and_links() -> None:
    assert DATA_ROOM_MD.is_file(), "docs/SEED-INVESTOR-DATA-ROOM.md must exist"
    text = DATA_ROOM_MD.read_text(encoding="utf-8")
    lower = text.lower()

    # Zero banned clichés or analogies
    found = [
        term
        for term in BANNED_TERMS
        if re.search(rf"\b{re.escape(term)}\b", lower) is not None
    ]
    assert not found, f"SEED-INVESTOR-DATA-ROOM.md contains banned terms: {found}"

    # Required epistemic tags and plain-English jargon explanations
    assert "seed_operating_projection" in lower
    assert "measured_on_silicon: false" in lower
    assert "per $1 of sales" in lower or "per \\$1 of sales" in lower
    assert "months of cash in the bank" in lower
    assert "$4,500,000" in text or "\\$4,500,000" in text
    assert "$350,000" in text or "\\$350,000" in text

    # Every relative markdown link in the Data Room Index must resolve to an existing file
    links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    assert len(links) >= 12, "Data Room Index should link to existing code, tests, whitepaper, and decks"
    for rel in links:
        if rel.startswith(("http://", "https://", "#")):
            continue
        target = (DATA_ROOM_MD.parent / rel).resolve()
        assert target.exists(), f"Broken Data Room link: {rel} -> {target}"
