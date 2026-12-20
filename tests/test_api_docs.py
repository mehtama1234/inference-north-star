"""Automated tests for the Interactive OpenAPI 3.1.0 API Playground (api-docs.html)."""

from __future__ import annotations

import json
import re
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import NorthStarHandler

APP_DIR = Path(__file__).resolve().parent.parent
API_DOCS_HTML_PATH = APP_DIR / "api-docs.html"

DEFAULT_POST_ENDPOINTS = (
    "/v1/chat/completions",
    "/api/compile",
    "/api/fleet-route",
    "/api/precision-plan",
    "/api/slo-heal",
    "/api/kv-tier",
)


def _extract_css_rules(html: str) -> str:
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", html, flags=re.DOTALL | re.IGNORECASE)
    combined = "\n".join(blocks)
    return re.sub(r"/\*.*?\*/", "", combined, flags=re.DOTALL)


def test_api_docs_served_http_200_by_north_star_handler() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/api-docs.html", timeout=5) as resp:
            assert resp.status == 200
            content_type = resp.headers.get("Content-Type", "")
            assert "text/html" in content_type.lower()
            body = resp.read().decode("utf-8")
            assert "OpenAPI 3.1.0" in body
            assert 'href="/"' in body
            assert "Main Explorer" in body
            assert 'href="/ops.html"' in body
            assert "Ops Cockpit" in body

        with opener.open(f"http://127.0.0.1:{port}/openapi.json", timeout=5) as spec_resp:
            assert spec_resp.status == 200
            spec = json.loads(spec_resp.read().decode("utf-8"))
            op_count = sum(
                len(methods)
                for methods in spec.get("paths", {}).values()
                if isinstance(methods, dict)
            )
            assert op_count >= 31
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_api_docs_zero_green_css_and_archival_palette() -> None:
    html = API_DOCS_HTML_PATH.read_text(encoding="utf-8")
    rules_only = _extract_css_rules(html)
    assert rules_only.strip(), "api-docs.html must contain embedded CSS rules"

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

    # Warm archival ink-and-paper palette + slim 48px single-line topbar
    for token in (
        "#f3ede2",
        "#fbf7f0",
        "#ece4d5",
        "#2b2622",
        "#9a4a22",
        "height: 48px;",
        "white-space: nowrap;",
    ):
        assert token in rules_only.lower()


def test_api_docs_fetches_openapi_and_has_try_it_now_runner() -> None:
    html = API_DOCS_HTML_PATH.read_text(encoding="utf-8")

    # Dynamically fetches /openapi.json
    assert 'fetch("/openapi.json"' in html

    # Interactive Try-It-Now runner elements
    assert 'id="endpointSearch"' in html
    assert 'id="endpointList"' in html
    assert 'id="tryItRunner"' in html
    assert "<textarea" in html
    assert 'id="requestBodyEditor"' in html
    assert "Send Live Request" in html
    assert 'id="statusReadout"' in html
    assert 'id="latencyReadout"' in html
    assert 'id="responseViewer"' in html

    # Sensible default payloads for core POST endpoints
    for endpoint in DEFAULT_POST_ENDPOINTS:
        assert endpoint in html, f"Missing default POST payload for {endpoint}"
