"""Verify the NorthStar-Kernel v1.0 x86 AVX2+FMA hardware-measured silicon receipt."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

RECEIPT_PATH = Path(__file__).resolve().parent.parent / "evidence" / "northstar_kernel_avx2_silicon_receipt.json"


def test_northstar_kernel_avx2_receipt_integrity() -> None:
    assert RECEIPT_PATH.exists(), f"Missing silicon receipt at {RECEIPT_PATH}"
    data = json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))

    # 1. Verify tamper-evident canonical SHA-256 hash
    claimed_sha = data["receipt_sha256"]
    payload = {k: v for k, v in data.items() if k != "receipt_sha256"}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    actual_sha = hashlib.sha256(canonical).hexdigest()
    assert actual_sha == claimed_sha, f"Receipt hash mismatch: {actual_sha} != {claimed_sha}"

    # 2. Verify honest epistemic boundaries (CPU AVX2 measured; GPU still false)
    vs = data["verification_status"]
    assert vs["measured_on_silicon"] is True
    assert vs["silicon_class"] == "x86_64_avx2_fma_4core_cpu"
    assert vs["gpu_measured"] is False
    assert vs["oracle_integrity_verified"] is True
    assert vs["all_shapes_beat_openblas_fp32"] is True

    # 3. Verify end-to-end Llama-3-3B layer speedups vs OpenBLAS FP32
    scenarios = {s["scenario"]: s for s in data["end_to_end_llama3_3b_layer_4t"]}
    assert scenarios["decode_m1_kv1024"]["speedup_q8_vs_fp32"] >= 8.0
    assert scenarios["prefill_m32_kv32"]["speedup_q4_vs_fp32"] >= 2.0
    assert scenarios["prefill_m64_kv64"]["speedup_q4_vs_fp32"] >= 1.5
