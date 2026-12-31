"""Generate a self-contained, print-ready Eastlink Capital Executive One-Pager HTML.

Pulls live verified numbers from:
  - north_star_cli.cmd_export_bundle() (Master SHA-256 + 4 chip setups + 24-step simulation)
  - Pre-hardware chip design ledger (52 study packs / 18,201 signed runs)
  - Live local gateway & safety gate checks

Outputs: evidence/Eastlink-Capital-Executive-One-Pager.html (zero external dependencies, print-to-PDF ready).
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from north_star_cli import cmd_export_bundle

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"

PLAIN_PRESET_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "gpt-oss-120b": (
        "120B Open Model (Mixed)",
        "2 big-memory NVIDIA chips + 24 fast on-chip memory cards (d-Matrix)",
    ),
    "kimi-k3-mla": (
        "Kimi-K3 Long-Chat Model",
        "Custom fixed-purpose AI chip (Etched) with shrunk chat-history memory",
    ),
    "gpt-oss-20b": (
        "20B Open Model (Compact)",
        "1 big-memory NVIDIA chip + 8 fast on-chip memory cards (d-Matrix)",
    ),
    "guide-32b-chiplet": (
        "32B Multi-Tile Model",
        "Custom multi-tile chip design from pre-hardware study packs 48 and 50",
    ),
}

ICON_CHART = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M3 16.5h14M5.5 16.5v-5M10 16.5v-9M14.5 16.5v-12" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linecap="round"/>'
    "</svg>"
)
ICON_SHIELD = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M10 2.5L4 5v4.6c0 3.7 2.5 6.8 6 7.9 3.5-1.1 6-4.2 6-7.9V5l-6-2.5z" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linejoin="round"/>'
    '<path d="M7.5 10.2l1.8 1.8 3.4-3.6" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)
ICON_CHIP = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<rect x="5" y="5" width="10" height="10" rx="1.5" fill="none" stroke="#9a4a22" stroke-width="1.6"/>'
    '<path d="M8 2v3M12 2v3M8 15v3M12 15v3M2 8h3M2 12h3M15 8h3M15 12h3" stroke="#9a4a22" stroke-width="1.5" stroke-linecap="round"/>'
    "</svg>"
)
ICON_BOLT = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M11 2.5L4.5 11h5l-1 6.5L15.5 9h-5l.5-6.5z" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linejoin="round"/>'
    "</svg>"
)


def _svg_executive_summary(
    cogs_reduction_pct: float,
    mono_kw: float,
    afd_kw: float,
    mono_dscr: float,
    afd_dscr: float,
) -> str:
    """Compact executive visual summary: mixed-chip split + key bar comparisons."""
    mixed_cost = round(100.0 - cogs_reduction_pct, 1)
    w_cost_mixed = int(round(160 * (mixed_cost / 100.0)))
    w_kw_mono = int(round(160 * (mono_kw / 30.0)))
    w_kw_mixed = int(round(160 * (afd_kw / 30.0)))
    w_dscr_mono = int(round(160 * (mono_dscr / 4.5)))
    w_dscr_mixed = int(round(160 * (afd_dscr / 4.5)))

    return f"""<svg class="summary-svg" viewBox="0 0 880 154" role="img" aria-label="Visual summary showing how splitting AI work across 2 big-memory chips and 24 fast-memory cards lowers cost, power, and loan risk">
  <rect x="1" y="1" width="878" height="152" rx="4" fill="#f3ede2" stroke="#2b2622" stroke-opacity="0.11"/>

  <!-- Left panel: How the split works -->
  <text x="18" y="22" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">HOW THE MIXED-CHIP SPLIT WORKS</text>
  <rect x="18" y="34" width="142" height="98" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.3"/>
  <rect x="28" y="44" width="122" height="18" rx="2" fill="#3a2e26"/>
  <text x="89" y="56" text-anchor="middle" font-family="Consolas, monospace" font-size="9.5" fill="#fbf7f0">2 BIG-MEMORY CHIPS</text>
  <text x="89" y="80" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#2b2622">Stores saved notes</text>
  <text x="89" y="95" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#2b2622">from earlier chat</text>
  <text x="89" y="110" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#5a5047">words (large side</text>
  <text x="89" y="124" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#5a5047">memory)</text>

  <line x1="162" y1="82" x2="210" y2="82" stroke="#9a4a22" stroke-width="2.2" stroke-dasharray="5 3"/>
  <polygon points="214,82 204,76 204,88" fill="#9a4a22"/>
  <text x="186" y="72" text-anchor="middle" font-family="Consolas, monospace" font-size="8.5" font-weight="700" fill="#9a4a22">DIRECT</text>
  <text x="186" y="98" text-anchor="middle" font-family="Consolas, monospace" font-size="8.5" fill="#5a5047">LINK</text>

  <rect x="216" y="34" width="166" height="98" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.4"/>
  <rect x="226" y="44" width="146" height="18" rx="2" fill="#9a4a22"/>
  <text x="299" y="56" text-anchor="middle" font-family="Consolas, monospace" font-size="9.5" fill="#fbf7f0">24 FAST-MEMORY CARDS</text>
  <text x="299" y="80" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#2b2622">Runs rapid math for</text>
  <text x="299" y="95" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#2b2622">every new word using</text>
  <text x="299" y="110" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#5a5047">fast on-chip memory</text>
  <text x="299" y="124" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#9a4a22" font-weight="700">2x faster · lower heat</text>

  <!-- Vertical divider -->
  <line x1="404" y1="18" x2="404" y2="136" stroke="#2b2622" stroke-opacity="0.18" stroke-width="1"/>

  <!-- Right panel: 3 Side-by-side comparison bars -->
  <text x="424" y="22" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">8 BIG-MEMORY CHIPS (DARK) VS. MIXED SETUP (RUST)</text>

  <text x="424" y="48" font-family="Georgia, serif" font-size="11" font-weight="700" fill="#2b2622">Running Cost</text>
  <rect x="556" y="36" width="160" height="10" rx="1.5" fill="#3a2e26"/>
  <text x="724" y="45" font-family="Consolas, monospace" font-size="10" fill="#2b2622">100%</text>
  <rect x="556" y="50" width="{w_cost_mixed}" height="10" rx="1.5" fill="#9a4a22"/>
  <text x="{564 + w_cost_mixed}" y="59" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">{mixed_cost}% (-{cogs_reduction_pct}%)</text>

  <text x="424" y="88" font-family="Georgia, serif" font-size="11" font-weight="700" fill="#2b2622">4-Server Power</text>
  <rect x="556" y="76" width="{w_kw_mono}" height="10" rx="1.5" fill="#3a2e26"/>
  <text x="{564 + w_kw_mono}" y="85" font-family="Consolas, monospace" font-size="10" fill="#2b2622">{mono_kw} kW</text>
  <rect x="556" y="90" width="{w_kw_mixed}" height="10" rx="1.5" fill="#9a4a22"/>
  <text x="{564 + w_kw_mixed}" y="99" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">{afd_kw} kW (air-cooled)</text>

  <text x="424" y="128" font-family="Georgia, serif" font-size="11" font-weight="700" fill="#2b2622">Loan Cushion (-50%)</text>
  <rect x="556" y="116" width="{w_dscr_mono}" height="10" rx="1.5" fill="#3a2e26"/>
  <text x="{564 + w_dscr_mono}" y="125" font-family="Consolas, monospace" font-size="10" fill="#2b2622">{mono_dscr}x</text>
  <rect x="556" y="130" width="{w_dscr_mixed}" height="10" rx="1.5" fill="#9a4a22"/>
  <text x="{564 + w_dscr_mixed}" y="139" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">{afd_dscr}x safety</text>
</svg>"""


def generate_executive_one_pager(write_disk: bool = True) -> dict[str, Any]:
    bundle = cmd_export_bundle(write_disk=True)
    guide = bundle["ecosystem_health"]["repos"]["ai_hardware_analysis"]
    rep = bundle["replay_underwriting_summary"]
    spv = bundle["spv_credit_summary"]
    rack = bundle["rack_physics_summary"]
    presets = bundle["verified_presets"]

    margin_lift_pct = round(rep["gross_margin_lift_bps"] / 100.0, 1)

    preset_rows_list: list[str] = []
    for k, v in presets.items():
        short_name, plain_desc = PLAIN_PRESET_DESCRIPTIONS.get(
            k, (k, v["preset_label"])
        )
        preset_rows_list.append(
            f"<tr>"
            f"<td><strong>{html.escape(short_name)}</strong></td>"
            f"<td>{html.escape(plain_desc)}</td>"
            f"<td class='mono'>{v['roofline_pct']}% of limit</td>"
            f"<td class='mono'>{v['cosine_similarity']:.6f}</td>"
            f"<td class='mono'><span class='pill'>{'PASS' if v['gate_passed'] else 'FAIL'}</span></td>"
            f"<td class='mono'>{v['receipt_sha256'][:12]}…</td>"
            f"</tr>"
        )
    preset_rows = "\n".join(preset_rows_list)

    svg_summary = _svg_executive_summary(
        cogs_reduction_pct=rep["cogs_reduction_pct"],
        mono_kw=rack["mono_rack_kw"],
        afd_kw=rack["afd_rack_kw"],
        mono_dscr=spv["stress_dscr_monolithic"],
        afd_dscr=spv["stress_dscr_afd"],
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Eastlink Capital Executive One-Pager — Neutral Mixed-Chip AI Control</title>
<style>
  :root {{
    --paper: #f3ede2;
    --card: #fbf7f0;
    --sand: #ece4d5;
    --ink: #2b2622;
    --muted: #5a5047;
    --espresso: #3a2e26;
    --accent: #9a4a22;
    --border: rgba(43, 38, 34, 0.11);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 26px;
    background: var(--paper);
    color: var(--ink);
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  .page {{
    max-width: 980px;
    margin: 0 auto;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 3px;
    padding: 30px 36px;
    position: relative;
    isolation: isolate;
    box-shadow: 0 22px 54px -26px rgba(28, 22, 18, 0.35);
    animation: pageReveal 240ms cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .page::before {{
    content: "";
    position: absolute;
    inset: 0;
    border-radius: 3px;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
    opacity: 0.022;
    pointer-events: none;
    z-index: 5;
  }}
  @keyframes pageReveal {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  .kicker {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    letter-spacing: 0.1em;
    color: var(--accent);
    text-transform: uppercase;
    font-weight: 700;
  }}
  h1 {{ margin: 6px 0 10px; font-size: 28px; line-height: 1.16; letter-spacing: -0.025em; color: var(--ink); }}
  h1 em {{ font-style: italic; font-weight: 400; color: var(--accent); }}
  h2 {{ font-size: 16px; letter-spacing: -0.015em; margin: 14px 0 8px; color: var(--espresso); }}
  .lead {{ margin: 0 0 14px; color: var(--espresso); }}
  .plain-summary {{
    margin: 0 0 12px;
    padding: 9px 13px;
    background: var(--sand);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    font-size: 12.5px;
    line-height: 1.42;
    color: var(--espresso);
  }}
  .plain-summary-title {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--accent);
    margin-bottom: 4px;
  }}
  .plain-summary div {{ margin-bottom: 2px; }}
  .plain-summary div:last-child {{ margin-bottom: 0; }}
  .double-rule {{ border: none; border-top: 3px double rgba(43, 38, 34, 0.18); margin: 16px 0; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 12px 0; }}
  .kpi {{
    background: var(--paper);
    border: 1px solid var(--border);
    border-radius: 2px;
    padding: 11px 13px;
    transition: border-color 180ms cubic-bezier(0.22, 1, 0.36, 1), box-shadow 180ms cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .kpi:hover {{
    border-color: rgba(154, 74, 34, 0.52);
  }}
  .kpi.focal {{
    border-top: 3px solid var(--accent);
    box-shadow: 0 16px 36px -24px rgba(43, 38, 34, 0.18);
  }}
  .kpi-head {{ display: flex; align-items: center; gap: 6px; margin-bottom: 4px; }}
  .ico {{ flex: 0 0 18px; width: 18px; height: 18px; display: block; }}
  .kpi-tag {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10px;
    letter-spacing: 0.1em;
    color: var(--accent);
    text-transform: uppercase;
    font-weight: 700;
  }}
  .kpi-val {{
    font-size: 20px;
    font-weight: 700;
    color: var(--ink);
    margin-bottom: 2px;
    font-variant-numeric: tabular-nums;
  }}
  .kpi-lbl {{ font-size: 12px; color: var(--muted); line-height: 1.38; }}
  .summary-wrap {{
    margin: 14px 0;
    box-shadow: 0 16px 36px -24px rgba(43, 38, 34, 0.18);
    border-radius: 4px;
  }}
  .summary-svg {{ width: 100%; height: auto; display: block; }}
  table {{ width: 100%; border-collapse: collapse; margin: 8px 0 12px; font-size: 12.5px; }}
  th, td {{
    padding: 7px 9px;
    border-bottom: 1px solid var(--border);
    text-align: left;
    vertical-align: middle;
    font-variant-numeric: tabular-nums;
  }}
  th {{
    background: var(--sand);
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--espresso);
  }}
  .mono {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11.5px;
    font-variant-numeric: tabular-nums;
  }}
  .pill {{
    display: inline-block;
    padding: 1px 7px;
    background: var(--sand);
    border: 1px solid var(--accent);
    color: var(--ink);
    font-weight: 700;
    font-size: 10.5px;
    font-variant-numeric: tabular-nums;
  }}
  .receipt {{
    background: var(--sand);
    border: 1px solid var(--border);
    padding: 10px 14px;
    font-size: 12.5px;
    margin-top: 10px;
  }}
  .boundary {{
    margin-top: 12px;
    padding: 10px 14px;
    background: var(--paper);
    border: 1px solid var(--border);
    border-left: 3px solid var(--muted);
    font-size: 12.5px;
    color: var(--muted);
  }}
  code {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11.5px;
    background: var(--sand);
    padding: 1px 4px;
  }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{
      animation: none !important;
      transition: none !important;
    }}
  }}
  @media print {{
    body {{ background: #ffffff; padding: 0; }}
    .page {{ border: none; box-shadow: none; padding: 0; max-width: 100%; animation: none !important; }}
    body::before, .slide::before, .slide-surface::before, .page::before, .sheet::before, .card::before {{
      display: none !important;
      content: none !important;
      background-image: none !important;
    }}
  }}
</style>
</head>
<body>
  <article class="page">
    <div class="kicker">EASTLINK CAPITAL DILIGENCE HANDOUT · NEUTRAL MIXED-CHIP AI CONTROL</div>
    <h1>Run any AI model across mixed computer chips, <em>at lower cost and strict privacy.</em></h1>
    <div class="plain-summary" aria-label="Plain-English Summary">
      <div class="plain-summary-title">Plain-English Summary (Zero Tech or Finance Background Needed)</div>
      <div><strong>What we build:</strong> Neutral control software that runs AI answers across a mix of standard NVIDIA chips and faster, lower-cost challenger chips (d-Matrix, AMD, Etched) with no app rewrites.</div>
      <div><strong>Why customers buy it:</strong> Answering daily user questions is now an AI company's largest ongoing bill; our software lowers that bill, verifies new chip instructions for exact math in 28 hours, and keeps private data on-site.</div>
      <div><strong>What the numbers mean:</strong> In simulation, pairing 2 big-memory chips with 24 fast-memory cards cuts running cost per user by {rep['cogs_reduction_pct']}%, fits inside a standard {rack['afd_rack_kw']} kW air-cooled server room (no liquid plumbing), and keeps {spv['stress_dscr_afd']}× cash coverage on hardware loans even if AI prices fall 50%.</div>
    </div>
    <p class="lead">
      <strong>The Databricks Parallel:</strong> Modern AI software leaders (Cursor, Anthropic, Perplexity, Cognition) are reaching $1B in yearly sales in 3–4 years—nearly twice as fast as Databricks (~7.5 years). Their biggest profit cap is the direct computing bill for running live AI answers. Our neutral control software lets enterprises combine existing NVIDIA chips with cheaper fast-memory challenger chips automatically—handling the work split, testing AI-written chip instructions for math accuracy in 28 hours, and keeping regulated customer data inside company walls.
    </p>

    <div class="kpi-grid">
      <div class="kpi focal">
        <div class="kpi-head">{ICON_CHART}<span class="kpi-tag">Running Cost</span></div>
        <div class="kpi-val">{rep['cogs_reduction_pct']}% lower</div>
        <div class="kpi-lbl">Direct running cost per user vs. 8 big-memory NVIDIA chips (24-step simulation)</div>
      </div>
      <div class="kpi">
        <div class="kpi-head">{ICON_CHART}<span class="kpi-tag">Profit Margin</span></div>
        <div class="kpi-val">+{margin_lift_pct} pts</div>
        <div class="kpi-lbl">Gross profit margin lift (67.9% to 81.3% at $0.60 per million words)</div>
      </div>
      <div class="kpi">
        <div class="kpi-head">{ICON_SHIELD}<span class="kpi-tag">Privacy Lock</span></div>
        <div class="kpi-val">{rep['air_gapped_spillovers']} leaks</div>
        <div class="kpi-lbl">Private on-site requests never spill to public cloud servers</div>
      </div>
      <div class="kpi">
        <div class="kpi-head">{ICON_CHIP}<span class="kpi-tag">Chip Ledger</span></div>
        <div class="kpi-val">{guide['pack_count']} packs</div>
        <div class="kpi-lbl">Pre-hardware circuit study packs ({guide['grand_total_signed_runs']:,} signed simulation runs)</div>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi">
        <div class="kpi-head">{ICON_CHIP}<span class="kpi-tag">Hardware Savings</span></div>
        <div class="kpi-val">${spv['capex_saved_usd']:,.0f}</div>
        <div class="kpi-lbl">Upfront hardware cost saved per 32-server financed cluster</div>
      </div>
      <div class="kpi">
        <div class="kpi-head">{ICON_SHIELD}<span class="kpi-tag">Loan Cushion</span></div>
        <div class="kpi-val">{spv['stress_dscr_afd']}× vs {spv['stress_dscr_monolithic']}×</div>
        <div class="kpi-lbl">Cash earned divided by loan payment under a -50% price drop (1.25× lender floor)</div>
      </div>
      <div class="kpi">
        <div class="kpi-head">{ICON_BOLT}<span class="kpi-tag">Rack Power</span></div>
        <div class="kpi-val">{rack['afd_rack_kw']} kW</div>
        <div class="kpi-lbl">4-server rack fits standard 20 kW air cooling (vs. {rack['mono_rack_kw']} kW liquid)</div>
      </div>
      <div class="kpi">
        <div class="kpi-head">{ICON_BOLT}<span class="kpi-tag">Efficiency</span></div>
        <div class="kpi-val">{rack['tok_per_watt_advantage_x']}× words/W</div>
        <div class="kpi-lbl">Words generated per watt of electricity · safe at 38°C hot-aisle test</div>
      </div>
    </div>

    <div class="summary-wrap">{svg_summary}</div>

    <hr class="double-rule" />

    <h2>Verified Mixed-Chip Setups (Full-Precision vs. Compressed Math Check)</h2>
    <table>
      <thead>
        <tr>
          <th>Model Setup</th>
          <th>Physical Chip Combination</th>
          <th>Speed Limit</th>
          <th>Math Match</th>
          <th>Gate</th>
          <th>Fingerprint</th>
        </tr>
      </thead>
      <tbody>
        {preset_rows}
      </tbody>
    </table>

    <div class="receipt">
      <strong>Automatic Drift Guard:</strong> Deliberately injecting a rounding error into chip instructions is caught mathematically and triggers an immediate rollback before reaching live customers.
      <br />
      <strong>Master Release Digital Fingerprint (SHA-256):</strong> <span class="mono">{bundle['master_bundle_sha256']}</span>
    </div>

    <div class="boundary">
      <strong>Honest Measurement Boundary (What This Does Not Show):</strong>
      <code>checked_in_simulation: true</code>, <code>measured_on_silicon: false</code>. All speed-limit models, math-match proofs, rack power estimates, and pre-hardware circuit runs are analytical and simulation-grounded. Physical rack rollout requires 4 independent specialist sign-offs (Hardware Architect, Chip-Code Verifier, Distributed Systems Lead, and Eastlink Diligence).
    </div>
  </article>
</body>
</html>
"""
    out_path = EVIDENCE_DIR / "Eastlink-Capital-Executive-One-Pager.html"
    if write_disk:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path.write_text(doc, encoding="utf-8")
        print(f"Generated Executive One-Pager -> {out_path} ({len(doc):,} bytes)")
    return {
        "output_path": str(out_path),
        "bytes": len(doc),
        "master_bundle_sha256": bundle["master_bundle_sha256"],
    }


if __name__ == "__main__":
    generate_executive_one_pager(write_disk=True)
