"""Pytest suite for Customer Pilot & 3-Gate LOI Proposal Generator."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

import pilot_kit_generator
from pilot_kit_generator import (
    CONSERVATIVE_SAVINGS_CAP_PCT,
    HTML_FILENAME,
    PILOTS_DIR,
    RECEIPT_FILENAME,
    generate_customer_pilot_kit,
    main,
)


def _recompute_sha256(receipt_from_disk: dict) -> str:
    payload = {k: v for k, v in receipt_from_disk.items() if k != "pilot_kit_sha256"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


@pytest.mark.parametrize(
    ("customer_name", "monthly_spend", "tier", "expected_slug", "expected_cluster", "expected_jurisdiction"),
    [
        ("Acme Clinical AI", 120000.0, "air_gapped", "acme-clinical-ai", "onprem-hipaa-01", "ONPREM"),
        ("EuroBank Sovereign", 250000.0, "eu_sovereign", "eurobank-sovereign", "eu-central-gdpr-01", "EU"),
        ("GlobalScale Labs", 80000.0, "global", "globalscale-labs", "us-west-afd-01", "US"),
    ],
)
def test_pilot_kit_disk_generation_all_tiers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    customer_name: str,
    monthly_spend: float,
    tier: str,
    expected_slug: str,
    expected_cluster: str,
    expected_jurisdiction: str,
) -> None:
    """Verify HTML + JSON receipt generation on disk for air_gapped, eu_sovereign, and global tiers."""
    monkeypatch.setattr(pilot_kit_generator, "PILOTS_DIR", tmp_path / "pilots")

    result = generate_customer_pilot_kit(
        customer_name=customer_name,
        monthly_spend_usd=monthly_spend,
        sovereign_tier=tier,
        preset_key="gpt-oss-120b",
        write_disk=True,
    )

    assert result["written_to_disk"] is True
    assert result["customer_slug"] == expected_slug
    assert result["sovereign_tier"] == tier
    assert result["sovereign_route"]["cluster_id"] == expected_cluster
    assert result["sovereign_route"]["jurisdiction"] == expected_jurisdiction
    if tier == "air_gapped":
        assert result["sovereign_route"]["is_air_gapped"] is True

    expected_dir = tmp_path / "pilots" / expected_slug
    html_path = expected_dir / HTML_FILENAME
    receipt_path = expected_dir / RECEIPT_FILENAME

    assert Path(result["html_path"]) == html_path
    assert Path(result["receipt_path"]) == receipt_path
    assert html_path.is_file()
    assert receipt_path.is_file()

    html_text = html_path.read_text(encoding="utf-8")
    receipt_disk = json.loads(receipt_path.read_text(encoding="utf-8"))

    # Epistemic boundary must explicitly declare measured_on_silicon=False
    assert receipt_disk["measured_on_silicon"] is False
    assert receipt_disk["epistemic_boundary"]["measured_on_silicon"] is False
    assert receipt_disk["epistemic_boundary"]["checked_in_simulation"] is True

    # SHA-256 receipt integrity
    sha = receipt_disk["pilot_kit_sha256"]
    assert re.fullmatch(r"[0-9a-f]{64}", sha) is not None
    assert sha == _recompute_sha256(receipt_disk)
    assert sha == result["pilot_kit_sha256"]

    # HTML embeds key customer details, cluster, and matching SHA-256
    assert customer_name in html_text
    assert expected_cluster in html_text
    assert sha in html_text
    assert "measured_on_silicon: false" in html_text


def test_default_pilots_dir_location() -> None:
    """Verify default output root is evidence/pilots inside the project directory."""
    assert PILOTS_DIR.name == "pilots"
    assert PILOTS_DIR.parent.name == "evidence"


def test_conservative_savings_cap_applied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify commercial quoting caps raw shadow savings conservatively at 42.0%."""
    monkeypatch.setattr(pilot_kit_generator, "PILOTS_DIR", tmp_path / "pilots")

    spend = 120000.0
    result = generate_customer_pilot_kit(
        customer_name="CapCheck Corp",
        monthly_spend_usd=spend,
        sovereign_tier="air_gapped",
        write_disk=False,
    )
    econ = result["commercial_economics"]

    assert econ["conservative_savings_cap_pct"] == CONSERVATIVE_SAVINGS_CAP_PCT == 42.0
    assert econ["raw_shadow_savings_pct"] > 42.0
    assert econ["savings_cap_applied"] is True
    assert econ["quoted_savings_pct"] == 42.0

    expected_monthly = round(spend * 0.42, 2)
    expected_annual = round(expected_monthly * 12.0, 2)
    assert econ["projected_monthly_savings_usd"] == expected_monthly
    assert econ["projected_annual_savings_usd"] == expected_annual
    assert econ["projected_monthly_afd_spend_usd"] == round(spend - expected_monthly, 2)
    assert not (tmp_path / "pilots").exists()


def test_conservative_savings_cap_not_triggered_below_42(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify raw savings below 42% are preserved without artificial inflation."""
    monkeypatch.setattr(pilot_kit_generator, "PILOTS_DIR", tmp_path / "pilots")

    real_shadow = pilot_kit_generator.run_customer_shadow_audit

    def _mock_shadow(**kwargs: object) -> dict:
        rep = real_shadow(**kwargs)
        rep["verified_cogs_savings_pct"] = 31.5
        return rep

    monkeypatch.setattr(pilot_kit_generator, "run_customer_shadow_audit", _mock_shadow)

    spend = 100000.0
    result = generate_customer_pilot_kit(
        customer_name="BelowCap Inc",
        monthly_spend_usd=spend,
        sovereign_tier="global",
        write_disk=False,
    )
    econ = result["commercial_economics"]

    assert econ["raw_shadow_savings_pct"] == 31.5
    assert econ["savings_cap_applied"] is False
    assert econ["quoted_savings_pct"] == 31.5
    assert econ["projected_monthly_savings_usd"] == 31500.0
    assert econ["projected_annual_savings_usd"] == 378000.0


def test_three_gate_loi_presence_and_warm_ink_paper_styling(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify all 3 LOI gates appear in JSON and HTML, and HTML uses warm ink-and-paper (zero green)."""
    monkeypatch.setattr(pilot_kit_generator, "PILOTS_DIR", tmp_path / "pilots")

    result = generate_customer_pilot_kit(
        customer_name="InkPaper Health",
        monthly_spend_usd=150000.0,
        sovereign_tier="air_gapped",
        write_disk=True,
    )

    loi = result["three_gate_loi"]
    assert loi["all_gates_passed"] is True
    assert loi["status"] == "LOI_READY_FOR_SIGNATURE"
    assert [g["gate_id"] for g in loi["gates"]] == ["GATE-1", "GATE-2", "GATE-3"]
    assert all(g["passed"] is True for g in loi["gates"])

    html_text = Path(result["html_path"]).read_text(encoding="utf-8")
    for gate_id in ("GATE-1", "GATE-2", "GATE-3"):
        assert gate_id in html_text
    assert "Three-Gate Commercial LOI Conversion Schedule" in html_text
    assert "Non-Binding Pilot Letter of Intent (LOI) Execution" in html_text
    assert "Authorized Signatory" in html_text

    # Warm ink-and-paper palette verification: zero green colors in CSS/HTML
    assert "#f3ede2" in html_text
    assert "#fbf7f0" in html_text
    assert "#2b2622" in html_text
    assert "#9a4a22" in html_text
    lower_html = html_text.lower()
    for forbidden in ("green", "emerald", "lime", "mint", "#10b981", "#22c55e", "#16a34a", "#00ff00"):
        assert forbidden not in lower_html


def test_cli_main_generates_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify CLI main() supports --customer, --spend, and --tier."""
    monkeypatch.setattr(pilot_kit_generator, "PILOTS_DIR", tmp_path / "pilots")

    exit_code = main(["--customer", "NordicBio", "--spend", "95000", "--tier", "eu_sovereign"])
    assert exit_code == 0

    out = capsys.readouterr().out
    assert "NordicBio" in out
    assert "eu-central-gdpr-01" in out
    assert "42.00%" in out

    receipt_path = tmp_path / "pilots" / "nordicbio" / RECEIPT_FILENAME
    html_path = tmp_path / "pilots" / "nordicbio" / HTML_FILENAME
    assert receipt_path.is_file()
    assert html_path.is_file()

    receipt_disk = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt_disk["pilot_kit_sha256"] == _recompute_sha256(receipt_disk)


def test_invalid_inputs_raise() -> None:
    """Verify negative spend and unsupported sovereign tier fail fast."""
    with pytest.raises(ValueError, match="non-negative"):
        generate_customer_pilot_kit(monthly_spend_usd=-100.0, write_disk=False)

    with pytest.raises(ValueError, match="Unsupported sovereign_tier"):
        generate_customer_pilot_kit(sovereign_tier="mars_sovereign", write_disk=False)
