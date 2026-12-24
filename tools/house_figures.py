"""Draw the house-style figures for the three web screens and write them into the pages.

    python tools/house_figures.py            write each figure between its markers in the page
    python tools/house_figures.py --check    change nothing; exit 1 if a page holds a stale figure

Each page holds a pair of markers:

    <!-- house-figure:NAME -->  ...generated figure...  <!-- /house-figure:NAME -->

Every drawing is an isometric line drawing made with drawkit (tools/drawkit, MIT, copied from the house kit).
Each one draws what its page already says in words: no new numbers. Each carries exactly one evidence label.
Rust marks one part per drawing, the one thing the page is about. Needs only Python 3.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawkit.scene import Scene, defs  # noqa: E402

# The evidence labels a figure on these pages may carry, and what each means.
LABELS = {
    "Measured": "measured on real equipment or by the running server",
    "Simulated": "produced by a simulation or a model run, not measured",
    "Planning estimate": "worked out for planning from stated inputs",
    "Assumed": "a value taken as given, not checked here",
    "Not known": "no source yet; drawn as a gap",
    "Illustrative": "a drawing of how the parts fit; for drawings only, never for a number",
}


def explorer() -> Scene:
    """Step 1: one control program splits each request across two kinds of chip. The lab test on real chips is not run."""
    S = Scene(14, gp=False)
    S.slab(0, 0, 30, 19, .6, grid=2)
    z = .6
    # the control program: the one thing the page is about
    S.sub("control program")
    S.shadow(11, 1.5, 7, 4.5, 1, 1)
    S.box(11, 1.5, z, 7, 4.5, 3.2, cls="focus", key=20)
    S.halo((14.5, 3.75, z), 5.2, key=-50)
    # two big-memory chips, tall, on the left
    S.sub("big-memory chips")
    for i, px in enumerate((2.5, 6)):
        S.shadow(px, 10, 2.6, 3.4, .8, .8)
        S.box(px, 10, z, 2.6, 3.4, 4.6, key=10 + i)
        for k in range(3):
            S.line((px + 2.601, 10.6 + k, z + .8), (px + 2.601, 10.6 + k, z + 3.8), "ln-fill", key=10.5 + i)
    # the fast chips: one low block with a grid of chip outlines on top
    S.sub("fast chips")
    S.shadow(15, 10, 12, 6.4, 1, 1)
    S.box(15, 10, z, 12, 6.4, 1.4, key=30)
    for i in range(1, 6):
        S.line((15 + i * 2, 10, z + 1.401), (15 + i * 2, 16.4, z + 1.401), "ln-fill", key=31)
    for j in range(1, 4):
        S.line((15, 10 + j * 1.6, z + 1.401), (27, 10 + j * 1.6, z + 1.401), "ln-fill", key=31)
    # the work moves from the control program to each pool
    S.path([(12.5, 6, z + .2), (12.5, 8, z + .2), (6.6, 8, z + .2), (6.6, 10, z + .2)], "dash", key=5)
    S.path([(16.5, 6, z + .2), (16.5, 8, z + .2), (21, 8, z + .2), (21, 10, z + .2)], "dash", key=5)
    # the lab test on real chips: not run, so drawn as a gap
    S.ghost(23, 1.5, z, 4.5, 4.5, 2.6, key=4)
    S.callout((14.5, 3.75, z + 3.2), -40, -46, "1", "Control program", "splits each request", state="focus", side="above")
    S.callout((5.2, 10, z + 4.6), 10, -56, "2", "2 big-memory chips", "hold the conversation", side="right")
    S.callout((24, 16.4, z + .7), 30, 34, "3", "24 fast chips", "read the saved numbers", side="below")
    S.callout((27.5, 3.75, z + 1.3), 20, 46, "4", "Lab test on real chips", "Not run", state="notrun", side="below")
    return S


def ops() -> Scene:
    """Every live request passes four stations in order; the private-data lock is the one in focus."""
    S = Scene(13, gp=False)
    S.slab(0, 0, 36, 13, .6, grid=2)
    z = .6
    # the path a request takes, front to back
    S.path([(3.5, 9.5, z + .05), (33, 9.5, z + .05)], "dash", key=-60)
    # 1: entry
    S.sub("entry")
    S.shadow(2, 4, 3.5, 3.5, .8, .8)
    S.box(2, 4, z, 3.5, 3.5, 2.2, key=10)
    S.flat([(2.6, 7.501, z + .5), (4.9, 7.501, z + .5), (4.9, 7.501, z + 1.6), (2.6, 7.501, z + 1.6)], "fd", key=10.5)
    # 2: the private-data lock and spend cap (focus)
    S.sub("private-data lock")
    S.shadow(10, 3, 5, 5, 1, 1)
    S.box(10, 3, z, 5, 5, 3.6, cls="focus", key=20)
    S.halo((12.5, 5.5, z), 4.4, key=-50)
    # 3: the mixed-chip router, with two chip pools behind it
    S.sub("router")
    S.shadow(19.5, 4, 4, 4, .8, .8)
    S.box(19.5, 4, z, 4, 4, 2.6, key=30)
    S.box(19, .6, z, 2.2, 2.2, 1.6, key=25)
    S.box(22.4, .6, z, 2.2, 2.2, 1.0, key=26)
    S.path([(21.5, 4, z + 1.2), (20.1, 2.8, z + 1.2)], "lq", key=27)
    S.path([(21.5, 4, z + 1.2), (23.5, 2.8, z + 1.2)], "lq", key=27)
    # 4: the tamper-evident log, a stack of linked records
    S.sub("log")
    S.shadow(28.5, 4, 4, 4, .8, .8)
    for k in range(5):
        S.box(28.5, 4, z + k * .55, 4, 4, .35, key=40 + k)
    S.callout((3.75, 4, z + 2.2), -36, -40, "1", "Request arrives", "with a location rule", side="above")
    S.callout((12.5, 5.5, z + 3.6), 70, -90, "2", "Private-data lock", "air_gapped stays inside", state="focus", side="above")
    S.callout((21.5, 8, z + 1.3), -30, 64, "3", "Mixed-chip router", "picks a chip pool", side="below")
    S.callout((30.5, 4, z + 2.55), 10, -64, "4", "Tamper-evident log", "each record linked", side="above")
    return S


def apidocs() -> Scene:
    """An existing app changes one web address; the request then passes the checks and comes back with a receipt."""
    S = Scene(13, gp=False)
    S.slab(0, 0, 34, 14, .6, grid=2)
    z = .6
    S.path([(5.5, 7, z + .05), (29, 7, z + .05)], "dash", key=-60)
    # your app: a screen on a stand
    S.sub("your app")
    S.shadow(1.5, 4, 4, 5, .8, .8)
    S.box(1.5, 4, z, 4, 5, .5, key=10)
    S.box(3, 5.6, z + .5, .8, 1.8, 1.4, key=11)
    S.box(2.6, 4.4, z + 1.9, 1.6, 4.2, 2.8, key=12)
    # the one web address that changes: a thin sign on a post (focus)
    S.sub("web address")
    S.box(10.6, 6.6, z, .4, .4, 3.4, key=19)
    S.box(9, 6.2, z + 3.4, 3.6, 1.2, 1.4, cls="focus", key=20)
    S.halo((10.8, 6.8, z), 2.8, key=-50)
    # the gateway: checks privacy and spend, then picks chips
    S.sub("gateway")
    S.shadow(16, 3.5, 6, 6, 1, 1)
    S.box(16, 3.5, z, 6, 6, 3, key=30)
    S.box(17, 4.5, z + 3, 4, 4, .6, key=31)
    # the answer and its signed receipt: two sheets
    S.sub("receipt")
    S.shadow(26.5, 4.5, 4, 5, .6, .6)
    S.box(26.5, 4.5, z, 4, 5, .25, key=40)
    S.box(27, 5, z + .25, 4, 5, .25, key=41)
    for i in range(3):
        S.line((27.6, 5.8 + i * 1.2, z + .51), (30.4, 5.8 + i * 1.2, z + .51), "ln-fill", key=42)
    S.callout((3.4, 6.5, z + 4.7), -30, -40, "1", "Your app", "keeps its code", side="above")
    S.callout((10.8, 6.8, z + 4.8), 0, -50, "2", "One web address", "the only change", state="focus", side="above")
    S.callout((19, 9.5, z + 1.5), -40, 70, "3", "Gateway", "checks, then picks chips", side="below")
    S.callout((29, 7.5, z + .5), 30, 50, "4", "Answer and receipt", "signed record", side="below")
    return S


FIGURES = {
    "explorer": ("index.html", explorer, dict(
        title="Isometric drawing: one control program sends each request's two jobs to two kinds of chip; the lab test on real chips is not run",
        label="Illustrative", n=1,
        caption="One control program, two kinds of chip. The lab test on real chips has not run yet.")),
    "ops": ("ops.html", ops, dict(
        title="Isometric drawing: a live request passes four stations: entry, the private-data lock, the mixed-chip router and the tamper-evident log",
        label="Illustrative", n=1,
        caption="The four stations every live request passes, in order.")),
    "apidocs": ("api-docs.html", apidocs, dict(
        title="Isometric drawing: an existing app changes one web address; the gateway checks the request and returns an answer with a signed receipt",
        label="Illustrative", n=1,
        caption="Connect an existing app by changing one web address.")),
}


def render(name: str) -> str:
    _, make, kw = FIGURES[name]
    if kw["label"] not in LABELS:
        raise ValueError(f"{kw['label']!r} is not an agreed evidence label")
    fig = make().figure(kw["title"], kw["label"], n=kw["n"], caption=kw["caption"], loupe=False, first=False, labels_ok=list(LABELS))
    return f'<div class="hs-figure">{defs()}{fig}</div>'


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="change nothing; exit 1 if a page is stale")
    a = ap.parse_args(argv)
    stale = []
    for name, (page, _, _) in FIGURES.items():
        path = ROOT / page
        html = path.read_text(encoding="utf-8")
        pat = re.compile(rf"(<!-- house-figure:{name} -->)(.*?)(<!-- /house-figure:{name} -->)", re.S)
        if not pat.search(html):
            print(f"{page}: no house-figure:{name} markers")
            return 2
        new = pat.sub(lambda m: m.group(1) + render(name) + m.group(3), html, count=1)
        if new != html:
            stale.append(page)
            if not a.check:
                path.write_text(new, encoding="utf-8")
    if a.check:
        print("stale: " + ", ".join(stale) if stale else "all figures current")
        return 1 if stale else 0
    print("wrote: " + ", ".join(stale) if stale else "all figures current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
