"""Zero-dependency Python 3.12 stdlib Real Host & Accelerator Discovery Probe."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_RECEIPT_PATH = (
    Path(__file__).resolve().parent / "evidence" / "host_hardware_probe.json"
)
PROBE_TIMEOUT_SECONDS = 3.0


def _parse_memory_mib(raw_value: str) -> float | None:
    """Parse a numeric VRAM value (in MiB, GiB, or bytes) into MiB."""
    text = raw_value.strip()
    if not text or text.lower() in {"n/a", "na", "none", "[not supported]"}:
        return None
    match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]*)", text)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).lower()
    if unit in {"gib", "gb", "g"}:
        return round(value * 1024.0, 2)
    if unit in {"b", "bytes"}:
        return round(value / (1024.0 * 1024.0), 2)
    if unit in {"kib", "kb", "k"}:
        return round(value / 1024.0, 2)
    return round(value, 2)


def _probe_nvidia_smi(binary_path: str) -> list[dict[str, Any]]:
    """Safely query NVIDIA GPUs via nvidia-smi with a strict 3-second timeout."""
    try:
        completed = subprocess.run(
            [
                binary_path,
                "--query-gpu=name,memory.total",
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

    accelerators: list[dict[str, Any]] = []
    for raw_line in completed.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = [part.strip() for part in line.split(",")]
        name = parts[0] if parts else "Unknown NVIDIA GPU"
        vram_mib = _parse_memory_mib(parts[1]) if len(parts) > 1 else None
        vram_gb = round(vram_mib / 1024.0, 2) if vram_mib is not None else None
        accelerators.append(
            {
                "vendor": "NVIDIA",
                "name": name,
                "vram_mib": vram_mib,
                "vram_gb": vram_gb,
                "source": "nvidia-smi",
            }
        )
    return accelerators


def _probe_rocm_smi(binary_path: str) -> list[dict[str, Any]]:
    """Safely query AMD ROCm GPUs via rocm-smi with a strict 3-second timeout."""
    try:
        completed = subprocess.run(
            [binary_path, "--showproductname", "--showmeminfo", "vram", "--json"],
            capture_output=True,
            text=True,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    if completed.returncode != 0 or not completed.stdout:
        return []

    accelerators: list[dict[str, Any]] = []
    try:
        parsed = json.loads(completed.stdout)
    except ValueError:
        parsed = None

    if isinstance(parsed, dict):
        for card_id, info in parsed.items():
            if not isinstance(info, dict):
                continue
            name = (
                info.get("Card series")
                or info.get("Card Series")
                or info.get("Card model")
                or info.get("Card Model")
                or str(card_id)
            )
            total_bytes_raw = (
                info.get("VRAM Total Memory (B)")
                or info.get("vram Total Memory (B)")
                or info.get("VRAM Total")
            )
            vram_mib: float | None = None
            if total_bytes_raw is not None:
                try:
                    total_bytes = float(str(total_bytes_raw).strip())
                    vram_mib = round(total_bytes / (1024.0 * 1024.0), 2)
                except ValueError:
                    vram_mib = _parse_memory_mib(str(total_bytes_raw))
            vram_gb = round(vram_mib / 1024.0, 2) if vram_mib is not None else None
            accelerators.append(
                {
                    "vendor": "AMD",
                    "name": str(name).strip(),
                    "vram_mib": vram_mib,
                    "vram_gb": vram_gb,
                    "source": "rocm-smi",
                }
            )
        return accelerators

    for raw_line in completed.stdout.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = re.search(r"GPU\[\d+\]\s*:\s*(.+)", line)
        if match:
            accelerators.append(
                {
                    "vendor": "AMD",
                    "name": match.group(1).strip(),
                    "vram_mib": None,
                    "vram_gb": None,
                    "source": "rocm-smi",
                }
            )
    return accelerators


def _select_recommendation(
    accelerators: list[dict[str, Any]],
) -> tuple[str, str, float]:
    """Select optimal runtime mode and model preset from discovered accelerators."""
    total_vram_gb = round(
        sum(
            float(acc["vram_gb"])
            for acc in accelerators
            if isinstance(acc.get("vram_gb"), (int, float))
        ),
        2,
    )
    if accelerators:
        recommended_mode = "LOCAL_GPU_VLLM"
        if total_vram_gb >= 80.0:
            recommended_preset = "gpt-oss-120b"
        elif total_vram_gb >= 24.0:
            recommended_preset = "guide-32b-chiplet"
        else:
            recommended_preset = "gpt-oss-20b"
    else:
        recommended_mode = "CPU_BITNET_OR_REMOTE_AFD_GATEWAY"
        recommended_preset = "gpt-oss-20b"

    return recommended_mode, recommended_preset, total_vram_gb


def compute_probe_sha256(payload: dict[str, Any]) -> str:
    """Compute canonical SHA-256 digest of a hardware probe payload."""
    hashable = {k: v for k, v in payload.items() if k != "probe_sha256"}
    canonical = json.dumps(hashable, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(canonical).hexdigest()


def probe_host_hardware(
    *,
    write_receipt: bool = False,
    receipt_path: str | Path | None = None,
) -> dict[str, Any]:
    """Discover real host OS/CPU telemetry and local GPU accelerators.

    Returns a deterministic, SHA-256 attested dictionary with explicit epistemic
    boundaries. When ``write_receipt=True``, persists the JSON receipt to
    ``evidence/host_hardware_probe.json`` (or ``receipt_path`` if supplied).
    """
    nvidia_smi_path = shutil.which("nvidia-smi")
    rocm_smi_path = shutil.which("rocm-smi")

    accelerators: list[dict[str, Any]] = []
    if nvidia_smi_path:
        accelerators.extend(_probe_nvidia_smi(nvidia_smi_path))
    if rocm_smi_path:
        accelerators.extend(_probe_rocm_smi(rocm_smi_path))

    recommended_mode, recommended_preset, total_vram_gb = _select_recommendation(
        accelerators
    )

    result: dict[str, Any] = {
        "os": platform.system(),
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_logical_cores": os.cpu_count(),
        "accelerators": accelerators,
        "total_vram_gb": total_vram_gb,
        "probe_tools": {
            "nvidia_smi": bool(nvidia_smi_path),
            "rocm_smi": bool(rocm_smi_path),
        },
        "recommended_mode": recommended_mode,
        "recommended_preset": recommended_preset,
        "epistemic_boundary": {
            "host_probe_measured": True,
            "measured_on_custom_asic": False,
        },
        "probed_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    result["probe_sha256"] = compute_probe_sha256(result)

    if write_receipt:
        target = Path(receipt_path) if receipt_path is not None else DEFAULT_RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    return result


if __name__ == "__main__":
    print(json.dumps(probe_host_hardware(write_receipt=True), indent=2))
