"""Pytest suite for the 10-Control Enterprise Security & Compliance Auditor."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from compliance_auditor import (
    EVIDENCE_DIR,
    EVIDENCE_PACK_FILENAME,
    HTML_BRIEF_FILENAME,
    run_compliance_audit,
)

EXPECTED_CONTROL_IDS = (
    "SOC2-CC6.1",
    "SOC2-CC6.7",
    "SOC2-CC7.2",
    "HIPAA-164.312",
    "GDPR-Art44",
    "NIST-AI-RMF-1",
    "NIST-AI-RMF-2",
    "FINOPS-01",
    "RESILIENCE-01",
    "EPISTEMIC-01",
)


def _recompute_sha256(report: dict) -> str:
    payload = {
        k: v
        for k, v in report.items()
        if k not in {"compliance_sha256", "evidence_pack_path", "html_brief_path", "artifacts"}
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def test_all_10_controls_pass_live() -> None:
    report = run_compliance_audit(write_artifacts=False)

    assert report["schema"] == "inference_north_star.compliance_evidence_pack.v1"
    assert report["total_controls"] == 10
    assert report["passed_controls"] == 10
    assert report["failed_controls"] == 0
    assert report["all_passed"] is True
    assert report["overall_status"] == "ALL_CONTROLS_PASSED"
    assert "evidence_pack_path" not in report
    assert "html_brief_path" not in report

    controls_by_id = {c["control_id"]: c for c in report["controls"]}
    assert tuple(controls_by_id.keys()) == EXPECTED_CONTROL_IDS
    for cid in EXPECTED_CONTROL_IDS:
        ctrl = controls_by_id[cid]
        assert ctrl["passed"] is True, f"Control {cid} failed: {ctrl}"
        assert ctrl["status"] == "PASS"

    # Spot-check live evidence from each control
    assert controls_by_id["SOC2-CC6.1"]["evidence"]["missing_token_status"] == 401
    assert controls_by_id["SOC2-CC6.1"]["evidence"]["valid_token_status"] == 200
    assert controls_by_id["SOC2-CC6.7"]["evidence"]["X-Content-Type-Options"] == "nosniff"
    assert controls_by_id["SOC2-CC6.7"]["evidence"]["X-Frame-Options"] == "DENY"
    assert controls_by_id["SOC2-CC6.7"]["evidence"]["Referrer-Policy"] == "no-referrer"
    assert controls_by_id["SOC2-CC7.2"]["evidence"]["valid_chain"] is True
    assert controls_by_id["SOC2-CC7.2"]["evidence"]["tamper_detected"] is True
    assert controls_by_id["HIPAA-164.312"]["evidence"]["sovereign_route_violation_raised"] is True
    assert controls_by_id["GDPR-Art44"]["evidence"]["jurisdiction"] == "EU"
    assert controls_by_id["GDPR-Art44"]["evidence"]["fail_closed_when_eu_down"] is True
    assert controls_by_id["NIST-AI-RMF-1"]["evidence"]["clean_accuracy_delta_pct"] <= 1.0
    assert controls_by_id["NIST-AI-RMF-1"]["evidence"]["drifted_eval_passed"] is False
    assert controls_by_id["NIST-AI-RMF-2"]["evidence"]["aborted_at_pct"] == 5
    assert controls_by_id["FINOPS-01"]["evidence"]["budget_exceeded_raised"] is True
    assert controls_by_id["RESILIENCE-01"]["evidence"]["air_gapped_leaks"] == 0
    assert controls_by_id["EPISTEMIC-01"]["evidence"]["measured_on_silicon"] is False
    assert controls_by_id["EPISTEMIC-01"]["evidence"]["status"] == "BLOCKED_PRE_SILICON"


def test_sha256_receipt_and_artifacts_persist_cleanly() -> None:
    report = run_compliance_audit(write_artifacts=True)

    sha = report["compliance_sha256"]
    assert isinstance(sha, str) and len(sha) == 64
    assert re.fullmatch(r"[0-9a-f]{64}", sha) is not None
    assert sha == _recompute_sha256(report)

    pack_path = Path(report["evidence_pack_path"])
    html_path = Path(report["html_brief_path"])
    assert pack_path == EVIDENCE_DIR / EVIDENCE_PACK_FILENAME
    assert html_path == EVIDENCE_DIR / HTML_BRIEF_FILENAME
    assert pack_path.exists()
    assert html_path.exists()

    persisted = json.loads(pack_path.read_text(encoding="utf-8"))
    assert persisted["compliance_sha256"] == sha
    assert persisted["compliance_sha256"] == _recompute_sha256(persisted)
    assert persisted["passed_controls"] == 10

    html_text = html_path.read_text(encoding="utf-8")
    assert sha in html_text
    assert "@media print" in html_text
    assert "measured_on_silicon: false" in html_text
    for cid in EXPECTED_CONTROL_IDS:
        assert cid in html_text


def test_printable_html_brief_contains_zero_green_css_rules() -> None:
    report = run_compliance_audit(write_artifacts=True)
    html_text = Path(report["html_brief_path"]).read_text(encoding="utf-8")

    style_blocks = re.findall(r"<style[^>]*>(.*?)</style>", html_text, flags=re.DOTALL | re.IGNORECASE)
    assert len(style_blocks) >= 1
    css_rules = re.sub(r"/\*.*?\*/", "", "\n".join(style_blocks), flags=re.DOTALL)

    # Zero green named colors or green hex values
    assert re.search(r"\bgreen\b|\blime\b|\bemerald\b|\bolive\b|\bteal\b", css_rules, re.IGNORECASE) is None
    assert (
        re.search(
            r"#00ff00|#0f0\b|#10b981|#22c55e|#16a34a|#008000|#15803d|#2e7d32|#4ade80",
            css_rules,
            re.IGNORECASE,
        )
        is None
    )

    # Verify warm ink-and-paper palette tokens are present
    assert "--paper: #f3ede2;" in css_rules
    assert "--ink: #2b2622;" in css_rules
    assert "--accent: #9a4a22;" in css_rules

    # Ensure no hex color in CSS has a green-dominant channel (G > R and G > B)
    for hex_match in re.findall(r"#([0-9a-fA-F]{6})\b", css_rules):
        r = int(hex_match[0:2], 16)
        g = int(hex_match[2:4], 16)
        b = int(hex_match[4:6], 16)
        assert not (g > r and g > b), f"Green-dominant hex color #{hex_match} found in CSS"
