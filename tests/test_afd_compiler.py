"""End-to-end tests for the Autonomous AFD Layer-Partitioning & Kernel Verification Compiler."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from afd_compiler import TARGET_PRESETS, compile_and_verify
from server import NorthStarHandler


@pytest.mark.parametrize("preset_key", list(TARGET_PRESETS.keys()))
def test_compile_and_verify_passes_for_all_target_presets(preset_key: str) -> None:
    receipt = compile_and_verify(
        preset_key=preset_key,
        batch_size=4,
        inject_drift=False,
        write_receipt=False,
    )
    nv = receipt["numerical_verification"]
    assert nv["numerical_gate_passed"] is True
    assert nv["cosine_similarity"] >= 0.995
    assert nv["max_abs_error"] <= 0.015
    assert nv["action"] == "PROMOTED_TO_FABRIC"
    assert len(receipt["receipt_sha256"]) == 64
    assert receipt["epistemic_boundary"]["checked_in_simulation"] is True
    assert receipt["epistemic_boundary"]["measured_on_silicon"] is False
    assert receipt["epistemic_boundary"]["sense_to_silicon_packs"] >= 52
    assert len(receipt["synthesis_trace"]) == 5
    assert receipt["synthesis_trace"][-1]["gate_status"] == "PASS"


def test_adversarial_drift_is_mathematically_caught_and_rolled_back() -> None:
    receipt = compile_and_verify(
        preset_key="kimi-k3-mla",
        batch_size=4,
        inject_drift=True,
        write_receipt=False,
    )
    nv = receipt["numerical_verification"]
    assert nv["numerical_gate_passed"] is False
    assert nv["max_abs_error"] > 0.015
    assert nv["action"] == "ROLLBACK_ENFORCED_NUMERICAL_DRIFT"
    assert receipt["synthesis_trace"][-1]["gate_status"] == "ROLLBACK"


def test_signed_receipt_written_to_evidence_dir() -> None:
    receipt = compile_and_verify(
        preset_key="kimi-k3-mla",
        batch_size=4,
        inject_drift=False,
        write_receipt=True,
    )
    path = Path(receipt["receipt_path"])
    assert path.exists()
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    assert on_disk["receipt_sha256"] == receipt["receipt_sha256"]


def test_live_http_compile_endpoint() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/compile",
            data=json.dumps({"preset_key": "s2s-32b-chiplet", "batch_size": 4, "inject_drift": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["preset_key"] == "s2s-32b-chiplet"
            assert data["numerical_verification"]["numerical_gate_passed"] is True
            assert len(data["receipt_sha256"]) == 64
    finally:
        httpd.shutdown()
        httpd.server_close()
