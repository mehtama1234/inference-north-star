"""End-to-end tests for OpenAI-compatible /v1/chat/completions gateway and Release Bundle CLI."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from north_star_cli import cmd_doctor, cmd_export_bundle
from server import NorthStarHandler


def test_openai_compatible_chat_completions_global_and_air_gapped() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # 1. Standard global request on GPT-OSS-120B
        req1 = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "gpt-oss-120b",
                    "messages": [{"role": "user", "content": "Explain Attention-FFN Disaggregation."}],
                    "sovereign_tier": "global",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req1, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("X-NorthStar-Kernel-Gate") == "PROMOTED_TO_FABRIC"
            assert len(resp.headers.get("X-NorthStar-Kernel-SHA256", "")) == 64
            data = json.loads(resp.read().decode("utf-8"))
            assert data["object"] == "chat.completion"
            assert data["usage"]["total_tokens"] > 0
            assert data["north_star_telemetry"]["kernel_gate_passed"] is True
            assert data["north_star_telemetry"]["measured_on_silicon"] is False

        # 2. Tier-1 air-gapped request under extreme KV load — MUST NEVER spill to cloud
        req2 = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "kimi-k3-mla",
                    "messages": [{"role": "user", "content": "Regulated HIPAA clinical summary."}],
                    "sovereign_tier": "air_gapped",
                    "simulated_context_k": 128,
                    "simulated_batch_size": 32,
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req2, timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("X-NorthStar-Sovereign-Lock") == "ENFORCED_ON_PREM_NEVER_SPILL"
            data2 = json.loads(resp.read().decode("utf-8"))
            assert "LOCAL_AFD_AIR_GAPPED_PINNED" in data2["north_star_telemetry"]["placement"]
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_cli_doctor_and_master_release_bundle() -> None:
    health = cmd_doctor()
    assert health["status"] == "ok"
    assert health["repos"]["ai_hardware_analysis"]["pack_count"] >= 52

    bundle = cmd_export_bundle(write_disk=True)
    assert len(bundle["master_bundle_sha256"]) == 64
    assert len(bundle["verified_presets"]) == 4
    assert all(p["gate_passed"] is True for p in bundle["verified_presets"].values())
    assert bundle["adversarial_drift_guard"]["caught_and_rolled_back"] is True
    assert bundle["replay_underwriting_summary"]["air_gapped_spillovers"] == 0
    assert bundle["gateway_smoke_checks"]["air_gapped"]["sovereign_lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
    assert bundle["epistemic_boundary"]["measured_on_silicon"] is False

    out_path = Path(bundle["bundle_path"])
    assert out_path.exists()
    on_disk = json.loads(out_path.read_text(encoding="utf-8"))
    assert on_disk["master_bundle_sha256"] == bundle["master_bundle_sha256"]
