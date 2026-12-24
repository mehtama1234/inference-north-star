# House style for the three web screens

This folder records how the three web screens (`/`, `/ops.html`, `/api-docs.html`) moved to the house style.
It holds the design choices, the evidence labels, how to redraw the figures, and before and after screenshots.

## What changed

- **One shared layer**, `assets/house/house.css`, loads last on each screen. It sets the house colours, the house fonts (self-hosted, no outside font requests) and the drawing styles.
- **Light opening band.** Each screen opens on light paper with a 4px ink top edge, in place of the dark espresso band.
- **One rust mark per screen.** The page colour name `--accent` now means ink. Rust (`--rust`) appears only on the focus part of each screen's drawing.
- **One isometric drawing per screen**, drawn from words the screen already uses. No new numbers.
- **Floors:** text is 14px or larger, tap targets are 44px or larger, one `<h1>` per screen, no sideways scroll at 390px.
- **Dark mode** follows the reader's system setting on all three screens. The explorer's own switch still works.

## Three directions per screen, and the pick

**Explorer (`/`)**
1. Light opening band, headline with an italic turn, and an isometric drawing of the control program and its two kinds of chip beside it. *Picked.*
2. Keep the dark espresso band and change only the type. Rejected: the house style has no dark fields.
3. A board layout with the four steps as a side panel of checks. Rejected: the screen is already a four-step tab set, and moving it would break the keyboard steps.

Why: the drawing names the one thing the screen is about, the control program. It also shows the lab test on real chips as a gap, which matches `measured_on_silicon: false`.

**Live Operations (`/ops.html`)**
1. Light opening band, then the four stations a request passes, drawn in isometric, then the live panels. *Picked.*
2. Panels only, no drawing. Rejected: every house screen carries one drawing.
3. One long single column. Rejected: operators compare panels side by side at 1440px.

Why: the private-data lock is the station operators watch most, so it carries the rust. The old flat diagram scaled its words down to 9px on a phone.

**API Playground (`/api-docs.html`)**
1. Light opening band, then a drawing of "change one web address", then the four steps as words, then the tester. *Picked.*
2. Keep the flat four-box diagram and restyle it. Rejected: its words shrink below 14px on a phone and it had no dark form.
3. Lead with the tester and drop the explainer. Rejected: first-time readers need to know what the screen is for.

Why: the one web address is the whole idea of the screen, so it is the focus part.

## Evidence labels

Each figure carries exactly one of these labels, with nothing added. The list lives in `tools/house_figures.py` (`LABELS`).

| Label | Meaning |
| :--- | :--- |
| Measured | Measured on real equipment or by the running server |
| Simulated | Produced by a simulation or a model run, not measured |
| Planning estimate | Worked out for planning from stated inputs |
| Assumed | A value taken as given, not checked here |
| Not known | No source yet; drawn as a gap |
| Illustrative | A drawing of how the parts fit; for drawings only, never for a number |

The three drawings carry **Illustrative**. Two of the explorer's hardware plates carry **Illustrative**.
The cabinet plate carries **Simulated**: its 16.72 kW figure comes from the rack power model (`rack_physics.py`), not from a measurement.
No label upgrades a claim: the plates' words are unchanged.

Older labels map onto this set as follows: an analytical model's output is Simulated; a number measured locally by the running server is Measured; a published result is Measured, with its source named in the caption.

## Redraw the figures

The drawings are made at build time by `tools/house_figures.py` with drawkit (`tools/drawkit`, MIT, copied from the house kit).
The script writes each figure between its markers, for example `<!-- house-figure:ops --> ... <!-- /house-figure:ops -->`.

```bash
python tools/house_figures.py          # redraw and write all three figures
python tools/house_figures.py --check  # exit 1 if a page holds an old figure
```

Change the drawing in the script, never the generated markup in the page.

## Course pages

`course/course.html` and `course/First-Principles-AI-Inference-Whitepaper.html` load `assets/house/house.css` and then `assets/house/course-pages.css`.
The second file points each page's own colour names (for example `--coffee`, `--rust-accent`) at the house tokens, so the words and diagrams are unchanged.

- Fonts come from the self-hosted house files; the Google Fonts links are gone.
- Text is 14px or larger. On the course page each diagram keeps at least its drawn width (`--svg-w`), so its 14-unit text renders at 14px or more; on phones the diagram scrolls sideways inside its frame. Links and sliders are at least 44px tall.
- Left-edge colour bars are removed. The page accent is ink, so these pages carry no rust.
- The course page keeps its light and dark switch, and now starts in the reader's system setting when nothing is saved.
- The whitepaper stays light, because its diagrams use fixed colours. Its cover is now a light band with a 4px ink top edge.

### Whitepaper figures

Each whitepaper diagram carries `--fig-w`: the width at which its smallest drawing text renders at 14px or more.
On wide screens the figure grows past the text column up to that width. On narrow screens the drawing scrolls sideways inside its own box; the page does not.

Each of the 11 figures has one evidence label, set by the source of its numbers, with a short basis line under the caption:

| Figure | Label | Basis |
|---|---|---|
| Plate I | Simulated | Calculated from NVIDIA's published H100 figures, the inputs `bridge_engine.py` uses |
| Plate II | Simulated | The configuration modelled in `bridge_engine.py` and `afd_compiler.py` |
| Plate III | Simulated | `rack_physics.py` |
| Figure 1.1 | Simulated | The same H100 calculation |
| Chart 1.2 | Simulated | The same calculation; the 97% point is a published result whose source is not named on the page |
| Figure 2.1 | Not known | The 2&times; speed and 42% lower cost could not be traced to a source or a model output |
| Figure 3.1 | Assumed | The per-gigabyte prices have no named source |
| Figure 4.1 | Not known | Group sizes are from the published NVFP4 and MXFP4 formats; the accuracy figure has no named source |
| Chart 5.1 | Not known | The 3.1&times;, 1.0&times; and 0.82&times; values could not be traced to a source or a model output |
| Figure 7.1 | Not known | The percentages in the layers have no named source on the page |
| Figure 8.1 | Planning estimate | A forecast with no named source |

## Screenshots

`screens/` holds the first screen of each page before and after, at 1440px and 390px, in light and dark.
The "before" dark shots of `/ops.html` and `/api-docs.html` look light because those screens had no dark mode.
The course page is shot in both themes; the whitepaper only in light, because it has no dark mode.

## Licences

- `assets/house/LICENSE-house-kit.txt`: MIT, for the drawing styles and `tools/drawkit`.
- `assets/house/fonts/OFL-*.txt`: SIL Open Font License, for Fraunces, Inter Tight and JetBrains Mono.
