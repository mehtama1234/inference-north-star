"""Automated tests for the Agent-Ready Repo Organization Pack and Architecture Deep Dive."""

from __future__ import annotations

import re
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import NorthStarHandler

ROOT = Path(__file__).resolve().parent.parent
AGENTS_MD = ROOT / "AGENTS.md"
LLMS_TXT = ROOT / "llms.txt"
REPO_MAP_MD = ROOT / "docs" / "REPO-MAP.md"
ARCH_MD = ROOT / "docs" / "ARCHITECTURE-AND-DESIGN-PATTERNS.md"
ARCH_DECK_HTML = ROOT / "course" / "System-Architecture-and-Design-Deck.html"

BANNED_TERMS_RE = re.compile(
    r"\b("
    r"warehouse|highway|factory|kitchen|library|brain|shelf|shelves|road|traffic|pipe|river|desk|chef|scratchpad|"
    r"breakthroughs?|paradigm|inflection|game-changer|unlocks?|drastically|massive|seamless|next-gen|"
    r"supercharge|revolutionary|ecosystem|moat|fabric"
    r")\b",
    re.IGNORECASE,
)

GREEN_HEX_RE = re.compile(
    r"#00ff00|#0f0\b|#10b981|#22c55e|#16a34a|#2e7d32|#4caf50",
    re.IGNORECASE,
)


def _extract_css(html_text: str) -> str:
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", html_text, flags=re.DOTALL | re.IGNORECASE)
    joined = "\n".join(blocks)
    return re.sub(r"/\*.*?\*/", "", joined, flags=re.DOTALL)


def test_agents_md_covers_subsystems_commands_and_laws() -> None:
    assert AGENTS_MD.is_file(), "AGENTS.md must exist at repo root"
    text = AGENTS_MD.read_text(encoding="utf-8")

    for section in (
        "Gateway & Routing",
        "Chip Physics & Safety Gates",
        "Enterprise Scale & Security",
        "Evidence & Deck Generators",
        "Front-End & Course",
        "Deploy & IaC",
    ):
        assert section in text, f"AGENTS.md missing subsystem section: {section}"

    for cmd in (
        "pytest -q",
        "python server.py",
        "uvicorn asgi_app:app --workers 4",
        "python north_star_cli.py verify-all",
        "python quickstart.py --dry-run",
    ):
        assert cmd in text, f"AGENTS.md missing exact command: {cmd}"

    for law_token in (
        "measured_on_silicon: false",
        "federation_contract.py",
        "test_openapi_sync.py",
        "ZERO green",
    ):
        assert law_token.lower() in text.lower(), f"AGENTS.md missing repo law token: {law_token}"


def test_llms_txt_links_docs_apis_mcp_decks_and_pdfs() -> None:
    assert LLMS_TXT.is_file(), "llms.txt must exist at repo root"
    text = LLMS_TXT.read_text(encoding="utf-8")
    for ref in (
        "README.md",
        "AGENTS.md",
        "docs/REPO-MAP.md",
        "docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md",
        "/openapi.json",
        "/v1/chat/completions",
        "/mcp",
        "course/course.html",
        "course/First-Principles-AI-Inference-Whitepaper.html",
        "course/Conference-Keynote-Slide-Deck.html",
        "course/System-Architecture-and-Design-Deck.html",
        "evidence/pdfs/",
    ):
        assert ref in text, f"llms.txt missing required link/reference: {ref}"


def test_repo_map_covers_folders_and_core_modules() -> None:
    assert REPO_MAP_MD.is_file(), "docs/REPO-MAP.md must exist"
    text = REPO_MAP_MD.read_text(encoding="utf-8")
    for token in (
        "course/",
        "deploy/",
        "docs/",
        "evidence/",
        "sdk/",
        "tests/",
        "server.py",
        "asgi_app.py",
        "gateway_proxy.py",
        "enterprise_store.py",
        "upstream_connector.py",
        "canary_engine.py",
        "silicon_bringup_gate.py",
        "federation_contract.py",
    ):
        assert token in text, f"docs/REPO-MAP.md missing entry: {token}"


def test_architecture_and_design_patterns_doc_structure() -> None:
    assert ARCH_MD.is_file(), "docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md must exist"
    text = ARCH_MD.read_text(encoding="utf-8")
    for required in (
        "End-to-End Request Lifecycle",
        "Ports-and-Adapters",
        "Circuit Breaker",
        "Fail-Closed Privacy Lock",
        "5% -> 25% -> 100%",
        "Tamper-Evident Hash Chain",
        "Multi-Arm",
        "Epistemic Truth Gate",
        "Trade-Offs",
        "Failure Modes",
        "measured_on_silicon: false",
    ):
        assert required in text, f"docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md missing: {required}"


def test_zero_banned_analogies_and_cliches_in_agent_ready_docs() -> None:
    for path in (AGENTS_MD, LLMS_TXT, REPO_MAP_MD, ARCH_MD):
        text = path.read_text(encoding="utf-8")
        match = BANNED_TERMS_RE.search(text)
        assert match is None, f"Found banned term '{match.group(0)}' in {path.name}"


def test_architecture_deck_wired_in_ui_and_readme() -> None:
    deck_rel = "course/System-Architecture-and-Design-Deck.html"
    assert f"/{deck_rel}" in (ROOT / "index.html").read_text(encoding="utf-8")
    assert f"/{deck_rel}" in (ROOT / "app.js").read_text(encoding="utf-8")
    assert deck_rel in (ROOT / "README.md").read_text(encoding="utf-8")


def test_architecture_deck_has_12_slides_svgs_zero_green_and_zero_banned_terms() -> None:
    assert ARCH_DECK_HTML.is_file(), "course/System-Architecture-and-Design-Deck.html must exist"
    html_text = ARCH_DECK_HTML.read_text(encoding="utf-8")

    for i in range(1, 13):
        assert f'data-slide="{i}"' in html_text, f'Missing data-slide="{i}" in architecture deck'

    assert html_text.count("<svg") >= 8, "Architecture deck must include at least 8 custom <svg> diagrams"

    css = _extract_css(html_text)
    assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None, "Architecture deck CSS must contain zero 'green'"
    assert GREEN_HEX_RE.search(css) is None, "Architecture deck CSS must contain zero green hex colors"
    assert ("#f3ede2" in css or "#f4ede1" in css) and "#9a4a22" in css, (
        "Architecture deck must use Sense-to-Silicon palette tokens"
    )

    # Strip <style> and <script> before checking prose for banned analogies/cliches
    visible_text = re.sub(r"<(style|script)[^>]*>.*?</\1>", " ", html_text, flags=re.DOTALL | re.IGNORECASE)
    visible_text = re.sub(r"<[^>]+>", " ", visible_text)
    match = BANNED_TERMS_RE.search(visible_text)
    assert match is None, f"Found banned analogy/cliche '{match.group(0)}' in {ARCH_DECK_HTML.name}"


def test_live_server_serves_architecture_deck_http_200() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(
            f"http://127.0.0.1:{port}/course/System-Architecture-and-Design-Deck.html",
            timeout=5,
        ) as resp:
            assert resp.status == 200
            body = resp.read().decode("utf-8")
            assert 'data-slide="12"' in body
            assert "<svg" in body
    finally:
        httpd.shutdown()
        httpd.server_close()


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def test_shortcut_redirects_and_updated_pdfs_exist() -> None:
    expected_shortcuts = {
        "/tech-deck": "/course/System-Architecture-and-Design-Deck.html",
        "/architecture": "/course/System-Architecture-and-Design-Deck.html",
        "/keynote": "/course/Conference-Keynote-Slide-Deck.html",
        "/whitepaper": "/course/First-Principles-AI-Inference-Whitepaper.html",
        "/course": "/course/course.html",
        "/pitch": "/evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html",
        "/favicon.ico": "/assets/favicon.svg",
    }

    keynote_pdf = ROOT / "evidence" / "pdfs" / "18-Slide-Conference-Keynote.pdf"
    arch_pdf = ROOT / "evidence" / "pdfs" / "System-Architecture-and-Design-Deck.pdf"
    assert keynote_pdf.is_file(), "evidence/pdfs/18-Slide-Conference-Keynote.pdf must exist"
    assert arch_pdf.is_file(), "evidence/pdfs/System-Architecture-and-Design-Deck.pdf must exist"

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    no_redirect_opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}),
        _NoRedirectHandler(),
    )
    follow_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for shortcut, expected_target in expected_shortcuts.items():
            url = f"http://127.0.0.1:{port}{shortcut}"
            try:
                no_redirect_opener.open(url, timeout=5)
                raise AssertionError(f"Expected HTTP 302 for {shortcut}, got 200 without redirect")
            except urllib.error.HTTPError as exc:
                assert exc.code == 302, f"Expected 302 for {shortcut}, got {exc.code}"
                assert exc.headers.get("Location") == expected_target, (
                    f"Expected Location {expected_target} for {shortcut}, got {exc.headers.get('Location')}"
                )
            with follow_opener.open(url, timeout=5) as resp:
                assert resp.status == 200, f"Following {shortcut} should return HTTP 200, got {resp.status}"
    finally:
        httpd.shutdown()
        httpd.server_close()
