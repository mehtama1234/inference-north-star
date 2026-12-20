"""Automated CI Guardrails enforcing premium-wow-design Laws 1-7 on the web UI."""

from __future__ import annotations

import re
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent.parent
INDEX_HTML = (APP_DIR / "index.html").read_text(encoding="utf-8")
STYLES_CSS = (APP_DIR / "styles.css").read_text(encoding="utf-8")
APP_JS = (APP_DIR / "app.js").read_text(encoding="utf-8")


def test_law_3_zero_green_in_stylesheet() -> None:
    # Strip CSS comments before checking rules for green color values
    rules_only = re.sub(r"/\*.*?\*/", "", STYLES_CSS, flags=re.DOTALL)
    assert re.search(r"\bgreen\b", rules_only, re.IGNORECASE) is None
    assert re.search(r"#00ff00|#0f0\b|#10b981|#22c55e|#16a34a", rules_only, re.IGNORECASE) is None


def test_law_3_slim_single_line_topbar_and_dark_mode() -> None:
    assert "height: 48px;" in STYLES_CSS
    assert "white-space: nowrap;" in STYLES_CSS
    assert '[data-theme="dark"]' in STYLES_CSS
    assert "@media print" in STYLES_CSS
    assert "@media (prefers-reduced-motion: reduce)" in STYLES_CSS


def test_law_1_and_2_plain_tech_toggle_and_honest_boundaries() -> None:
    assert 'id="langToggle"' in INDEX_HTML
    assert "Plain words" in INDEX_HTML
    assert "Technical codes" in INDEX_HTML
    assert "What this does not show:" in INDEX_HTML
    assert "Not yet stamped" in INDEX_HTML
    assert "0 OF 4 SPECIALISTS SIGNED" in INDEX_HTML


def test_law_5_and_6_four_human_steps_keyboard_nav_and_tap_targets() -> None:
    for step in (1, 2, 3, 4):
        assert f'id="step-{step}"' in INDEX_HTML
    assert "['1', '2', '3', '4']" in APP_JS
    assert "min-height: 44px;" in STYLES_CSS
    assert ".mobile-bar" in STYLES_CSS
