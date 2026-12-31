"""Automated quality, zero-green, zero-analogy, and structural tests for the 6-Volume SOTA Research Series."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERIES_DIR = ROOT / "research-series"

VOLUMES = [
    ("01-wire-physics-and-split-chips", "Trend-01-Keynote-Deck.html", 3),
    ("02-shrinking-and-storing-saved-chat-notes", "Trend-02-Keynote-Deck.html", 3),
    ("03-smaller-numbers-and-multi-word-guessing", "Trend-03-Keynote-Deck.html", 2),
    ("04-ai-written-chip-instructions-and-safety-gates", "Trend-04-Keynote-Deck.html", 2),
    ("05-chipmaker-buyouts-and-neutral-control-layer", "Trend-05-Keynote-Deck.html", 2),
    ("06-power-heat-chip-loans-and-2027-2031-horizon", "Trend-06-Keynote-Deck.html", 3),
]

BANNED = re.compile(
    r"\b(warehouse|factory floor|supply road|highway|hallway|shelves|scratchpad|half of the brain|math desk|kitchen|library|chef|game-changer|unlocks? massive|supercharge|breakthroughs?|paradigm|inflection|drastically|seamless|next-gen|revolutionary|ecosystem|moat)\b",
    re.IGNORECASE,
)


def _extract_css(html_text: str) -> str:
    blocks = re.findall(r"<style[^>]*>(.*?)</style>", html_text, flags=re.DOTALL | re.IGNORECASE)
    return re.sub(r"/\*.*?\*/", "", "\n".join(blocks), flags=re.DOTALL)


def test_research_series_master_readme_exists() -> None:
    readme = SERIES_DIR / "README.md"
    assert readme.exists()
    text = readme.read_text(encoding="utf-8")
    for i in range(1, 7):
        assert f"Trend-0{i}-Keynote-Deck.html" in text
    assert BANNED.search(text) is None


def test_all_15_sota_monographs_have_5_whys_and_zero_banned_words() -> None:
    total_md = 0
    for folder, _deck, expected_count in VOLUMES:
        vol_dir = SERIES_DIR / folder
        mds = sorted(vol_dir.glob("*.md"))
        assert len(mds) == expected_count, f"Expected {expected_count} monographs in {folder}, got {len(mds)}"
        for md in mds:
            text = md.read_text(encoding="utf-8")
            assert len(text) > 5_000, f"{md.name} is too short"
            assert "why 5" in text.lower(), f"{md.name} missing Why 5 depth"
            match = BANNED.search(text)
            assert match is None, f"Banned word '{match.group(0)}' in {md.name}"
            total_md += 1
    assert total_md == 15


def test_all_6_trend_keynote_decks_are_10_slides_zero_green_and_custom_svgs() -> None:
    for folder, deck_name, _count in VOLUMES:
        deck = SERIES_DIR / folder / deck_name
        assert deck.exists(), f"Missing {deck}"
        html = deck.read_text(encoding="utf-8")
        for s in range(1, 11):
            assert f'data-slide="{s}"' in html, f"{deck_name} missing data-slide={s}"
        assert html.count("<svg") >= 6, f"{deck_name} needs >= 6 custom SVGs"
        css = _extract_css(html)
        assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None, f"Green CSS found in {deck_name}"
        assert "#9a4a22" in css and "#3a2e26" in css
        match = BANNED.search(html)
        assert match is None, f"Banned word '{match.group(0)}' in {deck_name}"


def test_volume_7_startup_landscape_monograph_and_12_slide_deck() -> None:
    vol7 = SERIES_DIR / "07-full-startup-landscape-and-lean-canvas"
    md_7a = vol7 / "7A-50-Startup-Lean-Canvas-And-Collinear-Labs-Deep-Dive.md"
    md_7b = vol7 / "7B-Inference-North-Star-Deep-Dive-Lean-Canvas-Architecture-And-GTM.md"
    deck = vol7 / "Startup-Landscape-Lean-Canvas-Keynote-Deck.html"
    pdf = SERIES_DIR / "pdfs" / "Startup-Landscape-Lean-Canvas-Keynote.pdf"
    for md in (md_7a, md_7b):
        assert md.exists() and len(md.read_text(encoding="utf-8")) > 10_000
        assert BANNED.search(md.read_text(encoding="utf-8")) is None
    assert "Collinear AI" in md_7a.read_text(encoding="utf-8")
    assert "Why 5" in md_7b.read_text(encoding="utf-8")
    assert deck.exists() and pdf.exists() and pdf.stat().st_size > 200_000
    html = deck.read_text(encoding="utf-8")
    for s in range(1, 16):
        assert f'data-slide="{s}"' in html
    assert html.count("<svg") >= 15
    css = _extract_css(html)
    assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None
    assert BANNED.search(html) is None


def test_volumes_8_to_10_monographs_decks_and_pdfs() -> None:
    extra_volumes = [
        ("08-agent-practice-rooms-and-cheat-proof-verifiers", "Trend-08-Keynote-Deck.html", "Trend-08-Keynote.pdf", 3),
        ("09-runtime-ai-defense-firewalls-and-hallucination-catching", "Trend-09-Keynote-Deck.html", "Trend-09-Keynote.pdf", 3),
        ("10-smart-cost-routing-chat-note-fabrics-and-token-factories", "Trend-10-Keynote-Deck.html", "Trend-10-Keynote.pdf", 3),
    ]
    for folder, deck_name, pdf_name, expected_mds in extra_volumes:
        vol_dir = SERIES_DIR / folder
        mds = sorted(vol_dir.glob("*.md"))
        assert len(mds) == expected_mds, f"Expected {expected_mds} monographs in {folder}, got {len(mds)}"
        for md in mds:
            text = md.read_text(encoding="utf-8")
            assert len(text) > 5_000, f"{md.name} is too short"
            assert "why 5" in text.lower(), f"{md.name} missing Why 5 depth"
            assert BANNED.search(text) is None, f"Banned word in {md.name}"
        deck = vol_dir / deck_name
        pdf = SERIES_DIR / "pdfs" / pdf_name
        assert deck.exists() and pdf.exists() and pdf.stat().st_size > 200_000
        html = deck.read_text(encoding="utf-8")
        for s in range(1, 11):
            assert f'data-slide="{s}"' in html
        assert html.count("<svg") >= 8
        css = _extract_css(html)
        assert re.search(r"\bgreen\b", css, re.IGNORECASE) is None
        assert BANNED.search(html) is None
