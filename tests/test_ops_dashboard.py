"""Automated tests for the Live Operations & Multi-Region Fleet Glass Cockpit (ops.html)."""

from __future__ import annotations

import re
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import NorthStarHandler

APP_DIR = Path(__file__).resolve().parent.parent
OPS_HTML_PATH = APP_DIR / "ops.html"

REQUIRED_ENDPOINTS = (
    "/api/fleet-route",
    "/api/upstreams",
    "/api/telemetry",
    "/api/eval-harness",
    "/api/audit-verify",
    "/api/health",
)


def _extract_css_rules(html: str) -> str:
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.DOTALL | re.IGNORECASE)
    combined = "\n".join(blocks)
    return re.sub(r"/\*.*?\*/", "", combined, flags=re.DOTALL)


def test_ops_html_served_http_200_by_north_star_handler() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/ops.html", timeout=5) as resp:
            assert resp.status == 200
            content_type = resp.headers.get("Content-Type", "")
            assert "text/html" in content_type.lower()
            body = resp.read().decode("utf-8")
            assert "Live Operations" in body
            assert 'href="/"' in body
            assert "Main Explorer" in body
            assert "Refresh All Live Panels" in body
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_ops_html_zero_green_css_and_archival_palette() -> None:
    html = OPS_HTML_PATH.read_text(encoding="utf-8")
    rules_only = _extract_css_rules(html)
    assert rules_only.strip(), "ops.html must contain embedded CSS rules"

    # Strict zero-green guardrail (comments stripped)
    assert re.search(r"\bgreen\b", rules_only, re.IGNORECASE) is None
    assert (
        re.search(
            r"#00ff00|#0f0\b|#10b981|#22c55e|#16a34a|#2e7d32|#4caf50",
            rules_only,
            re.IGNORECASE,
        )
        is None
    )

    # Warm archival ink-and-paper palette + slim 48px topbar
    for token in ("#f3ede2", "#fbf7f0", "#ece4d5", "#2b2622", "#9a4a22", "height: 48px;"):
        assert token in rules_only.lower()


def test_ops_html_references_all_six_live_api_endpoints() -> None:
    html = OPS_HTML_PATH.read_text(encoding="utf-8")
    for endpoint in REQUIRED_ENDPOINTS:
        assert endpoint in html, f"Missing live API endpoint reference: {endpoint}"

    for tier in ("global", "eu_sovereign", "air_gapped"):
        assert tier in html, f"Missing fleet sovereign tier reference: {tier}"
