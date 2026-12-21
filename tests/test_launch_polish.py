"""Launch polish tests: favicon, OG social tags, and Enterprise OIDC/HS256 SSO modal."""

from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import NorthStarHandler

APP_DIR = Path(__file__).resolve().parent.parent

BRANDED_HTML_FILES = (
    "index.html",
    "ops.html",
    "api-docs.html",
    "course/course.html",
    "course/First-Principles-AI-Inference-Whitepaper.html",
    "course/Conference-Keynote-Slide-Deck.html",
    "evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html",
)

GREEN_HEX_RE = re.compile(
    r"#00ff00|#0f0\b|#10b981|#22c55e|#16a34a|#2e7d32|#4caf50",
    re.IGNORECASE,
)


def _post_json(url: str, payload: dict) -> tuple[int, dict]:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode("utf-8"))


def test_favicon_svg_exists_and_has_zero_green() -> None:
    favicon_path = APP_DIR / "assets" / "favicon.svg"
    assert favicon_path.exists(), "assets/favicon.svg must exist"
    svg = favicon_path.read_text(encoding="utf-8")
    assert "<svg" in svg.lower()
    assert re.search(r"\bgreen\b", svg, re.IGNORECASE) is None
    assert GREEN_HEX_RE.search(svg) is None


def test_all_branded_html_pages_include_favicon_and_og_image() -> None:
    for rel_path in BRANDED_HTML_FILES:
        file_path = APP_DIR / rel_path
        assert file_path.exists(), f"Missing expected HTML page: {rel_path}"
        html = file_path.read_text(encoding="utf-8")
        assert "favicon.svg" in html, f"{rel_path} is missing favicon.svg link"
        assert "og:image" in html, f"{rel_path} is missing og:image meta tag"


def test_auth_session_endpoint_issues_verifies_and_rejects_tampered_jwt() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}/api/auth/session"
    try:
        # 1. Issue a real signed HS256 JWT for a demo enterprise tenant
        status, issued = _post_json(
            url,
            {"demo_tenant": "acme-health", "demo_role": "admin"},
        )
        assert status == 200
        assert issued["authenticated"] is True
        assert issued["tenant_id"] == "acme-health"
        assert issued["role"] == "admin"
        assert issued["subject"] == "admin@acme-health"
        assert issued["issuer"]
        assert issued["token_preview"]
        assert issued["mode"]
        token = issued.get("token", "")
        assert token.count(".") == 2, "Issued token must be a 3-segment HS256 JWT"

        # 2. Verify that exact signed HS256 JWT via oidc_auth.verify_hs256_jwt
        v_status, verified = _post_json(url, {"token": token})
        assert v_status == 200
        assert verified["authenticated"] is True
        assert verified["tenant_id"] == "acme-health"
        assert verified["role"] == "admin"
        assert verified["subject"] == "admin@acme-health"

        # 3. Tamper with the JWT signature and verify HTTP 401 rejection
        header_b64, payload_b64, sig_b64 = token.split(".")
        flipped = ("A" if sig_b64[0] != "A" else "B") + sig_b64[1:]
        tampered_token = f"{header_b64}.{payload_b64}.{flipped}"

        bad_status, bad_body = _post_json(url, {"token": tampered_token})
        assert bad_status == 401
        assert bad_body["authenticated"] is False
        assert bad_body["error"] == "INVALID_TOKEN"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_ops_html_includes_sso_modal_and_auth_session_endpoint() -> None:
    html = (APP_DIR / "ops.html").read_text(encoding="utf-8")
    assert 'id="btnEnterpriseSso"' in html
    assert 'id="ssoModal"' in html
    assert "/api/auth/session" in html
    for tenant in ("acme-health", "eu-bank-prod", "global-ai-studio"):
        assert tenant in html, f"ops.html SSO switcher missing tenant {tenant}"
