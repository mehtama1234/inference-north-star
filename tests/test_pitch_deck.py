"""End-to-end test for the 10-Slide Eastlink Capital Pitch Deck generator."""

from __future__ import annotations

from pathlib import Path

from export_pitch_deck import generate_pitch_deck


def test_generate_10_slide_eastlink_pitch_deck() -> None:
    res = generate_pitch_deck(write_disk=True)
    assert res["slide_count"] == 10
    p = Path(res["output_path"])
    assert p.exists()
    content = p.read_text(encoding="utf-8")
    assert content.count('<section class="slide') == 10
    assert "EASTLINK CAPITAL" in content
    assert "measured_on_silicon: false" in content
