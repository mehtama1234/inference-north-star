"""Tests for Deliverable 1: hardware_bench_harness.py."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from hardware_bench_harness import (  # noqa: E402
    AcceleratorTelemetry,
    HardwareProbeSnapshot,
    LiveEndpointReading,
    REQUIRED_SPECIALIST_SIGNOFFS,
    compute_receipt_sha256,
    probe_local_telemetry,
    run_hardware_benchmark,
)


def _fake_probe(*, with_wall_plug: bool = False) -> HardwareProbeSnapshot:
    return HardwareProbeSnapshot(
        os_name="Linux",
        platform_info="Linux-6.8-x86_64",
        python_version="3.12.0",
        cpu_logical_cores=64,
        nvidia_smi_available=True,
        rocm_smi_available=False,
        ipmitool_available=with_wall_plug,
        accelerators=[
            AcceleratorTelemetry(
                vendor="NVIDIA",
                name="NVIDIA H100 PCIe",
                vram_gb=80.0,
                power_watts=310.0,
                source="nvidia-smi",
            )
        ],
        wall_plug_watts_measured=4180.0 if with_wall_plug else None,
        wall_plug_source="ipmitool-dcmi" if with_wall_plug else None,
        physical_rack_attached=with_wall_plug,
    )


def test_dry_run_enforces_pre_hardware_status_and_metrics() -> None:
    receipt = run_hardware_benchmark(dry_run=True, write_receipt=False)

    assert receipt["measured_on_silicon"] is False
    assert receipt["evidence_status"] == "PRE_HARDWARE_DRY_RUN"
    assert receipt["physical_gates"]["all_gates_passed"] is False

    base = receipt["benchmarks"]["baseline_all_big_memory"]
    mixed = receipt["benchmarks"]["mixed_reading_writing"]

    # Mixed Reading+Writing beats 8x H100 baseline on every core axis
    assert mixed["words_per_sec"] > base["words_per_sec"]
    assert mixed["ms_per_word"] < base["ms_per_word"]
    assert mixed["wall_plug_cabinet_kw"] < base["wall_plug_cabinet_kw"]
    assert mixed["equivalent_us_homes"] < base["equivalent_us_homes"]
    assert mixed["cost_per_million_words_usd"] < base["cost_per_million_words_usd"]
    assert mixed["loan_coverage_ratio"] > base["loan_coverage_ratio"]
    assert mixed["loan_coverage_unit"] == "$ earned per $1 owed"
    assert mixed["fits_20kw_air_cooled_breaker"] is True
    assert base["fits_20kw_air_cooled_breaker"] is False

    # Verify U.S. homes calculation (~1.2 kW/home)
    assert mixed["equivalent_us_homes"] == pytest.approx(
        mixed["wall_plug_cabinet_kw"] / 1.2, abs=0.02
    )
    assert receipt["receipt_sha256"] == compute_receipt_sha256(receipt)


def test_epistemic_honesty_blocks_when_any_physical_gate_missing() -> None:
    live_base = LiveEndpointReading(
        endpoint_url="http://10.0.0.10:8000",
        tokens_per_sec_per_node=430.0,
        wall_plug_node_watts=7150.0,
        verified_live=True,
    )
    live_mixed = LiveEndpointReading(
        endpoint_url="http://10.0.0.11:8000",
        tokens_per_sec_per_node=1510.0,
        wall_plug_node_watts=4120.0,
        verified_live=True,
    )

    # Gate 1 missing: no wall-plug telemetry
    r_no_power = run_hardware_benchmark(
        dry_run=False,
        probe=_fake_probe(with_wall_plug=False),
        baseline_live=live_base,
        mixed_live=live_mixed,
        specialist_signoffs=list(REQUIRED_SPECIALIST_SIGNOFFS),
    )
    assert r_no_power["measured_on_silicon"] is False
    assert r_no_power["evidence_status"] == "PRE_HARDWARE_DRY_RUN"
    assert r_no_power["physical_gates"]["real_wall_plug_telemetry"] is False

    # Gate 2 missing: no live silicon endpoints
    r_no_endpoints = run_hardware_benchmark(
        dry_run=False,
        probe=_fake_probe(with_wall_plug=True),
        baseline_live=None,
        mixed_live=None,
        specialist_signoffs=list(REQUIRED_SPECIALIST_SIGNOFFS),
    )
    assert r_no_endpoints["measured_on_silicon"] is False
    assert r_no_endpoints["evidence_status"] == "PRE_HARDWARE_DRY_RUN"
    assert r_no_endpoints["physical_gates"]["live_silicon_endpoints"] is False

    # Gate 3 missing: only 3 of 4 specialist sign-offs
    three_signoffs = sorted(REQUIRED_SPECIALIST_SIGNOFFS)[:3]
    r_missing_signoff = run_hardware_benchmark(
        dry_run=False,
        probe=_fake_probe(with_wall_plug=True),
        baseline_live=live_base,
        mixed_live=live_mixed,
        specialist_signoffs=three_signoffs,
    )
    assert r_missing_signoff["measured_on_silicon"] is False
    assert r_missing_signoff["evidence_status"] == "PRE_HARDWARE_DRY_RUN"
    assert r_missing_signoff["physical_gates"]["four_specialist_signoffs"] is False
    assert len(r_missing_signoff["physical_gates"]["missing_specialist_signoffs"]) == 1

    # dry_run=True MUST block even if all 3 gates are provided
    r_dry_override = run_hardware_benchmark(
        dry_run=True,
        probe=_fake_probe(with_wall_plug=True),
        baseline_live=live_base,
        mixed_live=live_mixed,
        wall_plug_meter_watts=4120.0,
        specialist_signoffs=list(REQUIRED_SPECIALIST_SIGNOFFS),
    )
    assert r_dry_override["measured_on_silicon"] is False
    assert r_dry_override["evidence_status"] == "PRE_HARDWARE_DRY_RUN"


def test_all_three_physical_gates_flip_measured_on_silicon_true() -> None:
    live_base = LiveEndpointReading(
        endpoint_url="http://10.0.0.10:8000",
        tokens_per_sec_per_node=440.0,
        wall_plug_node_watts=7100.0,
        verified_live=True,
    )
    live_mixed = LiveEndpointReading(
        endpoint_url="http://10.0.0.11:8000",
        tokens_per_sec_per_node=1520.0,
        wall_plug_node_watts=4100.0,
        verified_live=True,
    )
    receipt = run_hardware_benchmark(
        dry_run=False,
        probe=_fake_probe(with_wall_plug=True),
        baseline_live=live_base,
        mixed_live=live_mixed,
        specialist_signoffs=list(REQUIRED_SPECIALIST_SIGNOFFS),
        write_receipt=False,
    )
    assert receipt["measured_on_silicon"] is True
    assert receipt["evidence_status"] == "VERIFIED_ON_SILICON"
    assert receipt["physical_gates"]["all_gates_passed"] is True
    assert receipt["benchmarks"]["mixed_reading_writing"]["tokens_per_sec_per_node"] == 1520.0


def test_write_receipt_creates_signed_json(tmp_path: Path) -> None:
    target = tmp_path / "evidence" / "hardware_bench_receipt.json"
    receipt = run_hardware_benchmark(
        dry_run=True,
        write_receipt=True,
        receipt_path=target,
    )
    assert target.exists()
    loaded = json.loads(target.read_text(encoding="utf-8"))
    assert loaded["measured_on_silicon"] is False
    assert loaded["evidence_status"] == "PRE_HARDWARE_DRY_RUN"
    assert loaded["receipt_sha256"] == receipt["receipt_sha256"]
    assert loaded["receipt_sha256"] == compute_receipt_sha256(loaded)


def test_probe_local_telemetry_falls_back_cleanly_without_binaries() -> None:
    with mock.patch("hardware_bench_harness.shutil.which", return_value=None):
        snap = probe_local_telemetry(skip_subprocess=False)
    assert snap.nvidia_smi_available is False
    assert snap.rocm_smi_available is False
    assert snap.ipmitool_available is False
    assert snap.accelerators == []
    assert snap.wall_plug_watts_measured is None
    assert snap.physical_rack_attached is False


def test_cli_dry_run_outputs_valid_json() -> None:
    completed = subprocess.run(
        [sys.executable, str(ROOT_DIR / "hardware_bench_harness.py"), "--dry-run"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    parsed = json.loads(completed.stdout)
    assert parsed["measured_on_silicon"] is False
    assert parsed["evidence_status"] == "PRE_HARDWARE_DRY_RUN"
