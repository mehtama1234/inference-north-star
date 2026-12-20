"""Verification tests for Step 4 v3 Customer Shadow Audit & Audit-Chain UI controls."""

from __future__ import annotations

from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
INDEX_HTML = (APP_DIR / "index.html").read_text(encoding="utf-8")
APP_JS = (APP_DIR / "app.js").read_text(encoding="utf-8")


def test_step4_v3_control_ids_present_in_html() -> None:
    for elem_id in (
        "btnRunShadowAudit",
        "btnVerifyAuditChain",
        "shadowAuditOut",
        "auditChainOut",
    ):
        assert f'id="{elem_id}"' in INDEX_HTML, f"Missing id={elem_id} in index.html"


def test_step4_v3_button_labels_present_in_html() -> None:
    assert "Run Customer Shadow Audit" in INDEX_HTML
    assert "Verify SHA-256 Audit Chain" in INDEX_HTML


def test_step4_v3_fetch_calls_wired_in_app_js() -> None:
    assert "fetch('/api/shadow-audit'" in APP_JS
    assert "fetch('/api/audit-verify'" in APP_JS
    assert "btnRunShadowAudit" in APP_JS
    assert "btnVerifyAuditChain" in APP_JS
    assert "shadowAuditOut" in APP_JS
    assert "auditChainOut" in APP_JS
    assert "loi_verdict" in APP_JS
    assert "VALID" in APP_JS and "INVALID" in APP_JS
