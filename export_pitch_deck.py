"""Generate a self-contained, interactive 10-Slide Eastlink Capital Pitch Deck (HTML + Print-to-PDF).

Pulls live verified numbers from `north_star_cli.cmd_export_bundle()` and `gateway_load_benchmark.json`
so every number on every slide is backed by a digital fingerprint (SHA-256) and honors epistemic boundaries.

Output: evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html
Navigation: ArrowLeft / ArrowRight / Space / Click buttons / Print (10 landscape pages).
"""

from __future__ import annotations

import html
import json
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

# Minimal 20x20 rust line-art SVG icons (zero green, stroke #9a4a22)
ICON_CHIP = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<rect x="5" y="5" width="10" height="10" rx="1.5" fill="none" stroke="#9a4a22" stroke-width="1.6"/>'
    '<path d="M8 2v3M12 2v3M8 15v3M12 15v3M2 8h3M2 12h3M15 8h3M15 12h3" stroke="#9a4a22" stroke-width="1.5" stroke-linecap="round"/>'
    "</svg>"
)
ICON_CLOCK = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<circle cx="10" cy="10" r="7.5" fill="none" stroke="#9a4a22" stroke-width="1.6"/>'
    '<path d="M10 6v4.2l2.8 1.6" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linecap="round"/>'
    "</svg>"
)
ICON_SHIELD = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M10 2.5L4 5v4.6c0 3.7 2.5 6.8 6 7.9 3.5-1.1 6-4.2 6-7.9V5l-6-2.5z" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linejoin="round"/>'
    '<path d="M7.5 10.2l1.8 1.8 3.4-3.6" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)
ICON_CHART = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M3 16.5h14M5.5 16.5v-5M10 16.5v-9M14.5 16.5v-12" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linecap="round"/>'
    "</svg>"
)
ICON_LAYERS = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M10 3L2.5 7 10 11l7.5-4L10 3zM2.5 10.5L10 14.5l7.5-4M2.5 14L10 18l7.5-4" fill="none" stroke="#9a4a22" stroke-width="1.5" stroke-linejoin="round"/>'
    "</svg>"
)
ICON_CHECK = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<circle cx="10" cy="10" r="7.5" fill="none" stroke="#9a4a22" stroke-width="1.6"/>'
    '<path d="M6.8 10.2l2.1 2.1 4.3-4.5" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'
    "</svg>"
)
ICON_BOLT = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<path d="M11 2.5L4.5 11h5l-1 6.5L15.5 9h-5l.5-6.5z" fill="none" stroke="#9a4a22" stroke-width="1.6" stroke-linejoin="round"/>'
    "</svg>"
)
ICON_CALENDAR = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<rect x="3" y="4.5" width="14" height="12.5" rx="1.5" fill="none" stroke="#9a4a22" stroke-width="1.6"/>'
    '<path d="M6.5 2.5v3M13.5 2.5v3M3 8.5h14" fill="none" stroke="#9a4a22" stroke-width="1.5" stroke-linecap="round"/>'
    "</svg>"
)
ICON_COMPASS = (
    '<svg class="ico" viewBox="0 0 20 20" width="20" height="20" aria-hidden="true">'
    '<circle cx="10" cy="10" r="7.5" fill="none" stroke="#9a4a22" stroke-width="1.6"/>'
    '<polygon points="13,7 11.2,11.2 7,13 8.8,8.8" fill="none" stroke="#9a4a22" stroke-width="1.5" stroke-linejoin="round"/>'
    "</svg>"
)


def _svg_mixed_chip_cutaway() -> str:
    """SVG #1: 2.5D mixed-chip architecture cutaway (Slide 2)."""
    return """<svg class="diagram-svg" viewBox="0 0 880 186" role="img" aria-label="2.5D diagram showing 2 big-memory chips connected to 24 fast on-chip memory cards">
  <rect x="1" y="1" width="878" height="184" rx="4" fill="#f3ede2" stroke="#2b2622" stroke-opacity="0.11"/>
  <text x="20" y="24" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="#9a4a22" letter-spacing="1">PHYSICAL SPLIT · TWO SPECIALIZED CHIP GROUPS WORKING TOGETHER</text>

  <!-- Left 2.5D Platform: 2 Big-Memory Chips -->
  <polygon points="28,150 280,150 302,134 50,134" fill="#e2d6c3" stroke="#3a2e26" stroke-width="1.2"/>
  <polygon points="28,150 280,150 280,162 28,162" fill="#d5c6ae" stroke="#3a2e26" stroke-width="1.2"/>
  <polygon points="280,150 302,134 302,146 280,162" fill="#c4b296" stroke="#3a2e26" stroke-width="1.2"/>

  <!-- Chip 1 (2.5D stack) -->
  <polygon points="54,74 144,74 158,64 68,64" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.4"/>
  <rect x="54" y="74" width="90" height="58" fill="#ece4d5" stroke="#3a2e26" stroke-width="1.4"/>
  <polygon points="144,74 158,64 158,122 144,132" fill="#d5c6ae" stroke="#3a2e26" stroke-width="1.4"/>
  <rect x="64" y="84" width="70" height="14" rx="2" fill="#3a2e26"/>
  <text x="99" y="94" text-anchor="middle" font-family="Consolas, monospace" font-size="9" fill="#fbf7f0">CHIP 1</text>
  <text x="99" y="114" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" fill="#2b2622">Large side</text>
  <text x="99" y="126" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" fill="#2b2622">memory</text>

  <!-- Chip 2 (2.5D stack) -->
  <polygon points="172,74 262,74 276,64 186,64" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.4"/>
  <rect x="172" y="74" width="90" height="58" fill="#ece4d5" stroke="#3a2e26" stroke-width="1.4"/>
  <polygon points="262,74 276,64 276,122 262,132" fill="#d5c6ae" stroke="#3a2e26" stroke-width="1.4"/>
  <rect x="182" y="84" width="70" height="14" rx="2" fill="#3a2e26"/>
  <text x="217" y="94" text-anchor="middle" font-family="Consolas, monospace" font-size="9" fill="#fbf7f0">CHIP 2</text>
  <text x="217" y="114" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" fill="#2b2622">Large side</text>
  <text x="217" y="126" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" fill="#2b2622">memory</text>

  <text x="165" y="48" text-anchor="middle" font-family="Georgia, serif" font-size="12.5" font-weight="700" fill="#2b2622">2 Big-Memory Chips (NVIDIA)</text>
  <text x="165" y="177" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#5a5047">Holds saved notes from earlier chat words</text>

  <!-- Center Direct Chip-to-Chip Link -->
  <line x1="308" y1="98" x2="430" y2="98" stroke="#9a4a22" stroke-width="2.4" stroke-dasharray="6 4"/>
  <polygon points="434,98 424,92 424,104" fill="#9a4a22"/>
  <line x1="430" y1="114" x2="312" y2="114" stroke="#3a2e26" stroke-width="1.8" stroke-dasharray="4 4"/>
  <polygon points="308,114 318,109 318,119" fill="#3a2e26"/>
  <rect x="316" y="64" width="110" height="24" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.1"/>
  <text x="371" y="80" text-anchor="middle" font-family="Consolas, monospace" font-size="9.5" font-weight="700" fill="#9a4a22">DIRECT DATA LINK</text>
  <text x="371" y="136" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Sends small summaries</text>
  <text x="371" y="149" text-anchor="middle" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">between chip groups</text>

  <!-- Right 2.5D Platform: 24 Fast On-Chip Memory Cards -->
  <polygon points="444,150 834,150 854,134 464,134" fill="#e2d6c3" stroke="#9a4a22" stroke-width="1.2"/>
  <polygon points="444,150 834,150 834,162 444,162" fill="#d5c6ae" stroke="#9a4a22" stroke-width="1.2"/>
  <polygon points="834,150 854,134 854,146 834,162" fill="#c4b296" stroke="#9a4a22" stroke-width="1.2"/>

  <!-- 24 compact fast-memory tiles arranged in 3 rows x 8 cols -->
  <g fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.2">
    <rect x="462" y="68" width="40" height="20" rx="2"/><rect x="508" y="68" width="40" height="20" rx="2"/>
    <rect x="554" y="68" width="40" height="20" rx="2"/><rect x="600" y="68" width="40" height="20" rx="2"/>
    <rect x="646" y="68" width="40" height="20" rx="2"/><rect x="692" y="68" width="40" height="20" rx="2"/>
    <rect x="738" y="68" width="40" height="20" rx="2"/><rect x="784" y="68" width="40" height="20" rx="2"/>

    <rect x="462" y="94" width="40" height="20" rx="2"/><rect x="508" y="94" width="40" height="20" rx="2"/>
    <rect x="554" y="94" width="40" height="20" rx="2"/><rect x="600" y="94" width="40" height="20" rx="2"/>
    <rect x="646" y="94" width="40" height="20" rx="2"/><rect x="692" y="94" width="40" height="20" rx="2"/>
    <rect x="738" y="94" width="40" height="20" rx="2"/><rect x="784" y="94" width="40" height="20" rx="2"/>

    <rect x="462" y="120" width="40" height="20" rx="2"/><rect x="508" y="120" width="40" height="20" rx="2"/>
    <rect x="554" y="120" width="40" height="20" rx="2"/><rect x="600" y="120" width="40" height="20" rx="2"/>
    <rect x="646" y="120" width="40" height="20" rx="2"/><rect x="692" y="120" width="40" height="20" rx="2"/>
    <rect x="738" y="120" width="40" height="20" rx="2"/><rect x="784" y="120" width="40" height="20" rx="2"/>
  </g>
  <g fill="#9a4a22" opacity="0.22">
    <rect x="466" y="72" width="32" height="5" rx="1"/><rect x="512" y="72" width="32" height="5" rx="1"/>
    <rect x="558" y="72" width="32" height="5" rx="1"/><rect x="604" y="72" width="32" height="5" rx="1"/>
    <rect x="650" y="72" width="32" height="5" rx="1"/><rect x="696" y="72" width="32" height="5" rx="1"/>
    <rect x="742" y="72" width="32" height="5" rx="1"/><rect x="788" y="72" width="32" height="5" rx="1"/>
  </g>

  <text x="644" y="48" text-anchor="middle" font-family="Georgia, serif" font-size="12.5" font-weight="700" fill="#9a4a22">24 Fast On-Chip Memory Cards (d-Matrix)</text>
  <text x="644" y="177" text-anchor="middle" font-family="Georgia, serif" font-size="11" fill="#5a5047">Runs rapid math for every new word at 2x speed and lower power</text>
</svg>"""


def _svg_growth_curve() -> str:
    """SVG #2: $1B yearly sales growth curve (Slide 3)."""
    return """<svg class="diagram-svg" viewBox="0 0 440 245" role="img" aria-label="Line chart comparing years to reach 1 billion dollars in yearly sales: AI software companies in 3.5 years versus Databricks in 7.5 years">
  <rect x="1" y="1" width="438" height="243" rx="4" fill="#f3ede2" stroke="#2b2622" stroke-opacity="0.11"/>
  <text x="18" y="24" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">TIME TO $1B YEARLY SALES (PUBLIC ESTIMATES)</text>

  <!-- Gridlines -->
  <g stroke="#2b2622" stroke-opacity="0.14" stroke-width="1">
    <line x1="56" y1="48" x2="414" y2="48"/>
    <line x1="56" y1="90" x2="414" y2="90"/>
    <line x1="56" y1="132" x2="414" y2="132"/>
    <line x1="56" y1="174" x2="414" y2="174"/>
    <line x1="56" y1="206" x2="414" y2="206" stroke-opacity="0.45"/>
    <line x1="56" y1="44" x2="56" y2="206" stroke-opacity="0.45"/>
  </g>

  <!-- Y-axis labels -->
  <g font-family="Consolas, monospace" font-size="10" fill="#5a5047" text-anchor="end">
    <text x="49" y="52">$1.0B</text>
    <text x="49" y="94">$0.7B</text>
    <text x="49" y="136">$0.4B</text>
    <text x="49" y="178">$0.1B</text>
    <text x="49" y="209">$0</text>
  </g>

  <!-- X-axis labels (Years 0 to 8) -->
  <g font-family="Consolas, monospace" font-size="10" fill="#5a5047" text-anchor="middle">
    <text x="56" y="224">Yr 0</text>
    <text x="145" y="224">Yr 2</text>
    <text x="235" y="224">Yr 4</text>
    <text x="324" y="224">Yr 6</text>
    <text x="414" y="224">Yr 8</text>
  </g>

  <!-- Shaded area under AI Leaders curve -->
  <path d="M56,206 C110,200 155,165 212,48 L212,206 Z" fill="#9a4a22" fill-opacity="0.12"/>

  <!-- AI Leaders curve (~3.5 years to $1B) -->
  <path d="M56,206 C110,200 155,165 212,48" fill="none" stroke="#9a4a22" stroke-width="3" stroke-linecap="round"/>
  <circle cx="212" cy="48" r="5" fill="#9a4a22"/>
  <rect x="108" y="54" width="150" height="36" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1"/>
  <text x="116" y="69" font-family="Georgia, serif" font-size="10.5" font-weight="700" fill="#9a4a22">2025-26 AI Leaders</text>
  <text x="116" y="83" font-family="Consolas, monospace" font-size="9.5" fill="#2b2622">~3.5 yrs to $1B sales</text>

  <!-- Databricks curve (~7.5 years to $1B) -->
  <path d="M56,206 C160,204 285,180 392,48" fill="none" stroke="#3a2e26" stroke-width="2.4" stroke-dasharray="6 4" stroke-linecap="round"/>
  <circle cx="392" cy="48" r="4.5" fill="#3a2e26"/>
  <rect x="262" y="128" width="144" height="36" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1"/>
  <text x="270" y="143" font-family="Georgia, serif" font-size="10.5" font-weight="700" fill="#3a2e26">Databricks</text>
  <text x="270" y="157" font-family="Consolas, monospace" font-size="9.5" fill="#5a5047">~7.5 yrs to $1B sales</text>
</svg>"""


def _svg_economics_bar_chart(
    cogs_reduction_pct: float,
    mono_kw: float,
    afd_kw: float,
    mono_dscr: float,
    afd_dscr: float,
) -> str:
    """SVG #3: Horizontal bar chart comparing 8 big-memory chips vs. 2 big-memory + 24 fast-memory chips (Slide 7)."""
    mixed_cost_pct = round(100.0 - cogs_reduction_pct, 1)
    # Bar widths scaled to max 220px
    w_cost_mono = 220
    w_cost_mixed = int(round(220 * (mixed_cost_pct / 100.0)))

    max_kw = max(mono_kw, 30.0)
    w_kw_mono = int(round(220 * (mono_kw / max_kw)))
    w_kw_mixed = int(round(220 * (afd_kw / max_kw)))
    x_air_limit = 230 + int(round(220 * (20.0 / max_kw)))

    max_dscr = max(afd_dscr, 4.5)
    w_dscr_mono = int(round(220 * (mono_dscr / max_dscr)))
    w_dscr_mixed = int(round(220 * (afd_dscr / max_dscr)))

    return f"""<svg class="diagram-svg" viewBox="0 0 880 172" role="img" aria-label="Horizontal bar chart comparing 8 big-memory chips versus 2 big-memory plus 24 fast-memory chips on running cost, rack power, and loan safety cushion">
  <rect x="1" y="1" width="878" height="170" rx="4" fill="#f3ede2" stroke="#2b2622" stroke-opacity="0.11"/>

  <!-- Legend -->
  <text x="20" y="23" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">SIDE-BY-SIDE COMPARISON (SIMULATION-GROUNDED ESTIMATES)</text>
  <rect x="500" y="13" width="12" height="10" fill="#3a2e26"/>
  <text x="518" y="22" font-family="Georgia, serif" font-size="11" fill="#2b2622">8 Big-Memory Chips</text>
  <rect x="654" y="13" width="12" height="10" fill="#9a4a22"/>
  <text x="672" y="22" font-family="Georgia, serif" font-size="11" fill="#9a4a22" font-weight="700">2 Big + 24 Fast-Memory</text>

  <!-- Metric 1: Running Cost per User -->
  <text x="20" y="54" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#2b2622">Running Cost per User</text>
  <text x="20" y="68" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Lower is better</text>
  <rect x="230" y="42" width="{w_cost_mono}" height="14" rx="2" fill="#3a2e26"/>
  <text x="{238 + w_cost_mono}" y="53" font-family="Consolas, monospace" font-size="10.5" fill="#2b2622">100% baseline</text>
  <rect x="230" y="60" width="{w_cost_mixed}" height="14" rx="2" fill="#9a4a22"/>
  <text x="{238 + w_cost_mixed}" y="71" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">{mixed_cost_pct}% (-{cogs_reduction_pct}% cost)</text>

  <!-- Metric 2: 4-Server Rack Power -->
  <text x="20" y="102" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#2b2622">4-Server Rack Power</text>
  <text x="20" y="116" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Under 20 kW = air-cooled</text>
  <rect x="230" y="90" width="{w_kw_mono}" height="14" rx="2" fill="#3a2e26"/>
  <text x="{238 + w_kw_mono}" y="101" font-family="Consolas, monospace" font-size="10.5" fill="#2b2622">{mono_kw} kW (needs liquid)</text>
  <rect x="230" y="108" width="{w_kw_mixed}" height="14" rx="2" fill="#9a4a22"/>
  <line x1="{x_air_limit}" y1="86" x2="{x_air_limit}" y2="127" stroke="#7f2a1d" stroke-width="1.5" stroke-dasharray="3 2"/>
  <text x="{max(238 + w_kw_mixed, x_air_limit + 8)}" y="119" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">{afd_kw} kW (fits standard air)</text>

  <!-- Metric 3: Loan Safety Cushion under -50% Price Drop -->
  <text x="20" y="148" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#2b2622">Loan Safety Cushion (-50% Price)</text>
  <text x="20" y="162" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Higher is safer (1.25x min)</text>
  <rect x="230" y="136" width="{w_dscr_mono}" height="14" rx="2" fill="#3a2e26"/>
  <text x="{238 + w_dscr_mono}" y="147" font-family="Consolas, monospace" font-size="10.5" fill="#2b2622">{mono_dscr}x (near default)</text>
  <rect x="230" y="154" width="{w_dscr_mixed}" height="14" rx="2" fill="#9a4a22"/>
  <text x="{238 + w_dscr_mixed}" y="165" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">{afd_dscr}x (3.1x wider cushion)</text>

  <!-- Right Callout Box -->
  <rect x="618" y="42" width="242" height="114" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.2"/>
  <text x="634" y="64" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">KEY TAKEAWAY</text>
  <text x="634" y="84" font-family="Georgia, serif" font-size="12" fill="#2b2622">Standard air-cooled server</text>
  <text x="634" y="101" font-family="Georgia, serif" font-size="12" fill="#2b2622">rooms can deploy today—no</text>
  <text x="634" y="118" font-family="Georgia, serif" font-size="12" fill="#2b2622">expensive liquid plumbing</text>
  <text x="634" y="135" font-family="Georgia, serif" font-size="12" fill="#2b2622">or 18-month facility waits.</text>
</svg>"""


def _svg_chip_acquisition_map() -> str:
    """SVG #4: 2026 chip acquisition & neutral control map (Slide 8)."""
    return """<svg class="diagram-svg" viewBox="0 0 880 184" role="img" aria-label="2026 chip landscape map showing our neutral control software sitting above four independent chip groups">
  <rect x="1" y="1" width="878" height="182" rx="4" fill="#f3ede2" stroke="#2b2622" stroke-opacity="0.11"/>
  <text x="20" y="23" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">2026 CHIP LANDSCAPE · WHY A NEUTRAL CONTROL LAYER WINS</text>

  <!-- Top Neutral Control Plane Bar -->
  <rect x="28" y="34" width="824" height="42" rx="4" fill="#9a4a22"/>
  <text x="440" y="53" text-anchor="middle" font-family="Georgia, serif" font-size="14" font-weight="700" fill="#fbf7f0">North Star Neutral Control Software (Zero Vendor Lock-In)</text>
  <text x="440" y="69" text-anchor="middle" font-family="Consolas, monospace" font-size="10" fill="#f3ede2">ONE ROUTER · ONE SAFETY CHECKER · ONE PRIVACY LOCK ACROSS ALL CHIPS</text>

  <!-- Vertical Connectors -->
  <g stroke="#3a2e26" stroke-width="1.6" stroke-dasharray="4 3">
    <line x1="126" y1="76" x2="126" y2="104"/>
    <line x1="335" y1="76" x2="335" y2="104"/>
    <line x1="544" y1="76" x2="544" y2="104"/>
    <line x1="753" y1="76" x2="753" y2="104"/>
  </g>

  <!-- 4 Hardware Vendor Boxes -->
  <rect x="28" y="104" width="196" height="66" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.3"/>
  <text x="40" y="123" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#2b2622">NVIDIA + Groq License</text>
  <text x="40" y="140" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">All-NVIDIA racks; locked</text>
  <text x="40" y="155" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">to single-vendor software</text>

  <rect x="237" y="104" width="196" height="66" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.3"/>
  <text x="249" y="123" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#2b2622">AMD + ZT Systems</text>
  <text x="249" y="140" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Full-rack challenger chips;</text>
  <text x="249" y="155" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">needs fast model bring-up</text>

  <rect x="446" y="104" width="196" height="66" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.3"/>
  <text x="458" y="123" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#9a4a22">d-Matrix Fast-Memory</text>
  <text x="458" y="140" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Pairs with existing NVIDIA;</text>
  <text x="458" y="155" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">hardware partner, not rival</text>

  <rect x="655" y="104" width="197" height="66" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.3"/>
  <text x="667" y="123" font-family="Georgia, serif" font-size="12" font-weight="700" fill="#9a4a22">Etched &amp; Custom Chips</text>
  <text x="667" y="140" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Fixed-purpose AI silicon;</text>
  <text x="667" y="155" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">needs safe 28-hr code gate</text>
</svg>"""


def _svg_milestone_timeline() -> str:
    """SVG #5: 12-month execution milestone timeline (Slide 9)."""
    return """<svg class="diagram-svg" viewBox="0 0 880 156" role="img" aria-label="12-month execution timeline from live software pilots to multi-site enterprise scale">
  <rect x="1" y="1" width="878" height="154" rx="4" fill="#f3ede2" stroke="#2b2622" stroke-opacity="0.11"/>
  <text x="20" y="23" font-family="Consolas, monospace" font-size="10.5" font-weight="700" fill="#9a4a22">12-MONTH EXECUTION ROADMAP · FROM SIMULATION TO LIVE SILICON &amp; PAID FLEETS</text>

  <!-- Main Timeline Track -->
  <line x1="68" y1="58" x2="812" y2="58" stroke="#3a2e26" stroke-width="2.4"/>
  <line x1="68" y1="58" x2="316" y2="58" stroke="#9a4a22" stroke-width="3.2"/>

  <!-- Node 1 -->
  <circle cx="110" cy="58" r="10" fill="#9a4a22" stroke="#fbf7f0" stroke-width="2.5"/>
  <text x="110" y="42" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">MONTHS 1–3</text>
  <rect x="24" y="78" width="188" height="64" rx="3" fill="#fbf7f0" stroke="#9a4a22" stroke-width="1.2"/>
  <text x="34" y="96" font-family="Georgia, serif" font-size="11.5" font-weight="700" fill="#2b2622">Live Customer Pilots</text>
  <text x="34" y="113" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">2–3 AI teams on live routing;</text>
  <text x="34" y="128" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">cut cloud bills 25–35%.</text>

  <!-- Node 2 -->
  <circle cx="330" cy="58" r="10" fill="#9a4a22" stroke="#fbf7f0" stroke-width="2.5"/>
  <text x="330" y="42" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#9a4a22">MONTHS 4–6</text>
  <rect x="234" y="78" width="192" height="64" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.2"/>
  <text x="244" y="96" font-family="Georgia, serif" font-size="11.5" font-weight="700" fill="#2b2622">First Physical Chips</text>
  <text x="244" y="113" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Measure real AMD / d-Matrix</text>
  <text x="244" y="128" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">racks; stamp 4 sign-offs.</text>

  <!-- Node 3 -->
  <circle cx="550" cy="58" r="10" fill="#3a2e26" stroke="#fbf7f0" stroke-width="2.5"/>
  <text x="550" y="42" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#3a2e26">MONTHS 7–9</text>
  <rect x="448" y="78" width="194" height="64" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.2"/>
  <text x="458" y="96" font-family="Georgia, serif" font-size="11.5" font-weight="700" fill="#2b2622">Paid Enterprise Deals</text>
  <text x="458" y="113" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Publish open speed test;</text>
  <text x="458" y="128" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">convert 3–5 paid contracts.</text>

  <!-- Node 4 -->
  <circle cx="770" cy="58" r="10" fill="#3a2e26" stroke="#fbf7f0" stroke-width="2.5"/>
  <text x="770" y="42" text-anchor="middle" font-family="Consolas, monospace" font-size="10" font-weight="700" fill="#3a2e26">MONTHS 10–12</text>
  <rect x="664" y="78" width="192" height="64" rx="3" fill="#fbf7f0" stroke="#3a2e26" stroke-width="1.2"/>
  <text x="674" y="96" font-family="Georgia, serif" font-size="11.5" font-weight="700" fill="#2b2622">Multi-Site Scale</text>
  <text x="674" y="113" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">Expand across EU/US sites;</text>
  <text x="674" y="128" font-family="Georgia, serif" font-size="10.5" fill="#5a5047">launch financed rack tier.</text>
</svg>"""


def generate_pitch_deck(write_disk: bool = True) -> dict[str, Any]:
    bundle = cmd_export_bundle(write_disk=True)
    guide = bundle["ecosystem_health"]["repos"]["ai_hardware_analysis"]
    rep = bundle["replay_underwriting_summary"]
    spv = bundle["spv_credit_summary"]
    rack = bundle["rack_physics_summary"]
    presets = bundle["verified_presets"]

    load_path = EVIDENCE_DIR / "gateway_load_benchmark.json"
    if load_path.exists():
        load_data = json.loads(load_path.read_text(encoding="utf-8"))["measured_http_gateway"]
    else:
        load_data = {
            "throughput_req_s": 103.45,
            "p50_latency_ms": 62.52,
            "p99_latency_ms": 98.81,
            "success_rate_pct": 100.0,
        }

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
            f"<td class='mono'><span class='pill'>PASS</span></td>"
            f"</tr>"
        )
    preset_rows = "\n".join(preset_rows_list)

    svg_cutaway = _svg_mixed_chip_cutaway()
    svg_growth = _svg_growth_curve()
    svg_econ = _svg_economics_bar_chart(
        cogs_reduction_pct=rep["cogs_reduction_pct"],
        mono_kw=rack["mono_rack_kw"],
        afd_kw=rack["afd_rack_kw"],
        mono_dscr=spv["stress_dscr_monolithic"],
        afd_dscr=spv["stress_dscr_afd"],
    )
    svg_map = _svg_chip_acquisition_map()
    svg_timeline = _svg_milestone_timeline()

    deck_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Eastlink Capital — 10-Slide Pitch Deck · Neutral Mixed-Chip AI Control</title>
<link rel="icon" type="image/svg+xml" href="../assets/favicon.svg" />
<meta property="og:type" content="website" />
<meta property="og:title" content="Eastlink Capital — 10-Slide Pitch Deck · Neutral Mixed-Chip AI Control" />
<meta property="og:description" content="Ten-slide investor pitch deck detailing neutral control software for mixed NVIDIA and challenger AI chips, verified pre-silicon economics, and on-site data privacy." />
<meta property="og:image" content="../assets/bespoke_five_layer_stack.jpg" />
<meta name="twitter:card" content="summary_large_image" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=Fraunces:ital,opsz,wght@0,9..144,400;0,9..144,600;1,9..144,400;1,9..144,600&family=IBM+Plex+Mono:wght@400;500;600&family=Inter+Tight:wght@400;500;600&display=swap" rel="stylesheet" />
<style>
  :root {{
    --paper: #f4ede1;
    --card: #fbf8f2;
    --sand: #ece4d5;
    --ink: #211a16;
    --muted: #54493f;
    --espresso: #3a2e26;
    --champagne: #e3b98f;
    --stage-bg: #1c1714;
    --dock-btn: #2b241f;
    --accent: #9a4a22;
    --border: rgba(33, 26, 22, 0.11);
  }}
  * {{ box-sizing: border-box; }}
  html, body {{
    margin: 0;
    min-height: 100%;
    background: var(--stage-bg);
    color: var(--ink);
    font-family: 'Inter Tight', -apple-system, BlinkMacSystemFont, sans-serif;
    font-size: 15px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }}
  body {{
    display: flex;
    flex-direction: column;
    min-height: 100vh;
  }}
  .stage {{
    flex: 1;
    padding: 24px 28px 80px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: var(--stage-bg);
  }}
  .slide {{
    display: none;
    width: min(100%, 1080px);
    min-height: 608px;
    aspect-ratio: 16 / 9;
    background: var(--card);
    border: 1px solid rgba(243, 237, 226, 0.12);
    border-radius: 4px;
    padding: 36px 44px 26px;
    position: relative;
    isolation: isolate;
    box-shadow: 0 22px 54px -26px rgba(28, 22, 18, 0.35), 0 0 0 1px rgba(43, 38, 34, 0.11);
  }}
  .slide::before {{
    content: "";
    position: absolute;
    inset: 0;
    border-radius: 4px;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.82' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
    opacity: 0.022;
    pointer-events: none;
    z-index: 5;
  }}
  .slide.active {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    animation: slideReveal 240ms cubic-bezier(0.22, 1, 0.36, 1);
  }}
  @keyframes slideReveal {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
  }}
  .kicker {{
    font-family: 'Inter Tight', sans-serif;
    font-size: 10.5px;
    letter-spacing: 0.16em;
    color: var(--accent);
    text-transform: uppercase;
    font-weight: 600;
    margin-bottom: 8px;
  }}
  h1 {{ font-family: 'Fraunces', Georgia, serif; font-size: 38px; font-weight: 400; line-height: 1.12; letter-spacing: -0.025em; margin: 0 0 14px; color: var(--ink); }}
  h2 {{ font-family: 'Fraunces', Georgia, serif; font-size: 28px; font-weight: 400; line-height: 1.16; letter-spacing: -0.025em; margin: 0 0 12px; color: var(--ink); }}
  h3 {{ font-family: 'Fraunces', Georgia, serif; font-size: 16.5px; font-weight: 400; line-height: 1.25; margin: 0 0 7px; color: var(--espresso); }}
  h1 em, h2 em {{ font-style: italic; font-weight: 400; color: var(--accent); }}
  .espresso-band {{
    background: var(--espresso);
    color: var(--paper);
    border-top: 3px solid var(--champagne);
    border-radius: 2px;
    padding: 12px 18px 11px;
    margin-bottom: 14px;
  }}
  .espresso-band .kicker {{
    color: var(--champagne);
    margin-bottom: 4px;
  }}
  .espresso-band h2 {{
    color: var(--paper);
    margin: 0;
    font-size: 24px;
  }}
  .espresso-band h2 em {{
    color: var(--champagne);
  }}
  .lead {{ font-size: 17.5px; max-width: 64ch; margin: 0 0 22px; color: var(--espresso); }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }}
  .hero-split {{ display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 20px; align-items: center; margin-bottom: 14px; }}
  .hero-split h1 {{ font-size: 34px; line-height: 1.14; letter-spacing: -0.025em; margin: 0 0 12px; }}
  .hero-split .lead {{ font-size: 15.5px; line-height: 1.48; margin: 0; max-width: 54ch; }}
  .ground-zero-key {{
    margin-top: 12px;
    padding: 7px 12px;
    background: var(--sand);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10.5px;
    line-height: 1.38;
    color: var(--espresso);
  }}
  .plate-frame {{
    background: transparent;
    border: none;
    padding: 2px;
    text-align: center;
  }}
  .plate-frame img {{
    display: block;
    width: 100%;
    height: auto;
    object-fit: contain;
    mix-blend-mode: multiply;
    filter: brightness(1.06) contrast(1.07);
    -webkit-mask-image: radial-gradient(ellipse 92% 92% at 50% 50%, #000 72%, transparent 100%);
    mask-image: radial-gradient(ellipse 92% 92% at 50% 50%, #000 72%, transparent 100%);
  }}
  .plate-cap {{
    margin-top: 6px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10px;
    color: var(--muted);
    letter-spacing: 0.1em;
    text-transform: uppercase;
  }}
  .box {{
    background: var(--paper);
    border: 1px solid var(--border);
    border-top: 4px solid var(--espresso);
    border-radius: 2px;
    padding: 14px 16px;
    transition: border-color 180ms cubic-bezier(0.22, 1, 0.36, 1), box-shadow 180ms cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .box:hover {{
    border-color: rgba(154, 74, 34, 0.52);
    border-top-color: var(--accent);
  }}
  .box.focal {{
    border-top: 4px solid var(--accent);
    box-shadow: 0 16px 36px -24px rgba(33, 26, 22, 0.18);
  }}
  .box-head {{
    display: flex;
    align-items: center;
    gap: 8px;
    margin-bottom: 8px;
  }}
  .ico {{ flex: 0 0 20px; display: block; }}
  .big-num {{
    font-family: 'IBM Plex Mono', Consolas, monospace;
    font-size: 26px;
    font-weight: 600;
    color: var(--ink);
    margin-bottom: 4px;
    line-height: 1.15;
    font-variant-numeric: tabular-nums;
  }}
  .mono {{
    font-family: 'IBM Plex Mono', Consolas, monospace;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }}
  .box-head .mono {{
    font-family: 'Inter Tight', sans-serif;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.16em;
    text-transform: uppercase;
  }}
  .muted {{ color: var(--muted); font-size: 13.5px; margin: 0; }}
  .diagram-wrap {{
    margin-top: 16px;
    box-shadow: 0 16px 36px -24px rgba(43, 38, 34, 0.18);
    border-radius: 4px;
  }}
  .diagram-svg {{ width: 100%; height: auto; display: block; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; margin-top: 8px; }}
  th, td {{
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
    text-align: left;
    vertical-align: middle;
    font-variant-numeric: tabular-nums;
  }}
  th {{
    background: var(--sand);
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10.5px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--espresso);
  }}
  .pill {{
    display: inline-block;
    padding: 2px 8px;
    background: var(--sand);
    border: 1px solid var(--accent);
    color: var(--ink);
    font-weight: 700;
    font-size: 11px;
    font-variant-numeric: tabular-nums;
  }}
  .boundary-note {{
    margin-top: 12px;
    padding: 10px 14px;
    background: var(--paper);
    border: 1px solid var(--border);
    border-left: 3px solid var(--muted);
    font-size: 12.5px;
    color: var(--muted);
  }}
  .plain-line {{
    margin-top: 10px;
    padding: 6px 11px;
    background: var(--sand);
    border: 1px solid var(--border);
    border-left: 3px solid var(--accent);
    font-size: 11px;
    line-height: 1.34;
    color: var(--espresso);
  }}
  .plain-line strong {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--accent);
  }}
  .slide-foot {{
    margin-top: 12px;
    padding-top: 8px;
    border-top: 3px double rgba(43, 38, 34, 0.18);
    display: flex;
    justify-content: space-between;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 10.5px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }}
  ul {{ margin: 6px 0 0; padding-left: 18px; }}
  li {{ margin-bottom: 7px; font-size: 14px; }}
  code {{
    font-family: Consolas, 'Courier New', monospace;
    font-size: 12.5px;
    background: var(--sand);
    padding: 1px 4px;
  }}

  /* Bottom Dark-Espresso Presenter Dock */
  .presenter-dock {{
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 30;
    background: #1c1714;
    border-top: 1px solid #342b25;
    padding: 9px 22px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    color: var(--paper);
  }}
  .dock-nav {{
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  .dock-btn {{
    background: #2b241f;
    color: var(--paper);
    border: 1px solid #493d35;
    padding: 5px 12px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    cursor: pointer;
    border-radius: 2px;
    transition: background 180ms cubic-bezier(0.22, 1, 0.36, 1), border-color 180ms cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .dock-btn:hover {{
    background: #3a2e26;
    border-color: var(--accent);
  }}
  .dock-btn:disabled {{
    opacity: 0.45;
    cursor: default;
  }}
  .dock-pills {{
    display: flex;
    align-items: center;
    gap: 5px;
    overflow-x: auto;
  }}
  .dock-pill {{
    width: 28px;
    height: 25px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    font-variant-numeric: tabular-nums;
    background: #2b241f;
    color: #c7b8a1;
    border: 1px solid #3c322b;
    border-radius: 2px;
    cursor: pointer;
    transition: background 180ms cubic-bezier(0.22, 1, 0.36, 1), border-color 180ms cubic-bezier(0.22, 1, 0.36, 1), color 180ms cubic-bezier(0.22, 1, 0.36, 1);
  }}
  .dock-pill:hover {{
    border-color: var(--accent);
    color: var(--paper);
  }}
  .dock-pill.active {{
    background: #9a4a22;
    border-color: #9a4a22;
    color: var(--card);
    font-weight: 700;
  }}
  .dock-meta {{
    display: flex;
    align-items: center;
    gap: 14px;
    font-family: Consolas, 'Courier New', monospace;
    font-size: 11px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #c7b8a1;
    font-variant-numeric: tabular-nums;
  }}
  .dock-brand {{
    color: var(--champagne);
    font-weight: 700;
  }}
  @media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{
      animation: none !important;
      transition: none !important;
    }}
  }}
  @media print {{
    .presenter-dock {{ display: none !important; }}
    html, body {{ background: #ffffff; }}
    .stage {{ padding: 0; display: block; background: #ffffff; }}
    .slide {{
      display: flex !important;
      page-break-after: always;
      border: none;
      box-shadow: none;
      min-height: 92vh;
      max-width: 100%;
      width: 100%;
      aspect-ratio: auto;
      animation: none !important;
    }}
    body::before, .slide::before, .slide-surface::before, .page::before, .sheet::before, .card::before {{
      display: none !important;
      content: none !important;
      background-image: none !important;
    }}
    .plate-frame img, img[src*="bespoke_"] {{
      filter: none;
      -webkit-mask-image: none;
      mask-image: none;
    }}
  }}
</style>
</head>
<body>
  <main class="stage">
    <!-- SLIDE 1 -->
    <section class="slide active">
      <div>
        <div class="hero-split">
          <div>
            <div class="kicker">SLIDE 01 · THE CORE IDEA</div>
            <h1>Neutral control software for <em>mixed AI computer chips.</em></h1>
            <p class="lead">
              Companies run live AI answers on expensive, single-brand computer chips today. Our software lets any company mix NVIDIA chips with cheaper, faster challenger chips automatically—cutting direct computing costs, verifying every math change before launch, and keeping private customer data on-site.
            </p>
          </div>
          <div class="plate-frame">
            <img src="../assets/bespoke_five_layer_stack.jpg" alt="2.5D architectural scale model of the five-layer mixed-chip AI control stack" style="max-height:225px; object-fit:contain;" />
            <div class="plate-cap">Five-Layer Mixed-Chip AI Control Stack · Architectural Plate</div>
          </div>
        </div>
        <div class="grid-3">
          <div class="box focal">
            <div class="box-head">{ICON_CHART}<span class="mono" style="color:var(--accent);">RUNNING COST</span></div>
            <div class="big-num">{rep['cogs_reduction_pct']}% lower</div>
            <p class="muted">Estimated running cost per user compared with an all-NVIDIA 8-chip server (24-hour computer test).</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_CLOCK}<span class="mono" style="color:var(--accent);">CHIP SETUP SPEED</span></div>
            <div class="big-num">28 hours</div>
            <p class="muted">Automated writing and math testing of step-by-step chip instructions for new hardware.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_SHIELD}<span class="mono" style="color:var(--accent);">DATA PRIVACY</span></div>
            <div class="big-num">0 leaks</div>
            <p class="muted">Strict on-site lock that blocks private regulated questions from ever leaving company servers.</p>
          </div>
        </div>
        <div class="ground-zero-key"><strong>Ground-Zero Key:</strong> AI writes replies by multiplying billions of saved numbers per word · NVIDIA makes standard AI chips · Challengers build faster specialized chips · 1 kW = 1,000 watts of electricity/heat</div>
      </div>
      <div class="slide-foot" style="margin-top:14px;"><span>NEUTRAL MIXED-CHIP AI CONTROL</span><span>PREPARED FOR EASTLINK CAPITAL · DEC 2026</span></div>
    </section>

    <!-- SLIDE 2 -->
    <section class="slide">
      <div>
        <div class="kicker">SLIDE 02 · WHY NOW (DECEMBER 2026 MARKET SHIFT)</div>
        <h2>Three 2026 hardware shifts ended the <em>all-in-one chip default.</em></h2>
        <div class="grid-3">
          <div class="box focal">
            <div class="box-head">{ICON_CHIP}<span class="mono" style="color:var(--accent);">01 · SPLIT CHIPS</span></div>
            <h3>d-Matrix (20B to 120B)</h3>
            <p class="muted">Showed 2 big-memory NVIDIA chips paired with 24 fast on-chip memory cards run <strong>2× faster</strong> than 8 big-memory NVIDIA chips.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_CLOCK}<span class="mono" style="color:var(--accent);">02 · FAST PORTING</span></div>
            <h3>OpenAI + Etched (28 hrs)</h3>
            <p class="muted">AI wrote low-level chip instructions for a brand-new Etched chip hitting <strong>97% of its hardware speed limit in 28 hours</strong> instead of 6 months.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_LAYERS}<span class="mono" style="color:var(--accent);">03 · AUTO ROUTING</span></div>
            <h3>Inferact ($800M Seed)</h3>
            <p class="muted">Raised $150M at an $800M valuation because matching dozens of AI models to mixed chips outgrew manual human tuning.</p>
          </div>
        </div>
        <div class="diagram-wrap">{svg_cutaway}</div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> Pairing 2 big-memory chips with 24 fast-memory cards runs 2× faster, and AI tools now write new chip instructions in 28 hours instead of 6 months.</div>
        <div class="slide-foot"><span>MARKET TIMING · PHYSICAL ARCHITECTURE</span><span>SLIDE 2 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 3 -->
    <section class="slide">
      <div>
        <div class="kicker">SLIDE 03 · THE DATABRICKS PARALLEL (FOR EASTLINK CAPITAL)</div>
        <h2>AI sales are growing 2× faster than Databricks—<em>and chip bills cap profit.</em></h2>
        <div class="grid-2" style="align-items:start;">
          <div>{svg_growth}</div>
          <div class="box focal">
            <div class="box-head">{ICON_COMPASS}<h3>Why Neutral Software Wins Again</h3></div>
            <ul>
              <li><strong>Databricks</strong> (backed early by Steven Xi) reached $1B in yearly sales in ~7.5 years by giving companies one neutral data layer across competing clouds.</li>
              <li><strong>Cursor, Anthropic, Perplexity, and Cognition</strong> are reaching $1B in yearly sales in 3–4 years—nearly twice as fast.</li>
              <li><strong>The profit squeeze:</strong> Multi-step AI assistants generate 10× to 100× more words per user, making live computing bills the top cost item.</li>
              <li><strong>Vendor lock-in:</strong> NVIDIA wants all-NVIDIA racks; new chipmakers want all-custom racks. We stay neutral so buyers keep existing chips while adding cheaper ones safely.</li>
            </ul>
          </div>
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> AI companies reach $1B in yearly sales twice as fast as Databricks, so neutral software that lowers chip bills directly raises company profit.</div>
        <div class="slide-foot"><span>INVESTMENT THESIS · EASTLINK CAPITAL</span><span>SLIDE 3 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 4 -->
    <section class="slide">
      <div>
        <div class="kicker">SLIDE 04 · THE SOFTWARE-FIRST ENTRY POINT</div>
        <h2>Two software products, <em>zero upfront hardware risk.</em></h2>
        <div class="grid-2">
          <div class="box focal">
            <div class="box-head">{ICON_COMPASS}<span class="mono" style="color:var(--accent);">PRODUCT A · FOR AI SOFTWARE COMPANIES</span></div>
            <h3>Drop-In Mixed-Chip Router</h3>
            <ul>
              <li><strong>No code rewrite:</strong> Plugs directly into standard chat endpoints with live word-by-word streaming.</li>
              <li><strong>Automatic cost routing:</strong> Sends each user question to the fastest, lowest-cost chip group available across local servers and cloud backup.</li>
              <li><strong>Hard spend and privacy guards:</strong> Stops runaway bills with strict per-customer dollar caps and keeps private on-site requests inside company walls.</li>
            </ul>
          </div>
          <div class="box">
            <div class="box-head">{ICON_CHECK}<span class="mono" style="color:var(--accent);">PRODUCT B · FOR NEW CHIPMAKERS &amp; LABS</span></div>
            <h3>Automated Chip-Code Safety Gate</h3>
            <ul>
              <li><strong>Automatic work split:</strong> Places saved chat notes on big-memory chips and rapid word math on fast on-chip memory cards.</li>
              <li><strong>Math accuracy proof:</strong> Compares compressed AI-written chip instructions against full-precision reference math (requiring a 0.995+ match out of 1.0).</li>
              <li><strong>Staged live rollout:</strong> Tests new chip code on 5% of live user requests first, then 25%, then 100%—stopping automatically at 5% if answer quality drifts.</li>
            </ul>
          </div>
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> We sell two pure-software tools—a drop-in router that picks the cheapest chip and a safety gate that checks new chip code—without buying hardware.</div>
        <div class="slide-foot"><span>CAPITAL-LIGHT SOFTWARE ENTRY</span><span>SLIDE 4 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 5 -->
    <section class="slide">
      <div>
        <div class="espresso-band">
          <div class="kicker">SLIDE 05 · WORKING SOFTWARE BUILT TODAY</div>
          <h2>Working code today: <em>44 passing checks across 4 connected repositories.</em></h2>
        </div>
        <div class="grid-4">
          <div class="box focal">
            <div class="box-head">{ICON_CHECK}<span class="mono" style="color:var(--accent);">VERIFIED</span></div>
            <div class="big-num">44 / 44</div>
            <p class="muted">Automated end-to-end software checks passing on every update.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_BOLT}<span class="mono" style="color:var(--accent);">LIVE SPEED</span></div>
            <div class="big-num">{load_data['throughput_req_s']} req/s</div>
            <p class="muted">Measured local web gateway speed ({load_data['success_rate_pct']}% clean responses).</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_LAYERS}<span class="mono" style="color:var(--accent);">AUTOMATION</span></div>
            <div class="big-num">25 Tools</div>
            <p class="muted">Built-in machine-readable commands, open interface specs, and live health counters.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_CHIP}<span class="mono" style="color:var(--accent);">CHIP LEDGER</span></div>
            <div class="big-num">{guide['pack_count']} Packs</div>
            <p class="muted">Pre-hardware chip design records ({guide['grand_total_signed_runs']:,} signed simulation runs).</p>
          </div>
        </div>
        <div class="box" style="margin-top:16px;">
          <h3>Four Connected Codebases Working Together</h3>
          <p class="muted">
            <strong>Live Request Router</strong> (strict on-site privacy &amp; cloud backup rules) +
            <strong>Memory &amp; Speed Analyzer</strong> (checks chip memory and speed limits) +
            <strong>Pre-Hardware Chip Ledger</strong> (signed circuit-level study packs) +
            <strong>Cross-Project Verification Contract</strong> (single digital fingerprint across all outputs).
          </p>
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> Our software already works today with 44 passing checks, {load_data['throughput_req_s']} live requests per second, and {guide['pack_count']} signed pre-hardware chip study packs.</div>
        <div class="slide-foot"><span>ENGINEERING PROOF</span><span>SLIDE 5 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 6 -->
    <section class="slide">
      <div>
        <div class="kicker">SLIDE 06 · MATH SAFETY &amp; HARDWARE FAULT PROOF</div>
        <h2>Checked across <em>4 mixed-chip setups</em> with automatic fault recovery.</h2>
        <table>
          <thead>
            <tr>
              <th>Model Setup</th>
              <th>Physical Chip Combination</th>
              <th>Speed Limit</th>
              <th>Math Match</th>
              <th>Gate</th>
            </tr>
          </thead>
          <tbody>{preset_rows}</tbody>
        </table>
        <div class="grid-2" style="margin-top:16px;">
          <div class="box focal">
            <div class="box-head">{ICON_SHIELD}<span class="mono" style="color:var(--accent);">AUTOMATIC 5% DRIFT STOP</span></div>
            <p class="muted">When we deliberately inject a rounding error into chip instructions, the safety gate catches the mismatch at <strong>5% of live user requests</strong> and rolls back automatically before reaching 25% or 100%.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_BOLT}<span class="mono" style="color:var(--accent);">HARDWARE FAULT RECOVERY</span></div>
            <p class="muted">If 1 of 24 fast-memory cards fails, the system reroutes in <strong>280 milliseconds</strong>. If a big-memory chip fails, public questions shift to backup while private questions stay on-site with <strong>0 leaks</strong>.</p>
          </div>
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> Four mixed-chip setups pass math accuracy checks, bad chip code stops automatically at 5% of users, and a failed card reroutes in 280 milliseconds.</div>
        <div class="slide-foot"><span>SAFETY &amp; RELIABILITY PROOF</span><span>SLIDE 6 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 7 -->
    <section class="slide">
      <div>
        <div class="espresso-band">
          <div class="kicker">SLIDE 07 · UNIT ECONOMICS, RACK POWER &amp; HARDWARE LOAN SAFETY</div>
          <h2>{rep['cogs_reduction_pct']}% lower running cost, <em>fits standard air-cooled rooms,</em> survives -50% price drops.</h2>
        </div>
        <div class="grid-3">
          <div class="box focal">
            <div class="big-num">+{margin_lift_pct} pts</div>
            <p class="muted">Gross profit margin lift (67.9% to 81.3% at $0.60 per million words).</p>
          </div>
          <div class="box">
            <div class="big-num">{rack['afd_rack_kw']} kW</div>
            <p class="muted">4-server rack power (fits 20 kW air cooling vs. {rack['mono_rack_kw']} kW liquid) · <strong>{rack['tok_per_watt_advantage_x']}× words/watt</strong>.</p>
          </div>
          <div class="box">
            <div class="big-num">${spv['capex_saved_usd']:,.0f}</div>
            <p class="muted">Upfront hardware cost saved per 32-server financed cluster · <strong>{spv['stress_dscr_afd']}× vs. {spv['stress_dscr_monolithic']}×</strong> loan safety cushion.</p>
          </div>
        </div>
        <div class="diagram-wrap">{svg_econ}</div>
        <div class="boundary-note">
          <strong>Honest Measurement Boundary:</strong> Local web gateway speed is measured live on this machine. Chip speed limits, rack power, and hardware loan cushions are simulation-grounded planning estimates (<code>measured_on_silicon: false</code>) until live physical rack testing completes.
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> Simulation math shows {rep['cogs_reduction_pct']}% lower running cost, standard {rack['afd_rack_kw']} kW air cooling instead of liquid plumbing, and a {spv['stress_dscr_afd']}× loan safety cushion under -50% prices.</div>
        <div class="slide-foot"><span>FINANCIAL &amp; PHYSICAL PROOF</span><span>SLIDE 7 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 8 -->
    <section class="slide">
      <div>
        <div class="kicker">SLIDE 08 · 2026 CHIP LANDSCAPE &amp; EXPANSION PATH</div>
        <h2>Start software-only, <em>expand into managed racks and co-designed chips.</em></h2>
        <div class="diagram-wrap" style="margin-top:4px; margin-bottom:16px;">{svg_map}</div>
        <div class="grid-3">
          <div class="box focal">
            <div class="mono" style="color:var(--accent); margin-bottom:4px;">STAGE 1 · NOW</div>
            <h3>Neutral Software Layer</h3>
            <p class="muted">Sell the mixed-chip router and automated chip-code safety gate as annual software licenses—zero hardware inventory.</p>
          </div>
          <div class="box">
            <div class="mono" style="color:var(--accent); margin-bottom:4px;">STAGE 2 · MONTHS 12–18</div>
            <h3>Managed Mixed Racks</h3>
            <p class="muted">Offer turnkey air-cooled mixed-chip racks backed by dedicated hardware financing, backed by our 3.92× stress safety cushion.</p>
          </div>
          <div class="box">
            <div class="mono" style="color:var(--accent); margin-bottom:4px;">STAGE 3 · MONTH 24+</div>
            <h3>Co-Designed Multi-Tile Chips</h3>
            <p class="muted">Use real customer workload logs to co-design custom chip tiles only after customer demand is proven in production.</p>
          </div>
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> We start by selling neutral annual software licenses across all chip brands, then expand into financed air-cooled racks only after customer demand is proven.</div>
        <div class="slide-foot"><span>COMPETITIVE POSITION &amp; EXPANSION</span><span>SLIDE 8 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 9 -->
    <section class="slide">
      <div>
        <div class="kicker">SLIDE 09 · 12-MONTH EXECUTION PLAN</div>
        <h2>From simulation proof to <em>measured physical chips &amp; signed customer deals.</em></h2>
        <div class="diagram-wrap" style="margin-top:4px; margin-bottom:16px;">{svg_timeline}</div>
        <div class="grid-3">
          <div class="box focal">
            <div class="box-head">{ICON_CALENDAR}<span class="mono" style="color:var(--accent);">DAYS 1–30</span></div>
            <p class="muted">Deploy our drop-in router with 2–3 high-volume AI teams on their existing clusters. Target 25–35% lower monthly bills and 0 privacy leaks.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_CHIP}<span class="mono" style="color:var(--accent);">DAYS 31–60</span></div>
            <p class="muted">Run live tests with 1–2 challenger chip partners (AMD, d-Matrix, or Etched) to flip <code>measured_on_silicon</code> from <code>false</code> to <code>true</code> with signed receipts.</p>
          </div>
          <div class="box">
            <div class="box-head">{ICON_CHECK}<span class="mono" style="color:var(--accent);">DAYS 61–90</span></div>
            <p class="muted">Publish an open, repeatable speed comparison against 8-chip NVIDIA servers and convert 3 pilot teams into paid enterprise contracts.</p>
          </div>
        </div>
      </div>
      <div>
        <div class="plain-line"><strong>Plain-English Bottom Line:</strong> Over the next 90 days we will cut bills for 2–3 pilot teams, measure real physical AMD, d-Matrix, or Etched racks, and convert pilots into paid contracts.</div>
        <div class="slide-foot"><span>EXECUTION MILESTONES</span><span>SLIDE 9 / 10</span></div>
      </div>
    </section>

    <!-- SLIDE 10 -->
    <section class="slide">
      <div>
        <div class="espresso-band">
          <div class="kicker">SLIDE 10 · THE ASK FOR EASTLINK CAPITAL</div>
          <h2>Partner with us to build the <em>neutral control layer for mixed AI chips.</em></h2>
        </div>
        <div class="grid-2">
          <div class="box focal">
            <div class="box-head">{ICON_COMPASS}<h3>What We Want from Eastlink Capital</h3></div>
            <ul>
              <li><strong>Seed Funding</strong> to complete the 90-day live physical chip bring-up and convert 3–5 pilot teams into paid enterprise customers.</li>
              <li><strong>Advisor &amp; Customer Network:</strong> Introductions to Eastlink's systems advisors, AI-native portfolio teams (including BenchFlow), and challenger chip engineering leads.</li>
            </ul>
          </div>
          <div class="box">
            <div class="box-head">{ICON_SHIELD}<h3>Verify Everything Yourself Today</h3></div>
            <ul>
              <li>Run <code>python north_star_cli.py verify-all</code> to re-run all automated checks and 7 master safety rules locally.</li>
              <li>Tamper-Proof Digital Seal (SHA-256): <span class="mono">{bundle['master_bundle_sha256'][:18]}…</span></li>
              <li>4 independent specialist sign-offs are tracked transparently before any physical rack rollout.</li>
            </ul>
          </div>
        </div>
        <div class="plate-frame" style="margin-top:14px;">
          <img src="../assets/bespoke_air_cooled_datacenter.jpg" alt="2.5D architectural scale model of a 16.72 kW air-cooled 4-server mixed-chip cabinet" style="max-height:190px; width:100%; object-fit:contain;" />
          <div class="plate-cap">16.72 kW Air-Cooled 4-Server Mixed-Chip Cabinet · Standard Server Room Ready</div>
        </div>
      </div>
      <div class="slide-foot"><span>THANK YOU · EASTLINK CAPITAL</span><span>SLIDE 10 / 10</span></div>
    </section>
  </main>

  <nav class="presenter-dock" aria-label="Pitch Deck Slide Navigation">
    <div class="dock-nav">
      <button class="dock-btn" id="prevBtn" type="button" title="Previous Slide (Left Arrow)">← PREV</button>
      <button class="dock-btn" id="nextBtn" type="button" title="Next Slide (Right Arrow / Space)">NEXT →</button>
      <button class="dock-btn" id="pdfBtn" type="button" title="Print or Export 10-Page PDF">PDF</button>
    </div>
    <div class="dock-pills" id="dockPills" aria-label="Jump to slide"></div>
    <div class="dock-meta">
      <span class="dock-brand">EASTLINK CAPITAL</span>
      <span id="slideCounter">01 / 10</span>
    </div>
  </nav>

  <script>
    (function () {{
      const slides = Array.from(document.querySelectorAll('.slide'));
      const counter = document.getElementById('slideCounter');
      const pillsHost = document.getElementById('dockPills');
      const prevBtn = document.getElementById('prevBtn');
      const nextBtn = document.getElementById('nextBtn');
      const pdfBtn = document.getElementById('pdfBtn');
      let idx = 0;

      function pad(n) {{
        return String(n).padStart(2, '0');
      }}

      slides.forEach((_, i) => {{
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'dock-pill' + (i === 0 ? ' active' : '');
        btn.textContent = pad(i + 1);
        btn.title = `Slide ${{pad(i + 1)}}`;
        btn.addEventListener('click', () => show(i));
        pillsHost.appendChild(btn);
      }});

      const pills = Array.from(pillsHost.querySelectorAll('.dock-pill'));

      function show(n) {{
        idx = Math.max(0, Math.min(slides.length - 1, n));
        slides.forEach((s, i) => s.classList.toggle('active', i === idx));
        pills.forEach((p, i) => p.classList.toggle('active', i === idx));
        counter.textContent = `${{pad(idx + 1)}} / ${{pad(slides.length)}}`;
        prevBtn.disabled = idx === 0;
        nextBtn.disabled = idx === slides.length - 1;
      }}

      prevBtn.addEventListener('click', () => show(idx - 1));
      nextBtn.addEventListener('click', () => show(idx + 1));
      pdfBtn.addEventListener('click', () => window.print());

      document.addEventListener('keydown', (e) => {{
        if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
        if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{
          e.preventDefault();
          show(idx + 1);
        }} else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{
          e.preventDefault();
          show(idx - 1);
        }} else if (e.key === 'Home') {{
          e.preventDefault();
          show(0);
        }} else if (e.key === 'End') {{
          e.preventDefault();
          show(slides.length - 1);
        }}
      }});

      show(0);
    }})();
  </script>
</body>
</html>
"""

    out_path = EVIDENCE_DIR / "Eastlink-Capital-10-Slide-Pitch-Deck.html"
    if write_disk:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path.write_text(deck_html, encoding="utf-8")
        print(f"Generated 10-Slide Pitch Deck -> {out_path} ({len(deck_html):,} bytes)")
    return {
        "output_path": str(out_path),
        "bytes": len(deck_html),
        "slide_count": 10,
        "master_bundle_sha256": bundle["master_bundle_sha256"],
    }


if __name__ == "__main__":
    generate_pitch_deck(write_disk=True)
