"""Pytest suite for hardware_probe.py."""

from __future__ import annotations

import json
import os
import platform
import subprocess
from pathlib import Path
from typing import Any

import pytest

import hardware_probe


def test_real_host_probe_execution() -> None:
    """Real host probe runs cleanly with stdlib telemetry and epistemic flags."""
    result = hardware_probe.probe_host_hardware(write_receipt=False)

    assert result["os"] == platform.system()
    assert result["platform"] == platform.platform()
    assert result["python_version"] == platform.python_version()
    assert result["cpu_logical_cores"] == os.cpu_count()
    assert isinstance(result["accelerators"], list)
    assert result["recommended_mode"] in {
        "LOCAL_GPU_VLLM",
        "CPU_BITNET_OR_REMOTE_AFD_GATEWAY",
    }
    assert result["recommended_preset"] in {
        "gpt-oss-120b",
        "gpt-oss-20b",
        "guide-32b-chiplet",
    }
    assert result["epistemic_boundary"] == {
        "host_probe_measured": True,
        "measured_on_custom_asic": False,
    }
    assert isinstance(result["probe_sha256"], str)
    assert len(result["probe_sha256"]) == 64
    assert hardware_probe.compute_probe_sha256(result) == result["probe_sha256"]


def test_graceful_behavior_when_smi_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    """When nvidia-smi and rocm-smi are absent, return empty accelerators cleanly."""
    monkeypatch.setattr(hardware_probe.shutil, "which", lambda _cmd: None)

    result = hardware_probe.probe_host_hardware(write_receipt=False)

    assert result["accelerators"] == []
    assert result["total_vram_gb"] == 0.0
    assert result["probe_tools"] == {"nvidia_smi": False, "rocm_smi": False}
    assert result["recommended_mode"] == "CPU_BITNET_OR_REMOTE_AFD_GATEWAY"
    assert result["recommended_preset"] == "gpt-oss-20b"
    assert result["epistemic_boundary"] == {
        "host_probe_measured": True,
        "measured_on_custom_asic": False,
    }


def test_graceful_behavior_on_nvidia_smi_timeout_and_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Timeout or non-zero exit from nvidia-smi must not crash the probe."""
    monkeypatch.setattr(
        hardware_probe.shutil,
        "which",
        lambda cmd: "/usr/bin/nvidia-smi" if cmd == "nvidia-smi" else None,
    )

    def _raise_timeout(*_args: Any, **_kwargs: Any) -> Any:
        raise subprocess.TimeoutExpired(cmd="nvidia-smi", timeout=3.0)

    monkeypatch.setattr(hardware_probe.subprocess, "run", _raise_timeout)
    timeout_result = hardware_probe.probe_host_hardware(write_receipt=False)
    assert timeout_result["accelerators"] == []
    assert timeout_result["recommended_mode"] == "CPU_BITNET_OR_REMOTE_AFD_GATEWAY"

    def _return_error(*_args: Any, **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=["nvidia-smi"],
            returncode=1,
            stdout="",
            stderr="NVIDIA-SMI has failed",
        )

    monkeypatch.setattr(hardware_probe.subprocess, "run", _return_error)
    error_result = hardware_probe.probe_host_hardware(write_receipt=False)
    assert error_result["accelerators"] == []
    assert error_result["recommended_mode"] == "CPU_BITNET_OR_REMOTE_AFD_GATEWAY"


@pytest.mark.parametrize(
    ("stdout", "expected_count", "expected_vram_gb", "expected_preset"),
    [
        ("NVIDIA L4, 16384\n", 1, 16.0, "gpt-oss-20b"),
        ("NVIDIA GeForce RTX 4090, 24576\n", 1, 24.0, "guide-32b-chiplet"),
        (
            "NVIDIA H100 80GB HBM3, 81920\nNVIDIA H100 80GB HBM3, 81920\n",
            2,
            160.0,
            "gpt-oss-120b",
        ),
    ],
)
def test_simulated_nvidia_smi_output_parsing(
    monkeypatch: pytest.MonkeyPatch,
    stdout: str,
    expected_count: int,
    expected_vram_gb: float,
    expected_preset: str,
) -> None:
    """Simulated nvidia-smi CSV output is parsed with timeout=3 and correct presets."""
    monkeypatch.setattr(
        hardware_probe.shutil,
        "which",
        lambda cmd: "/usr/bin/nvidia-smi" if cmd == "nvidia-smi" else None,
    )

    captured_kwargs: dict[str, Any] = {}

    def _fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        captured_kwargs.update(kwargs)
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=0,
            stdout=stdout,
            stderr="",
        )

    monkeypatch.setattr(hardware_probe.subprocess, "run", _fake_run)

    result = hardware_probe.probe_host_hardware(write_receipt=False)

    assert captured_kwargs.get("timeout") == 3.0
    assert len(result["accelerators"]) == expected_count
    assert all(acc["vendor"] == "NVIDIA" for acc in result["accelerators"])
    assert all(acc["source"] == "nvidia-smi" for acc in result["accelerators"])
    assert result["total_vram_gb"] == expected_vram_gb
    assert result["recommended_mode"] == "LOCAL_GPU_VLLM"
    assert result["recommended_preset"] == expected_preset
    assert hardware_probe.compute_probe_sha256(result) == result["probe_sha256"]


def test_simulated_rocm_smi_json_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulated rocm-smi JSON output is parsed cleanly into AMD accelerators."""
    monkeypatch.setattr(
        hardware_probe.shutil,
        "which",
        lambda cmd: "/opt/rocm/bin/rocm-smi" if cmd == "rocm-smi" else None,
    )

    rocm_payload = {
        "card0": {
            "Card Series": "AMD Instinct MI300X",
            "VRAM Total Memory (B)": str(192 * 1024 * 1024 * 1024),
        }
    }

    def _fake_run(cmd: list[str], **_kwargs: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=0,
            stdout=json.dumps(rocm_payload),
            stderr="",
        )

    monkeypatch.setattr(hardware_probe.subprocess, "run", _fake_run)

    result = hardware_probe.probe_host_hardware(write_receipt=False)

    assert len(result["accelerators"]) == 1
    assert result["accelerators"][0]["vendor"] == "AMD"
    assert result["accelerators"][0]["name"] == "AMD Instinct MI300X"
    assert result["accelerators"][0]["vram_gb"] == 192.0
    assert result["recommended_mode"] == "LOCAL_GPU_VLLM"
    assert result["recommended_preset"] == "gpt-oss-120b"


def test_sha256_receipt_persistence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """write_receipt=True persists JSON to evidence/host_hardware_probe.json with valid SHA-256."""
    receipt_file = tmp_path / "evidence" / "host_hardware_probe.json"
    monkeypatch.setattr(hardware_probe, "DEFAULT_RECEIPT_PATH", receipt_file)
    monkeypatch.setattr(hardware_probe.shutil, "which", lambda _cmd: None)

    result = hardware_probe.probe_host_hardware(write_receipt=True)

    assert receipt_file.exists()
    persisted = json.loads(receipt_file.read_text(encoding="utf-8"))
    assert persisted == result
    assert persisted["epistemic_boundary"] == {
        "host_probe_measured": True,
        "measured_on_custom_asic": False,
    }
    assert hardware_probe.compute_probe_sha256(persisted) == persisted["probe_sha256"]

    tampered = dict(persisted)
    tampered["recommended_mode"] = "LOCAL_GPU_VLLM"
    assert hardware_probe.compute_probe_sha256(tampered) != persisted["probe_sha256"]
