"""Tests for Deliverable 4: Design-Partner Pilot Agreement, Partner Co-Sell Briefs & Public Launch Kit."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"

PILOT_DOC = DOCS_DIR / "30-DAY-SHADOW-MODE-PILOT-AGREEMENT.md"
PARTNER_DOC = DOCS_DIR / "PARTNER-COSELL-BRIEFS.md"
LAUNCH_DOC = DOCS_DIR / "PUBLIC-LAUNCH-KIT.md"

ALL_GTM_DOCS = [PILOT_DOC, PARTNER_DOC, LAUNCH_DOC]

BANNED_TERMS = [
    "warehouse",
    "factory floor",
    "supply road",
    "highway",
    "hallway",
    "shelves",
    "scratchpad",
    "kitchen",
    "library",
    "chef",
    "game-changer",
    "unlock massive",
    "supercharge",
    "breakthrough",
    "paradigm",
    "inflection",
    "drastically",
    "seamless",
    "next-gen",
    "revolutionary",
    "ecosystem",
    "moat",
]


@pytest.mark.parametrize("doc_path", ALL_GTM_DOCS, ids=lambda p: p.name)
def test_doc_exists_and_is_substantive(doc_path: Path) -> None:
    assert doc_path.exists(), f"Missing required document: {doc_path}"
    text = doc_path.read_text(encoding="utf-8")
    assert len(text) > 3000, f"{doc_path.name} is too short ({len(text)} chars; expected > 3000)"


@pytest.mark.parametrize("doc_path", ALL_GTM_DOCS, ids=lambda p: p.name)
def test_zero_banned_cliches_or_analogies(doc_path: Path) -> None:
    text = doc_path.read_text(encoding="utf-8")
    lower = text.lower()
    found = [
        term
        for term in BANNED_TERMS
        if re.search(rf"\b{re.escape(term)}\b", lower) is not None
    ]
    assert not found, f"{doc_path.name} contains banned terms: {found}"


@pytest.mark.parametrize("doc_path", ALL_GTM_DOCS, ids=lambda p: p.name)
def test_honest_live_vs_pre_hardware_boundaries(doc_path: Path) -> None:
    text = doc_path.read_text(encoding="utf-8")
    lower = text.lower()

    # Must explicitly separate Proven Live Today from Pre-Hardware Estimates
    assert "proven live today" in lower, f"{doc_path.name} missing 'Proven Live Today' separation"
    assert "pre-hardware estimate" in lower, f"{doc_path.name} missing 'Pre-Hardware Estimates' separation"
    assert "measured_on_silicon: false" in lower, f"{doc_path.name} missing measured_on_silicon: false flag"

    # Proven Live Today metrics
    assert "410/410" in text, f"{doc_path.name} missing 410/410 software checks"
    assert "12 ms" in text, f"{doc_path.name} missing 12 ms local privacy lock"
    assert "0.28 s" in text, f"{doc_path.name} missing 0.28 s backup switch"
    assert "0" in text and "leak" in lower, f"{doc_path.name} missing 0 leaks boundary"

    # Pre-Hardware Estimate metrics
    assert "41.8%" in text, f"{doc_path.name} missing -41.8% cost estimate"
    assert "16.72 kW" in text, f"{doc_path.name} missing 16.72 kW rack power estimate"
    assert "14 average U.S. homes" in text or "~14" in text, f"{doc_path.name} missing ~14 U.S. homes anchor"
    assert "$3.68M" in text, f"{doc_path.name} missing $3.68M savings estimate"
    assert "$3.92/$1" in text, f"{doc_path.name} missing $3.92/$1 loan cushion estimate"


@pytest.mark.parametrize("doc_path", ALL_GTM_DOCS, ids=lambda p: p.name)
def test_everyday_unit_anchors_present(doc_path: Path) -> None:
    text = doc_path.read_text(encoding="utf-8").lower()
    assert "300 ms" in text and "eye blink" in text, f"{doc_path.name} missing 300 ms eye blink anchor"
    assert "hd movies" in text, f"{doc_path.name} missing HD movies anchor"
    assert "300-page book" in text, f"{doc_path.name} missing 300-page book anchor"
    assert "u.s. homes" in text, f"{doc_path.name} missing U.S. homes anchor"
    assert "per $1 owed" in text, f"{doc_path.name} missing dollars earned per $1 owed anchor"
    assert "per $1 of sales" in text, f"{doc_path.name} missing cents kept per $1 of sales anchor"


def test_pilot_agreement_structure() -> None:
    text = PILOT_DOC.read_text(encoding="utf-8")
    lower = text.lower()
    for required in [
        "week 1",
        "week 2",
        "week 3",
        "week 4",
        "graduation criteria",
        "opt-out",
        "zero application rewrite",
        "zero private files leaving local walls",
        "air_gapped",
    ]:
        assert required in lower, f"Pilot agreement missing required section/term: {required}"


def test_partner_cosell_briefs_coverage() -> None:
    text = PARTNER_DOC.read_text(encoding="utf-8")
    for partner in [
        "d-Matrix",
        "Positron AI",
        "Etched",
        "Rebellions",
        "Collinear AI",
        "Collinear Labs",
        "Patronus AI",
        "Lakera",
    ]:
        assert partner in text, f"Partner Co-Sell Briefs missing partner: {partner}"

    lower = text.lower()
    assert "single-brand lock-in" in lower
    assert "6-month" in lower or "six-month" in lower
    assert "layer 6" in lower


def test_public_launch_kit_sections() -> None:
    text = LAUNCH_DOC.read_text(encoding="utf-8")
    for required in [
        "Show HN",
        "v32.0.0",
        "LinkedIn",
        "X (Twitter)",
        "First-30-Days Community Onboarding Checklist",
        "Collinear AI",
        "d-Matrix",
    ]:
        assert required in text, f"Public Launch Kit missing required section/term: {required}"
