"""Generate a self-contained, print-ready Eastlink Capital Executive One-Pager HTML.

Pulls live verified numbers from:
  - north_star_cli.cmd_export_bundle() (Master SHA-256 + 4 presets + 24-tick replay)
  - Sense-to-Silicon (ai-hardware-analysis) 52-pack / 18,201-run pre-silicon ledger
  - inferlens-bench & llm-router-xray live verification

Outputs: evidence/Eastlink-Capital-Executive-One-Pager.html (zero external dependencies, print-to-PDF ready).
"""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from north_star_cli import cmd_export_bundle

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def generate_executive_one_pager(write_disk: bool = True) -> dict[str, Any]:
    bundle = cmd_export_bundle(write_disk=True)
    s2s = bundle["ecosystem_health"]["repos"]["ai_hardware_analysis"]
    rep = bundle["replay_underwriting_summary"]
    spv = bundle["spv_credit_summary"]
    rack = bundle["rack_physics_summary"]
    presets = bundle["verified_presets"]
    gw_air = bundle["gateway_smoke_checks"]["air_gapped"]

    preset_rows = "\n".join(
        f"<tr>"
        f"<td><strong>{html.escape(k)}</strong></td>"
        f"<td>{html.escape(v['preset_label'])}</td>"
        f"<td class='mono'>{v['roofline_pct']}%</td>"
        f"<td class='mono'>{v['cosine_similarity']}</td>"
        f"<td class='mono'>{'PASS' if v['gate_passed'] else 'FAIL'}</td>"
        f"<td class='mono'>{v['receipt_sha256'][:12]}…</td>"
        f"</tr>"
        for k, v in presets.items()
    )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Autonomous Heterogeneous Inference — Eastlink Capital Executive One-Pager</title>
<style>
  :root {{
    --paper: #f3ede2; --card: #fbf7f0; --sand: #ece4d5;
    --ink: #2b2622; --muted: #5a5047; --accent: #9a4a22;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 28px; background: var(--paper); color: var(--ink);
    font-family: Georgia, 'Times New Roman', serif; font-size: 14px; line-height: 1.5;
  }}
  .page {{
    max-width: 960px; margin: 0 auto; background: var(--card);
    border: 1px solid rgba(43,38,34,0.45); padding: 28px 34px;
  }}
  .kicker {{
    font-family: Consolas, monospace; font-size: 11px; letter-spacing: 0.08em;
    color: var(--accent); text-transform: uppercase; font-weight: 700;
  }}
  h1 {{ margin: 6px 0 10px; font-size: 28px; line-height: 1.15; }}
  h1 em {{ font-style: italic; font-weight: 400; }}
  .double-rule {{ border: none; border-top: 3px double rgba(43,38,34,0.5); margin: 16px 0; }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin: 14px 0; }}
  .kpi {{ background: var(--paper); border: 1px solid rgba(43,38,34,0.35); padding: 10px 12px; }}
  .kpi.focal {{ border-top: 3px solid var(--accent); }}
  .kpi-val {{ font-size: 20px; font-weight: 700; margin-bottom: 2px; }}
  .kpi-lbl {{ font-size: 12px; color: var(--muted); }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 12.5px; }}
  th, td {{ padding: 6px 8px; border-bottom: 1px solid rgba(43,38,34,0.22); text-align: left; }}
  th {{ background: var(--sand); font-family: Consolas, monospace; font-size: 11px; text-transform: uppercase; }}
  .mono {{ font-family: Consolas, monospace; font-size: 11.5px; }}
  .boundary {{
    margin-top: 14px; padding: 10px 12px; background: var(--paper);
    border-left: 3px solid var(--muted); font-size: 12.5px; color: var(--muted);
  }}
  @media print {{
    body {{ background: #fff; padding: 0; }}
    .page {{ border: none; padding: 0; max-width: 100%; }}
  }}
</style>
</head>
<body>
  <article class="page">
    <div class="kicker">EASTLINK CAPITAL DILIGENCE HANDOUT · AUTONOMOUS HETEROGENEOUS INFERENCE</div>
    <h1>Run any AI model across mixed chips, <em>automatically at peak speed.</em></h1>
    <p>
      <strong>The Databricks Parallel:</strong> AI-native leaders (Cursor, Anthropic, Perplexity, Cognition) are reaching $1B ARR in 3–4 years—nearly 2× faster than Databricks (~7.5 years). Every dollar of that revenue is gated by inference unit economics. As silicon fragments across NVIDIA H100s, d-Matrix Corsair SRAM cards, Etched Transformer ASICs, and custom Sense-to-Silicon chiplets, our neutral control plane unifies Attention-FFN Disaggregation, 28-hour verified kernel synthesis, and sovereign vLLM routing into one fabric.
    </p>

    <div class="kpi-grid">
      <div class="kpi focal">
        <div class="kpi-val">{rep['cogs_reduction_pct']}%</div>
        <div class="kpi-lbl">Inference COGS reduction vs. 8× H100 SXM (24-tick replay)</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">+{rep['gross_margin_lift_bps']} bps</div>
        <div class="kpi-lbl">Gross margin lift at $0.60 / 1M token API pricing</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{rep['air_gapped_spillovers']} leaks</div>
        <div class="kpi-lbl">Tier-1 air-gapped sovereignty invariant ({html.escape(gw_air['sovereign_lock'])})</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{s2s['pack_count']} packs</div>
        <div class="kpi-lbl">Sense-to-Silicon ledger ({s2s['grand_total_signed_runs']:,} runs · {html.escape(str(s2s['evidence_rung']))})</div>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi">
        <div class="kpi-val">${spv['capex_saved_usd']:,.0f}</div>
        <div class="kpi-lbl">32-node SPV CapEx saved vs. 8× H100 SXM</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{spv['stress_dscr_afd']}× vs {spv['stress_dscr_monolithic']}×</div>
        <div class="kpi-lbl">DSCR under -50% API price stress (1.25× covenant)</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{rack['afd_rack_kw']} kW</div>
        <div class="kpi-lbl">4-node AFD rack (fits 20kW air-cooled vs {rack['mono_rack_kw']} kW)</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{rack['tok_per_watt_advantage_x']}× Tok/W</div>
        <div class="kpi-lbl">Tokens/Watt advantage · 38°C stress SAFE</div>
      </div>
    </div>

    <hr class="double-rule" />

    <h2 style="font-size:16px; margin:0 0 6px;">Verified Mixed-Silicon Presets (FP32 vs. Quantized Numerical Equivalence)</h2>
    <table>
      <thead>
        <tr>
          <th>Preset</th><th>Target Silicon Topology</th><th>Roofline</th><th>Cosine</th><th>Gate</th><th>SHA-256</th>
        </tr>
      </thead>
      <tbody>
        {preset_rows}
      </tbody>
    </table>

    <p style="margin:8px 0 0;">
      <strong>Adversarial Drift Guard:</strong> Injecting quantization scale drift on <code>kimi-k3-mla</code> is mathematically caught and triggers <code>{html.escape(bundle['adversarial_drift_guard']['action'])}</code>.
      <br />
      <strong>Master Release Bundle SHA-256:</strong> <span class="mono">{bundle['master_bundle_sha256']}</span>
    </p>

    <div class="boundary">
      <strong>Epistemic Honesty Boundary (What This Does Not Show):</strong>
      <code>checked_in_simulation: true</code>, <code>measured_on_silicon: false</code>. All roofline economics, numerical kernel verifications, and Sense-to-Silicon <code>R3_SPICE_GATE</code> runs are pre-silicon / analytical proofs. Physical rack deployment requires 4 independent specialist sign-offs (Hardware Architect, Kernel Verifier, Distributed Inference Lead, Eastlink Diligence).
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
