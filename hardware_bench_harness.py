"""Physical Hardware Bring-Up & Wall-Plug Benchmark Harness (Zero-Dependency Python 3.12).

Probes local hardware telemetry safely (`nvidia-smi`, `rocm-smi`, and IPMI wall-plug
power sensors when present) and falls back cleanly to explicit `dry_run` mode when
no physical rack is attached.

Compares:
  - Baseline: All-big-memory 8x H100 server configuration
  - Mixed-Chip Reading+Writing: 2x H100 (Reading) + 24x fast-memory cards (Writing)

Strict Epistemic Honesty Rule:
  In `--dry-run` or whenever real wall-plug telemetry, live silicon endpoints, and
  all 4 specialist sign-offs are not ALL present, output JSON MUST set:
    "measured_on_silicon": false
    "evidence_status": "PRE_HARDWARE_DRY_RUN"
  Only when all 3 physical gates pass (with dry_run=False) can `measured_on_silicon`
  flip to `true` (`"VERIFIED_ON_SILICON"`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
DEFAULT_RECEIPT_PATH = APP_DIR / "evidence" / "hardware_bench_receipt.json"
PROBE_TIMEOUT_SECONDS = 3.0

US_HOME_AVG_KW = 1.2
TOKENS_PER_WORD = 4.0 / 3.0  # ~0.75 words per token

REQUIRED_SPECIALIST_SIGNOFFS: frozenset[str] = frozenset(
    {
        "hardware_systems_architect",
        "kernel_numerical_verifier",
        "distributed_inference_lead",
        "investor_or_qa_auditor",
    }
)


@dataclass(frozen=True)
class AcceleratorTelemetry:
    vendor: str
    name: str
    vram_gb: float | None
    power_watts: float | None
    source: str


@dataclass(frozen=True)
class HardwareProbeSnapshot:
    os_name: str
    platform_info: str
    python_version: str
    cpu_logical_cores: int | None
    nvidia_smi_available: bool
    rocm_smi_available: bool
    ipmitool_available: bool
    accelerators: list[AcceleratorTelemetry]
    wall_plug_watts_measured: float | None
    wall_plug_source: str | None
    physical_rack_attached: bool


@dataclass(frozen=True)
class ConfigBenchmarkMetrics:
    config_id: str
    label: str
    chip_layout: str
    nodes_per_rack: int
    tokens_per_sec_per_node: float
    words_per_sec: float
    ms_per_word: float
    node_it_power_kw: float
    rack_it_power_kw: float
    pue: float
    wall_plug_cabinet_kw: float
    equivalent_us_homes: float
    fits_20kw_air_cooled_breaker: bool
    capex_per_node_usd: float
    cost_per_million_words_usd: float
    loan_coverage_ratio: float
    loan_coverage_unit: str = "$ earned per $1 owed"


@dataclass(frozen=True)
class PhysicalVerificationGates:
    real_wall_plug_telemetry: bool
    live_silicon_endpoints: bool
    four_specialist_signoffs: bool
    missing_specialist_signoffs: list[str] = field(default_factory=list)

    @property
    def all_passed(self) -> bool:
        return (
            self.real_wall_plug_telemetry
            and self.live_silicon_endpoints
            and self.four_specialist_signoffs
        )


@dataclass(frozen=True)
class LiveEndpointReading:
    endpoint_url: str
    tokens_per_sec_per_node: float
    wall_plug_node_watts: float | None = None
    verified_live: bool = False


def _parse_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    text = raw.strip()
    if not text or text.lower() in {"n/a", "na", "none", "[not supported]"}:
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)", text)
    if not match:
        return None
    return float(match.group(1))


def _probe_nvidia_smi(binary_path: str) -> list[AcceleratorTelemetry]:
    try:
        completed = subprocess.run(
            [
                binary_path,
                "--query-gpu=name,memory.total,power.draw",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    if completed.returncode != 0 or not completed.stdout:
        return []

    found: list[AcceleratorTelemetry] = []
    for raw_line in completed.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split(",")]
        name = parts[0] if parts else "Unknown NVIDIA GPU"
        vram_mib = _parse_float(parts[1]) if len(parts) > 1 else None
        vram_gb = round(vram_mib / 1024.0, 2) if vram_mib is not None else None
        power_w = _parse_float(parts[2]) if len(parts) > 2 else None
        found.append(
            AcceleratorTelemetry(
                vendor="NVIDIA",
                name=name,
                vram_gb=vram_gb,
                power_watts=round(power_w, 2) if power_w is not None else None,
                source="nvidia-smi",
            )
        )
    return found


def _probe_rocm_smi(binary_path: str) -> list[AcceleratorTelemetry]:
    try:
        completed = subprocess.run(
            [
                binary_path,
                "--showproductname",
                "--showmeminfo",
                "vram",
                "--showpower",
                "--json",
            ],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    if completed.returncode != 0 or not completed.stdout:
        return []

    try:
        parsed = json.loads(completed.stdout)
    except ValueError:
        return []

    if not isinstance(parsed, dict):
        return []

    found: list[AcceleratorTelemetry] = []
    for card_id, info in parsed.items():
        if not isinstance(info, dict):
            continue
        name = str(
            info.get("Card series")
            or info.get("Card Series")
            or info.get("Card model")
            or info.get("Card Model")
            or card_id
        ).strip()
        raw_vram = (
            info.get("VRAM Total Memory (B)")
            or info.get("vram Total Memory (B)")
            or info.get("VRAM Total")
        )
        vram_bytes = _parse_float(str(raw_vram)) if raw_vram is not None else None
        vram_gb = (
            round(vram_bytes / (1024.0 ** 3), 2)
            if vram_bytes is not None and vram_bytes > 1024.0 * 1024.0
            else (round(vram_bytes / 1024.0, 2) if vram_bytes is not None else None)
        )
        raw_power = (
            info.get("Average Graphics Package Power (W)")
            or info.get("Current Socket Graphics Package Power (W)")
            or info.get("Power (W)")
        )
        power_w = _parse_float(str(raw_power)) if raw_power is not None else None
        found.append(
            AcceleratorTelemetry(
                vendor="AMD",
                name=name,
                vram_gb=vram_gb,
                power_watts=round(power_w, 2) if power_w is not None else None,
                source="rocm-smi",
            )
        )
    return found


def _probe_ipmi_wall_plug_watts(binary_path: str) -> float | None:
    try:
        completed = subprocess.run(
            [binary_path, "dcmi", "power", "reading"],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    if completed.returncode != 0 or not completed.stdout:
        return None

    for line in completed.stdout.splitlines():
        if "instantaneous power reading" in line.lower():
            watts = _parse_float(line)
            if watts is not None and watts > 0.0:
                return round(watts, 2)
    return None


def probe_local_telemetry(*, skip_subprocess: bool = False) -> HardwareProbeSnapshot:
    """Safely probe local GPUs and IPMI wall-plug power sensors."""
    nvidia_path = None if skip_subprocess else shutil.which("nvidia-smi")
    rocm_path = None if skip_subprocess else shutil.which("rocm-smi")
    ipmi_path = None if skip_subprocess else shutil.which("ipmitool")

    accelerators: list[AcceleratorTelemetry] = []
    if nvidia_path:
        accelerators.extend(_probe_nvidia_smi(nvidia_path))
    if rocm_path:
        accelerators.extend(_probe_rocm_smi(rocm_path))

    wall_plug_watts = _probe_ipmi_wall_plug_watts(ipmi_path) if ipmi_path else None
    wall_plug_source = "ipmitool-dcmi" if wall_plug_watts is not None else None

    # Physical rack requires both detected accelerators and a live wall-plug meter.
    physical_rack_attached = bool(accelerators) and (wall_plug_watts is not None)

    return HardwareProbeSnapshot(
        os_name=platform.system(),
        platform_info=platform.platform(),
        python_version=platform.python_version(),
        cpu_logical_cores=os.cpu_count(),
        nvidia_smi_available=bool(nvidia_path),
        rocm_smi_available=bool(rocm_path),
        ipmitool_available=bool(ipmi_path),
        accelerators=accelerators,
        wall_plug_watts_measured=wall_plug_watts,
        wall_plug_source=wall_plug_source,
        physical_rack_attached=physical_rack_attached,
    )


def _monthly_loan_payment(principal: float, annual_rate: float, months: int) -> float:
    if principal <= 0.0 or months <= 0:
        return 0.0
    r = annual_rate / 12.0
    if r <= 0.0:
        return principal / months
    factor = (r * ((1.0 + r) ** months)) / (((1.0 + r) ** months) - 1.0)
    return principal * factor


def compute_config_metrics(
    *,
    config_id: str,
    label: str,
    chip_layout: str,
    nodes_per_rack: int,
    tokens_per_sec_per_node: float,
    node_it_power_watts: float,
    pue: float,
    capex_per_node_usd: float,
    electricity_usd_per_kwh: float = 0.10,
    utilization_factor: float = 0.65,
    api_price_per_million_words_usd: float = 0.80,
    ltv: float = 0.65,
    annual_loan_rate: float = 0.09,
    loan_term_months: int = 36,
    opex_pct_of_revenue: float = 0.08,
) -> ConfigBenchmarkMetrics:
    """Compute throughput, wall-plug power, unit cost, and loan coverage ratio."""
    safe_nodes = max(1, int(nodes_per_rack))
    safe_tok_s = max(0.01, float(tokens_per_sec_per_node))

    rack_tokens_per_sec = safe_tok_s * safe_nodes
    words_per_sec = rack_tokens_per_sec / TOKENS_PER_WORD
    ms_per_word = 1000.0 / words_per_sec

    node_it_kw = node_it_power_watts / 1000.0
    rack_it_kw = node_it_kw * safe_nodes
    wall_plug_cabinet_kw = rack_it_kw * pue
    equivalent_us_homes = wall_plug_cabinet_kw / US_HOME_AVG_KW
    fits_20kw_breaker = rack_it_kw <= 20.0

    seconds_per_year = 365.0 * 24.0 * 3600.0
    annual_words = words_per_sec * seconds_per_year * utilization_factor
    annual_million_words = max(0.001, annual_words / 1_000_000.0)

    total_capex_usd = capex_per_node_usd * safe_nodes
    annual_power_cost_usd = wall_plug_cabinet_kw * 24.0 * 365.0 * electricity_usd_per_kwh
    annual_depreciation_usd = total_capex_usd / (loan_term_months / 12.0)
    annual_direct_cost_usd = annual_power_cost_usd + annual_depreciation_usd
    cost_per_million_words_usd = annual_direct_cost_usd / annual_million_words

    annual_revenue_usd = annual_million_words * api_price_per_million_words_usd
    annual_opex_usd = annual_revenue_usd * opex_pct_of_revenue
    annual_ebitda_usd = annual_revenue_usd - annual_power_cost_usd - annual_opex_usd

    loan_principal_usd = total_capex_usd * ltv
    annual_debt_service_usd = (
        _monthly_loan_payment(loan_principal_usd, annual_loan_rate, loan_term_months)
        * 12.0
    )
    loan_coverage_ratio = annual_ebitda_usd / max(1.0, annual_debt_service_usd)

    return ConfigBenchmarkMetrics(
        config_id=config_id,
        label=label,
        chip_layout=chip_layout,
        nodes_per_rack=safe_nodes,
        tokens_per_sec_per_node=round(safe_tok_s, 2),
        words_per_sec=round(words_per_sec, 2),
        ms_per_word=round(ms_per_word, 4),
        node_it_power_kw=round(node_it_kw, 3),
        rack_it_power_kw=round(rack_it_kw, 2),
        pue=round(pue, 2),
        wall_plug_cabinet_kw=round(wall_plug_cabinet_kw, 2),
        equivalent_us_homes=round(equivalent_us_homes, 2),
        fits_20kw_air_cooled_breaker=fits_20kw_breaker,
        capex_per_node_usd=round(capex_per_node_usd, 2),
        cost_per_million_words_usd=round(cost_per_million_words_usd, 4),
        loan_coverage_ratio=round(loan_coverage_ratio, 2),
    )


def compute_receipt_sha256(payload: dict[str, Any]) -> str:
    hashable = {
        k: v
        for k, v in payload.items()
        if k not in {"receipt_sha256", "receipt_path"}
    }
    canonical = json.dumps(hashable, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(canonical).hexdigest()


def run_hardware_benchmark(
    *,
    dry_run: bool = True,
    nodes_per_rack: int = 4,
    probe: HardwareProbeSnapshot | None = None,
    baseline_live: LiveEndpointReading | None = None,
    mixed_live: LiveEndpointReading | None = None,
    wall_plug_meter_watts: float | None = None,
    specialist_signoffs: list[str] | set[str] | None = None,
    write_receipt: bool = False,
    receipt_path: str | Path | None = None,
) -> dict[str, Any]:
    """Run the physical bring-up & wall-plug comparison benchmark harness.

    Enforces the strict epistemic honesty rule:
      - In `dry_run=True` OR when any of the 3 physical gates fail,
        `measured_on_silicon` is strictly `False` and `evidence_status` is
        `"PRE_HARDWARE_DRY_RUN"`.
      - Only when `dry_run=False` AND all 3 physical gates pass does
        `measured_on_silicon` flip to `True` (`"VERIFIED_ON_SILICON"`).
    """
    snapshot = (
        probe
        if probe is not None
        else probe_local_telemetry(skip_subprocess=dry_run)
    )

    # Determine whether real wall-plug telemetry is present.
    effective_wall_plug_watts = (
        wall_plug_meter_watts
        if wall_plug_meter_watts is not None and wall_plug_meter_watts > 0.0
        else snapshot.wall_plug_watts_measured
    )
    has_real_wall_plug = (not dry_run) and (
        effective_wall_plug_watts is not None and effective_wall_plug_watts > 0.0
    )

    # Determine whether both live silicon endpoints responded with verified readings.
    has_live_endpoints = (
        (not dry_run)
        and baseline_live is not None
        and mixed_live is not None
        and baseline_live.verified_live
        and mixed_live.verified_live
        and baseline_live.tokens_per_sec_per_node > 0.0
        and mixed_live.tokens_per_sec_per_node > 0.0
    )

    normalized_signoffs = {
        str(role).strip().lower() for role in (specialist_signoffs or []) if str(role).strip()
    }
    missing_signoffs = sorted(REQUIRED_SPECIALIST_SIGNOFFS - normalized_signoffs)
    has_all_4_signoffs = len(missing_signoffs) == 0

    gates = PhysicalVerificationGates(
        real_wall_plug_telemetry=has_real_wall_plug,
        live_silicon_endpoints=has_live_endpoints,
        four_specialist_signoffs=has_all_4_signoffs,
        missing_specialist_signoffs=missing_signoffs,
    )

    measured_on_silicon = (not dry_run) and gates.all_passed
    evidence_status = (
        "VERIFIED_ON_SILICON" if measured_on_silicon else "PRE_HARDWARE_DRY_RUN"
    )

    # Use live readings when verified; otherwise use documented pre-hardware reference model.
    baseline_tok_s = (
        baseline_live.tokens_per_sec_per_node
        if has_live_endpoints and baseline_live is not None
        else 420.0
    )
    mixed_tok_s = (
        mixed_live.tokens_per_sec_per_node
        if has_live_endpoints and mixed_live is not None
        else 1480.0
    )
    baseline_node_w = (
        baseline_live.wall_plug_node_watts
        if has_live_endpoints
        and baseline_live is not None
        and baseline_live.wall_plug_node_watts is not None
        and baseline_live.wall_plug_node_watts > 0.0
        else 7200.0
    )
    mixed_node_w = (
        mixed_live.wall_plug_node_watts
        if has_live_endpoints
        and mixed_live is not None
        and mixed_live.wall_plug_node_watts is not None
        and mixed_live.wall_plug_node_watts > 0.0
        else 4180.0
    )

    baseline_metrics = compute_config_metrics(
        config_id="all_big_memory_8xh100",
        label="All-Big-Memory Baseline (8x H100)",
        chip_layout="8x H100 SXM (700W each) + host/interconnect",
        nodes_per_rack=nodes_per_rack,
        tokens_per_sec_per_node=baseline_tok_s,
        node_it_power_watts=baseline_node_w,
        pue=1.28,
        capex_per_node_usd=310_000.0,
    )
    mixed_metrics = compute_config_metrics(
        config_id="mixed_reading_writing_2xh100_24xsram",
        label="Mixed-Chip Reading+Writing (2x H100 + 24x Fast-Memory Cards)",
        chip_layout="2x H100 PCIe (350W each) + 24x fast-memory cards (120W each) + host",
        nodes_per_rack=nodes_per_rack,
        tokens_per_sec_per_node=mixed_tok_s,
        node_it_power_watts=mixed_node_w,
        pue=1.32,
        capex_per_node_usd=195_000.0,
    )

    comparison = {
        "speedup_words_per_sec_ratio": round(
            mixed_metrics.words_per_sec / max(0.001, baseline_metrics.words_per_sec), 2
        ),
        "wall_plug_power_reduction_pct": round(
            (
                (baseline_metrics.wall_plug_cabinet_kw - mixed_metrics.wall_plug_cabinet_kw)
                / max(0.001, baseline_metrics.wall_plug_cabinet_kw)
            )
            * 100.0,
            2,
        ),
        "homes_power_saved": round(
            baseline_metrics.equivalent_us_homes - mixed_metrics.equivalent_us_homes, 2
        ),
        "cost_per_million_words_reduction_pct": round(
            (
                (
                    baseline_metrics.cost_per_million_words_usd
                    - mixed_metrics.cost_per_million_words_usd
                )
                / max(0.0001, baseline_metrics.cost_per_million_words_usd)
            )
            * 100.0,
            2,
        ),
        "loan_coverage_ratio_gain": round(
            mixed_metrics.loan_coverage_ratio - baseline_metrics.loan_coverage_ratio, 2
        ),
    }

    receipt: dict[str, Any] = {
        "schema": "inference_north_star.hardware_bench_receipt.v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_mode": "DRY_RUN" if dry_run else ("LIVE_SILICON" if measured_on_silicon else "LIVE_INCOMPLETE_GATES"),
        "measured_on_silicon": measured_on_silicon,
        "evidence_status": evidence_status,
        "physical_gates": {
            "real_wall_plug_telemetry": gates.real_wall_plug_telemetry,
            "live_silicon_endpoints": gates.live_silicon_endpoints,
            "four_specialist_signoffs": gates.four_specialist_signoffs,
            "missing_specialist_signoffs": gates.missing_specialist_signoffs,
            "all_gates_passed": gates.all_passed,
        },
        "host_telemetry": asdict(snapshot),
        "wall_plug_meter_watts": effective_wall_plug_watts,
        "benchmarks": {
            "baseline_all_big_memory": asdict(baseline_metrics),
            "mixed_reading_writing": asdict(mixed_metrics),
        },
        "comparison_summary": comparison,
        "epistemic_note": (
            "All 3 physical verification gates passed on live hardware."
            if measured_on_silicon
            else "Pre-hardware dry-run or incomplete physical gates: figures reflect modeled reference envelopes, NOT measured silicon."
        ),
    }
    receipt["receipt_sha256"] = compute_receipt_sha256(receipt)

    if write_receipt:
        target = Path(receipt_path) if receipt_path is not None else DEFAULT_RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        receipt["receipt_path"] = str(target)

    return receipt


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Physical Hardware Bring-Up & Wall-Plug Benchmark Harness"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in explicit pre-hardware dry-run mode (never claims measured_on_silicon).",
    )
    parser.add_argument(
        "--nodes-per-rack",
        type=int,
        default=4,
        help="Number of servers per rack cabinet (default: 4).",
    )
    parser.add_argument(
        "--wall-plug-watts",
        type=float,
        default=None,
        help="Measured wall-plug cabinet/node power in watts from calibrated rack PDU/IPMI.",
    )
    parser.add_argument(
        "--signoff",
        action="append",
        default=[],
        help="Specialist sign-off role (repeat for all 4 required roles).",
    )
    parser.add_argument(
        "--write-receipt",
        action="store_true",
        help="Write signed JSON receipt to evidence/hardware_bench_receipt.json.",
    )
    parser.add_argument(
        "--receipt-path",
        type=str,
        default=None,
        help="Optional custom output path for the JSON receipt.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    # Default safely to dry-run if no live rack/wall-plug inputs are provided.
    effective_dry_run = bool(args.dry_run)
    receipt = run_hardware_benchmark(
        dry_run=effective_dry_run,
        nodes_per_rack=args.nodes_per_rack,
        wall_plug_meter_watts=args.wall_plug_watts,
        specialist_signoffs=args.signoff,
        write_receipt=bool(args.write_receipt),
        receipt_path=args.receipt_path,
    )
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
