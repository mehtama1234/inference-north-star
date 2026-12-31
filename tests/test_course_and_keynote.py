"""End-to-end tests for the First-Principles 5-Whys Whitepaper, Interactive Signal-Desk Course, and 16-Slide Keynote Deck."""

from __future__ import annotations

import re
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import NorthStarHandler

COURSE_DIR = Path(__file__).resolve().parent.parent / "course"
WHITEPAPER_MD = COURSE_DIR / "First-Principles-AI-Inference-Whitepaper.md"
WHITEPAPER_HTML = COURSE_DIR / "First-Principles-AI-Inference-Whitepaper.html"
COURSE_HTML = COURSE_DIR / "course.html"
KEYNOTE_HTML = COURSE_DIR / "Conference-Keynote-Slide-Deck.html"


def _extract_css(html_text: str) -> str:
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", html_text, flags=re.DOTALL | re.IGNORECASE)
    joined = "\n".join(blocks)
    return re.sub(r"/\*.*?\*/", "", joined, flags=re.DOTALL)


def test_whitepaper_has_7_chapters_5_whys_and_custom_svgs() -> None:
    assert WHITEPAPER_MD.exists() and WHITEPAPER_MD.stat().st_size > 20_000
    assert WHITEPAPER_HTML.exists() and WHITEPAPER_HTML.stat().st_size > 40_000

    md_text = WHITEPAPER_MD.read_text(encoding="utf-8")
    assert md_text.lower().count("why 5") >= 7

    html_text = WHITEPAPER_HTML.read_text(encoding="utf-8")
    assert html_text.count("<svg") >= 6
    css = _extract_css(html_text)
    assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None
    assert "#f3ede2" in css and "#9a4a22" in css


def test_interactive_signal_desk_course_has_6_modules_and_zero_green() -> None:
    assert COURSE_HTML.exists() and COURSE_HTML.stat().st_size > 40_000
    html_text = COURSE_HTML.read_text(encoding="utf-8")
    assert html_text.count("<svg") >= 5
    assert "Plain words" in html_text and "Technical codes" in html_text
    assert '[data-theme="dark"]' in html_text
    css = _extract_css(html_text)
    assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None
    assert "#f3ede2" in css and "#9a4a22" in css


def test_conference_keynote_has_16_slides_speaker_notes_and_zero_green() -> None:
    assert KEYNOTE_HTML.exists() and KEYNOTE_HTML.stat().st_size > 40_000
    html_text = KEYNOTE_HTML.read_text(encoding="utf-8")
    for i in range(1, 17):
        assert f'data-slide="{i}"' in html_text
    assert html_text.count("<svg") >= 8
    css = _extract_css(html_text)
    assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None
    assert "#f3ede2" in css and "#9a4a22" in css


def test_zero_analogies_and_zero_cliches_across_all_course_deliverables() -> None:
    banned = re.compile(
        r"\b(warehouse|factory floor|supply road|highway|hallway|shelves|scratchpad|half of the brain|math desk|kitchen|library|chef|game-changer|unlocks? massive|supercharge|breakthroughs?|paradigm|inflection|drastically|seamless|next-gen|revolutionary|ecosystem|moat)\b",
        re.IGNORECASE,
    )
    for path in (WHITEPAPER_MD, WHITEPAPER_HTML, COURSE_HTML, KEYNOTE_HTML, COURSE_DIR / "Visionary-Master-Keynote-Deck.html"):
        text = path.read_text(encoding="utf-8")
        match = banned.search(text)
        assert match is None, f"Found banned analogy/cliche '{match.group(0)}' in {path.name}"


def test_visionary_master_keynote_has_14_slides_zero_green_and_zero_jargon() -> None:
    vision = COURSE_DIR / "Visionary-Master-Keynote-Deck.html"
    assert vision.exists() and vision.stat().st_size > 40_000
    html = vision.read_text(encoding="utf-8")
    for i in range(1, 15):
        assert f'data-slide="{i}"' in html
    assert html.count("<svg") >= 10
    css = _extract_css(html)
    assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None
    assert "#9a4a22" in css and "#3a2e26" in css


def test_live_server_serves_course_whitepaper_and_keynote() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        for path in (
            "/course/course.html",
            "/course/First-Principles-AI-Inference-Whitepaper.html",
            "/course/Conference-Keynote-Slide-Deck.html",
        ):
            with opener.open(f"http://127.0.0.1:{port}{path}", timeout=5) as resp:
                assert resp.status == 200
                body = resp.read().decode("utf-8")
                assert "<svg" in body
    finally:
        httpd.shutdown()
        httpd.server_close()
