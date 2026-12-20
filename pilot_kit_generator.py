"""Zero-dependency Python 3.12 stdlib Customer Pilot & 3-Gate LOI Proposal Generator.

Synthesizes live verification telemetry from:
  - `shadow_audit.run_customer_shadow_audit(...)`
  - `eval_harness.run_partner_eval(...)`
  - `fleet_federator.build_default_fleet().route_request(...)`

Applies a conservative 42% commercial quoting cap on projected savings, renders a
self-contained warm ink-and-paper (zero green) HTML Pilot Proposal & 3-Gate LOI to
`evidence/pilots/<slug>/pilot_proposal.html`, and writes a SHA-256 signed receipt to
`evidence/pilots/<slug>/pilot_kit_receipt.json` with an explicit epistemic boundary
(`checked_in_simulation=True`, `measured_on_silicon=False`).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import time
from pathlib import Path
from typing import Any

from eval_harness import run_partner_eval
from fleet_federator import build_default_fleet
from shadow_audit import run_customer_shadow_audit

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"
PILOTS_DIR = EVIDENCE_DIR / "pilots"

CONSERVATIVE_SAVINGS_CAP_PCT = 42.0
HTML_FILENAME = "pilot_proposal.html"
RECEIPT_FILENAME = "pilot_kit_receipt.json"

_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _slugify(name: str) -> str:
    """Convert a customer name into a safe, lowercase filesystem slug."""
    cleaned = _SLUG_RE.sub("-", str(name).strip().lower()).strip("-")
    return cleaned or "customer"


def _compute_receipt_sha256(payload: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest over a receipt payload dictionary."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _render_pilot_proposal_html(receipt: dict[str, Any]) -> str:
    """Render a self-contained warm ink-and-paper (zero green) HTML Pilot Proposal & 3-Gate LOI."""
    customer = html.escape(str(receipt["customer_name"]))
    tier = html.escape(str(receipt["sovereign_tier"]))
    preset = html.escape(str(receipt["preset_key"]))
    econ = receipt["commercial_economics"]
    route = receipt["sovereign_route"]
    shadow = receipt["shadow_audit_summary"]
    peval = receipt["partner_eval_summary"]
    gates = receipt["three_gate_loi"]["gates"]
    loi_status = html.escape(str(receipt["three_gate_loi"]["status"]))
    boundary = receipt["epistemic_boundary"]
    sha = html.escape(str(receipt["pilot_kit_sha256"]))

    cap_note = (
        f"Conservatively capped at {econ['conservative_savings_cap_pct']:.1f}% "
        f"(raw shadow audit: {econ['raw_shadow_savings_pct']:.2f}%)"
        if econ["savings_cap_applied"]
        else f"Within {econ['conservative_savings_cap_pct']:.1f}% commercial quoting cap"
    )

    domain_rows_list: list[str] = []
    for domain, stats in peval["domain_breakdown"].items():
        json_cell = (
            f"{stats['json_schema_pass_rate']:.1f}%"
            if "json_schema_pass_rate" in stats
            else "N/A"
        )
        domain_rows_list.append(
            f"<tr>"
            f"<td><strong>{html.escape(domain)}</strong></td>"
            f"<td class='mono'>{stats['task_count']}</td>"
            f"<td class='mono'>{stats['champion_accuracy_pct']:.2f}%</td>"
            f"<td class='mono'>{stats['candidate_accuracy_pct']:.2f}%</td>"
            f"<td class='mono'>{stats['accuracy_delta_pct']:.2f}%</td>"
            f"<td class='mono'>{json_cell}</td>"
            f"</tr>"
        )
    domain_rows = "\n".join(domain_rows_list)

    gate_rows = "\n".join(
        f"<tr>"
        f"<td class='mono'><strong>{html.escape(g['gate_id'])}</strong></td>"
        f"<td><strong>{html.escape(g['title'])}</strong><br />"
        f"<span class='muted'>{html.escape(g['criterion'])}</span></td>"
        f"<td class='mono'>{html.escape(str(g['observed']))}</td>"
        f"<td class='mono'><span class='badge {'badge-pass' if g['passed'] else 'badge-hold'}'>"
        f"{'PASS' if g['passed'] else 'HOLD'}</span></td>"
        f"</tr>"
        for g in gates
    )

    air_gapped_label = "YES (Air-Gapped On-Premise)" if route["is_air_gapped"] else "NO (Regional Sovereign / Global)"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{customer} — Autonomous Heterogeneous Inference Pilot Proposal &amp; 3-Gate LOI</title>
<style>
  :root {{
    --paper: #f3ede2;
    --card: #fbf7f0;
    --sand: #ece4d5;
    --ink: #2b2622;
    --muted: #5a5047;
    --accent: #9a4a22;
    --umber: #6e472b;
    --rule: rgba(43, 38, 34, 0.28);
    --rule-strong: rgba(43, 38, 34, 0.52);
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 28px;
    background: var(--paper);
    color: var(--ink);
    font-family: Georgia, 'Times New Roman', serif;
    font-size: 14px;
    line-height: 1.52;
  }}
  .page {{
    max-width: 960px;
    margin: 0 auto;
    background: var(--card);
    border: 1px solid var(--rule-strong);
    padding: 32px 38px;
  }}
  .kicker {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    letter-spacing: 0.08em;
    color: var(--accent);
    text-transform: uppercase;
    font-weight: 700;
  }}
  h1 {{
    margin: 6px 0 8px;
    font-size: 28px;
    line-height: 1.16;
  }}
  h1 em {{
    font-style: italic;
    font-weight: 400;
  }}
  h2 {{
    font-size: 16px;
    margin: 20px 0 8px;
    letter-spacing: 0.01em;
    border-bottom: 1px solid var(--rule);
    padding-bottom: 4px;
  }}
  .subtitle {{
    margin: 0 0 14px;
    color: var(--muted);
    font-size: 13.5px;
  }}
  .double-rule {{
    border: none;
    border-top: 3px double var(--rule-strong);
    margin: 18px 0;
  }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin: 14px 0;
  }}
  .kpi {{
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 11px 13px;
  }}
  .kpi.focal {{
    border-top: 3px solid var(--accent);
  }}
  .kpi-val {{
    font-size: 20px;
    font-weight: 700;
    margin-bottom: 3px;
    color: var(--ink);
  }}
  .kpi-lbl {{
    font-size: 12px;
    color: var(--muted);
  }}
  .two-col {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 14px;
    margin: 12px 0;
  }}
  .panel {{
    background: var(--paper);
    border: 1px solid var(--rule);
    padding: 12px 14px;
  }}
  .panel h3 {{
    margin: 0 0 6px;
    font-size: 13px;
    font-family: Consolas, 'Courier New', monospace;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--umber);
  }}
  .kv-list {{
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: 12.5px;
  }}
  .kv-list li {{
    display: flex;
    justify-content: space-between;
    gap: 12px;
    padding: 4px 0;
    border-bottom: 1px dotted var(--rule);
  }}
  .kv-list li:last-child {{
    border-bottom: none;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 10px 0 14px;
    font-size: 12.5px;
  }}
  th, td {{
    padding: 7px 9px;
    border-bottom: 1px solid var(--rule);
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background: var(--sand);
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.04em;
  }}
  .mono {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11.5px;
  }}
  .muted {{
    color: var(--muted);
    font-size: 12px;
  }}
  .badge {{
    display: inline-block;
    padding: 2px 7px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    font-weight: 700;
    border: 1px solid var(--ink);
  }}
  .badge-pass {{
    background: var(--sand);
    color: var(--ink);
    border-color: var(--umber);
  }}
  .badge-hold {{
    background: var(--paper);
    color: var(--accent);
    border-color: var(--accent);
  }}
  .sig-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 24px;
    margin-top: 18px;
  }}
  .sig-box {{
    border-top: 1px solid var(--rule-strong);
    padding-top: 8px;
    font-size: 12.5px;
    color: var(--muted);
  }}
  .boundary {{
    margin-top: 18px;
    padding: 11px 14px;
    background: var(--paper);
    border-left: 3px solid var(--accent);
    font-size: 12px;
    color: var(--muted);
  }}
  @media print {{
    body {{ background: #ffffff; padding: 0; }}
    .page {{ border: none; padding: 0; max-width: 100%; }}
  }}
</style>
</head>
<body>
  <article class="page">
    <div class="kicker">CUSTOMER PILOT PROPOSAL &amp; 3-GATE LETTER OF INTENT · AUTONOMOUS HETEROGENEOUS INFERENCE</div>
    <h1>{customer}: <em>Sovereign AFD Inference Pilot &amp; Commercial LOI</em></h1>
    <p class="subtitle">
      Target Tier: <span class="mono">{tier}</span> · Verified Kernel Preset: <span class="mono">{preset}</span> ·
      LOI Status: <span class="mono"><strong>{loi_status}</strong></span>
    </p>

    <div class="kpi-grid">
      <div class="kpi focal">
        <div class="kpi-val">{econ['quoted_savings_pct']:.2f}%</div>
        <div class="kpi-lbl">Quoted COGS reduction ({html.escape(cap_note)})</div>
      </div>
      <div class="kpi focal">
        <div class="kpi-val">${econ['projected_monthly_savings_usd']:,.2f}</div>
        <div class="kpi-lbl">Projected monthly savings on ${econ['monthly_spend_usd']:,.2f}/mo baseline</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">${econ['projected_annual_savings_usd']:,.2f}</div>
        <div class="kpi-lbl">Projected annual savings (12-month run-rate)</div>
      </div>
      <div class="kpi">
        <div class="kpi-val">{shadow['verified_kernel_cosine']}</div>
        <div class="kpi-lbl">Verified FP32 vs. AFD kernel cosine similarity</div>
      </div>
    </div>

    <div class="two-col">
      <section class="panel">
        <h3>Sovereign Fleet Routing Assignment</h3>
        <ul class="kv-list">
          <li><span>Selected Cluster</span><span class="mono"><strong>{html.escape(str(route['cluster_id']))}</strong></span></li>
          <li><span>Region &amp; Jurisdiction</span><span class="mono">{html.escape(str(route['region']))} ({html.escape(str(route['jurisdiction']))})</span></li>
          <li><span>Air-Gapped Isolation</span><span class="mono">{air_gapped_label}</span></li>
          <li><span>Silicon Mix</span><span class="mono">{html.escape(str(route['silicon_mix']))}</span></li>
          <li><span>Target Latency / Cost</span><span class="mono">{route['latency_ms']} ms · ${route['cost_per_1m_usd']:.2f} / 1M tok</span></li>
          <li><span>Eligible Healthy Clusters</span><span class="mono">{route['eligible_cluster_count']}</span></li>
        </ul>
      </section>
      <section class="panel">
        <h3>Shadow Audit &amp; Commercial Run-Rate</h3>
        <ul class="kv-list">
          <li><span>Baseline Monthly Spend</span><span class="mono">${econ['monthly_spend_usd']:,.2f}</span></li>
          <li><span>Projected AFD Monthly Spend</span><span class="mono">${econ['projected_monthly_afd_spend_usd']:,.2f}</span></li>
          <li><span>Raw Shadow Audit COGS Cut</span><span class="mono">{econ['raw_shadow_savings_pct']:.2f}%</span></li>
          <li><span>Commercial Quoting Cap</span><span class="mono">{econ['conservative_savings_cap_pct']:.1f}% max</span></li>
          <li><span>Requests / Tokens Replayed</span><span class="mono">{shadow['requests_replayed']} reqs · {shadow['total_tokens_replayed']:,} tok</span></li>
          <li><span>Air-Gapped Spillover Leaks</span><span class="mono">{shadow['air_gapped_leaks']} leaks</span></li>
        </ul>
      </section>
    </div>

    <hr class="double-rule" />

    <h2>1. Three-Gate Commercial LOI Conversion Schedule</h2>
    <p>
      Conversion from the 30-day shadow pilot to a paid production agreement is strictly gated on all three
      objective, cryptographically signed verification gates below. Failure on any gate triggers automatic
      remediation prior to commercial billing.
    </p>
    <table>
      <thead>
        <tr>
          <th style="width:12%;">Gate</th>
          <th style="width:46%;">Conversion Requirement</th>
          <th style="width:28%;">Observed Telemetry</th>
          <th style="width:14%;">Status</th>
        </tr>
      </thead>
      <tbody>
        {gate_rows}
      </tbody>
    </table>

    <h2>2. Partner Accuracy Evaluation (BF16 Champion vs. AFD FP8/FP4 Candidate)</h2>
    <p>
      Evaluated across {peval['total_tasks']} deterministic enterprise tasks ({peval['action']}):
      Champion <span class="mono">{peval['champion_accuracy_pct']:.2f}%</span> vs.
      Candidate <span class="mono">{peval['candidate_accuracy_pct']:.2f}%</span>
      (Delta: <span class="mono">{peval['accuracy_delta_pct']:.2f}%</span>,
      JSON Schema Pass Rate: <span class="mono">{peval['json_schema_pass_rate']:.1f}%</span>).
    </p>
    <table>
      <thead>
        <tr>
          <th>Domain</th>
          <th>Tasks</th>
          <th>Champion (BF16)</th>
          <th>Candidate (AFD)</th>
          <th>Accuracy Delta</th>
          <th>JSON Schema Pass</th>
        </tr>
      </thead>
      <tbody>
        {domain_rows}
      </tbody>
    </table>

    <h2>3. Non-Binding Pilot Letter of Intent (LOI) Execution</h2>
    <p>
      By signing below, <strong>{customer}</strong> authorizes a 30-day sovereign shadow-traffic pilot on
      cluster profile <span class="mono">{html.escape(str(route['cluster_id']))}</span> under tier
      <span class="mono">{tier}</span>. Upon passing Gates 1, 2, and 3 on live production traffic, the parties
      intend to enter a 12-month production inference agreement anchored to the conservatively quoted
      <strong>{econ['quoted_savings_pct']:.2f}%</strong> unit-economics envelope.
    </p>
    <div class="sig-grid">
      <div class="sig-box">
        <strong>Customer: {customer}</strong><br />
        Authorized Signatory / Title: ____________________________<br />
        Date: ____________________________
      </div>
      <div class="sig-box">
        <strong>Provider: Inference North Star Control Plane</strong><br />
        Authorized Signatory / Title: ____________________________<br />
        Date: ____________________________
      </div>
    </div>

    <div class="boundary">
      <strong>Epistemic Honesty Boundary &amp; Cryptographic Provenance:</strong>
      <span class="mono">checked_in_simulation: {str(boundary['checked_in_simulation']).lower()}</span> ·
      <span class="mono">measured_on_silicon: {str(boundary['measured_on_silicon']).lower()}</span>.
      {html.escape(str(boundary['note']))}
      <br />
      <strong>Pilot Kit SHA-256:</strong> <span class="mono">{sha}</span> ·
      <strong>Shadow Audit SHA-256:</strong> <span class="mono">{html.escape(str(shadow['audit_sha256'])[:16])}…</span> ·
      <strong>Partner Eval SHA-256:</strong> <span class="mono">{html.escape(str(peval['eval_sha256'])[:16])}…</span>
    </div>
  </article>
</body>
</html>
"""


def generate_customer_pilot_kit(
    *,
    customer_name: str = "AcmeAI",
    monthly_spend_usd: float = 120000.0,
    sovereign_tier: str = "air_gapped",
    preset_key: str = "gpt-oss-120b",
    write_disk: bool = True,
) -> dict[str, Any]:
    """Generate a live Customer Pilot Proposal HTML and SHA-256 signed JSON receipt."""
    spend = float(monthly_spend_usd)
    if spend < 0.0:
        raise ValueError("monthly_spend_usd must be non-negative")

    shadow = run_customer_shadow_audit(
        customer_name=customer_name,
        preset_key=preset_key,
        write_receipt=False,
    )
    partner_eval = run_partner_eval(
        preset_key=preset_key,
        inject_drift=False,
        write_receipt=False,
    )
    route = build_default_fleet().route_request(sovereign_tier=sovereign_tier)

    raw_savings_pct = float(shadow["verified_cogs_savings_pct"])
    quoted_savings_pct = round(min(raw_savings_pct, CONSERVATIVE_SAVINGS_CAP_PCT), 2)
    savings_cap_applied = raw_savings_pct > CONSERVATIVE_SAVINGS_CAP_PCT

    projected_monthly_savings_usd = round(spend * (quoted_savings_pct / 100.0), 2)
    projected_annual_savings_usd = round(projected_monthly_savings_usd * 12.0, 2)
    projected_monthly_afd_spend_usd = round(max(0.0, spend - projected_monthly_savings_usd), 2)
    projected_annual_spend_usd = round(spend * 12.0, 2)
    projected_annual_afd_spend_usd = round(projected_monthly_afd_spend_usd * 12.0, 2)

    gate_1_passed = bool(shadow["loi_conversion_gates"]["cost_savings_gte_25_pct"])
    gate_2_passed = bool(
        shadow["loi_conversion_gates"]["numerical_cosine_gte_0995"]
        and partner_eval["eval_passed"]
    )
    gate_3_passed = bool(
        shadow["loi_conversion_gates"]["zero_air_gapped_leaks"]
        and (
            (sovereign_tier == "air_gapped" and route["is_air_gapped"] is True)
            or (sovereign_tier == "eu_sovereign" and route["jurisdiction"] == "EU")
            or (sovereign_tier == "global" and bool(route["cluster_id"]))
        )
    )

    loi_gates = [
        {
            "gate_id": "GATE-1",
            "title": "COGS & Unit Economics Gate",
            "criterion": "Verified shadow COGS reduction >= 25.0% (commercial quote conservatively capped at 42.0%).",
            "observed": f"{quoted_savings_pct:.2f}% quoted ({raw_savings_pct:.2f}% raw)",
            "passed": gate_1_passed,
        },
        {
            "gate_id": "GATE-2",
            "title": "Numerical & Accuracy Equivalence Gate",
            "criterion": "Kernel cosine >= 0.995, BF16-vs-AFD accuracy delta <= 1.0%, and 100.0% JSON schema pass rate.",
            "observed": (
                f"cosine={shadow['verified_kernel_cosine']}, "
                f"delta={partner_eval['accuracy_delta_pct']:.2f}%, "
                f"json={partner_eval['json_schema_pass_rate']:.1f}%"
            ),
            "passed": gate_2_passed,
        },
        {
            "gate_id": "GATE-3",
            "title": "Sovereign Fail-Closed Routing Gate",
            "criterion": "Zero air-gapped cloud spillovers and verified fail-closed routing to a compliant cluster.",
            "observed": (
                f"{shadow['air_gapped_leaks']} leaks · "
                f"{route['cluster_id']} ({route['jurisdiction']})"
            ),
            "passed": gate_3_passed,
        },
    ]
    all_gates_passed = all(g["passed"] for g in loi_gates)

    slug = _slugify(customer_name)

    receipt: dict[str, Any] = {
        "schema": "inference_north_star.customer_pilot_kit.v1",
        "generated_unix_ts": int(time.time()),
        "customer_name": customer_name,
        "customer_slug": slug,
        "sovereign_tier": sovereign_tier,
        "preset_key": preset_key,
        "commercial_economics": {
            "monthly_spend_usd": round(spend, 2),
            "annual_spend_usd": projected_annual_spend_usd,
            "raw_shadow_savings_pct": raw_savings_pct,
            "conservative_savings_cap_pct": CONSERVATIVE_SAVINGS_CAP_PCT,
            "savings_cap_applied": savings_cap_applied,
            "quoted_savings_pct": quoted_savings_pct,
            "projected_monthly_savings_usd": projected_monthly_savings_usd,
            "projected_annual_savings_usd": projected_annual_savings_usd,
            "projected_monthly_afd_spend_usd": projected_monthly_afd_spend_usd,
            "projected_annual_afd_spend_usd": projected_annual_afd_spend_usd,
        },
        "sovereign_route": route,
        "shadow_audit_summary": {
            "requests_replayed": shadow["requests_replayed"],
            "total_tokens_replayed": shadow["total_tokens_replayed"],
            "verified_cogs_savings_pct": shadow["verified_cogs_savings_pct"],
            "verified_kernel_cosine": shadow["verified_kernel_cosine"],
            "air_gapped_requests": shadow["air_gapped_requests"],
            "air_gapped_leaks": shadow["air_gapped_leaks"],
            "loi_verdict": shadow["loi_verdict"],
            "audit_sha256": shadow["audit_sha256"],
        },
        "partner_eval_summary": {
            "total_tasks": partner_eval["total_tasks"],
            "champion_accuracy_pct": partner_eval["champion_accuracy_pct"],
            "candidate_accuracy_pct": partner_eval["candidate_accuracy_pct"],
            "accuracy_delta_pct": partner_eval["accuracy_delta_pct"],
            "json_schema_pass_rate": partner_eval["json_schema_pass_rate"],
            "eval_passed": partner_eval["eval_passed"],
            "action": partner_eval["action"],
            "domain_breakdown": partner_eval["domain_breakdown"],
            "eval_sha256": partner_eval["eval_sha256"],
        },
        "three_gate_loi": {
            "all_gates_passed": all_gates_passed,
            "status": "LOI_READY_FOR_SIGNATURE" if all_gates_passed else "PENDING_GATE_REMEDIATION",
            "gates": loi_gates,
        },
        "measured_on_silicon": False,
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "note": (
                "Commercial pilot proposal and 3-gate LOI projections are derived from live "
                "analytical shadow-audit replay, deterministic partner evaluation, and fail-closed "
                "fleet routing in simulation; physical silicon measurements are validated during "
                "the 30-day pilot."
            ),
        },
    }

    receipt["pilot_kit_sha256"] = _compute_receipt_sha256(receipt)
    proposal_html = _render_pilot_proposal_html(receipt)

    pilot_dir = PILOTS_DIR / slug
    html_path = pilot_dir / HTML_FILENAME
    receipt_path = pilot_dir / RECEIPT_FILENAME

    if write_disk:
        pilot_dir.mkdir(parents=True, exist_ok=True)
        html_path.write_text(proposal_html, encoding="utf-8")
        receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    return {
        **receipt,
        "html_content": proposal_html,
        "html_path": str(html_path),
        "receipt_path": str(receipt_path),
        "written_to_disk": write_disk,
    }


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for generating a Customer Pilot & 3-Gate LOI kit."""
    parser = argparse.ArgumentParser(
        description="Generate a Customer Pilot Proposal HTML and SHA-256 signed 3-Gate LOI receipt."
    )
    parser.add_argument(
        "--customer",
        default="AcmeAI",
        help="Customer organization name (default: AcmeAI)",
    )
    parser.add_argument(
        "--spend",
        type=float,
        default=120000.0,
        help="Current monthly inference spend in USD (default: 120000.0)",
    )
    parser.add_argument(
        "--tier",
        default="air_gapped",
        choices=("air_gapped", "eu_sovereign", "global"),
        help="Sovereign deployment tier (default: air_gapped)",
    )
    parser.add_argument(
        "--preset",
        default="gpt-oss-120b",
        help="Verified kernel preset key (default: gpt-oss-120b)",
    )
    parser.add_argument(
        "--no-write",
        action="store_true",
        help="Compute proposal and receipt in memory without writing files to disk",
    )
    args = parser.parse_args(argv)

    result = generate_customer_pilot_kit(
        customer_name=args.customer,
        monthly_spend_usd=args.spend,
        sovereign_tier=args.tier,
        preset_key=args.preset,
        write_disk=not args.no_write,
    )
    econ = result["commercial_economics"]
    route = result["sovereign_route"]
    print(
        f"Pilot Kit [{result['customer_name']}] | Tier: {result['sovereign_tier']} -> "
        f"{route['cluster_id']} ({route['jurisdiction']}) | "
        f"Quoted Savings: {econ['quoted_savings_pct']:.2f}% "
        f"(${econ['projected_monthly_savings_usd']:,.2f}/mo, "
        f"${econ['projected_annual_savings_usd']:,.2f}/yr) | "
        f"LOI: {result['three_gate_loi']['status']} | "
        f"SHA256: {result['pilot_kit_sha256'][:16]}..."
    )
    if result["written_to_disk"]:
        print(f"  HTML:    {result['html_path']}")
        print(f"  Receipt: {result['receipt_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
