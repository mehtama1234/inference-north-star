"""End-to-end integration tests for Inference North Star cross-repo bridge."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from bridge_engine import get_ecosystem_health, run_unified_simulation
from server import NorthStarHandler


def test_ecosystem_health_connects_all_three_repos() -> None:
    health = get_ecosystem_health()
    assert health["status"] == "ok"
    repos = health["repos"]
    assert repos["inferlens_bench"]["connected"] is True
    assert repos["llm_router_xray"]["connected"] is True
    guide = repos["ai_hardware_analysis"]
    assert guide["connected"] is True
    assert guide["pack_count"] >= 52
    assert guide["grand_total_signed_runs"] >= 18201
    # Honesty invariant: drawing-set is pre-silicon simulation until taped out
    assert guide["checked_in_simulation"] is True
    assert guide["measured_on_silicon"] is False


def test_afd_120b_beats_monolithic_8x_h100_at_batch_1() -> None:
    res = run_unified_simulation(
        model_params_b=120.0,
        context_k=1,
        batch_size=1,
        roofline_pct=97.0,
    )
    assert res["conflict"]["active"] is False
    assert res["metrics"]["speedup_vs_8xh100"] >= 1.8
    assert res["metrics"]["fits_in_hbm"] is True
    gate = res["live_repo_evidence"]["kernel_verification_gate"]
    assert gate["numerical_gate_passed"] is True


def test_kv_spillover_triggers_global_but_preserves_air_gapped_invariant() -> None:
    res = run_unified_simulation(
        model_params_b=120.0,
        context_k=128,
        batch_size=32,
        roofline_pct=97.0,
        failure_mode="kv",
    )
    assert res["conflict"]["active"] is True
    spill = res["live_repo_evidence"]["llm_router_xray_spillover"]
    assert spill["global_spillover_triggered"] is True
    # Hard sovereignty invariant from llm-router-xray
    assert spill["air_gapped_spillover_triggered"] is False


def test_unverified_kernel_drift_enforces_rollback() -> None:
    res = run_unified_simulation(
        model_params_b=120.0,
        context_k=4,
        batch_size=4,
        roofline_pct=98.0,
        failure_mode="drift",
    )
    assert res["conflict"]["active"] is True
    gate = res["live_repo_evidence"]["kernel_verification_gate"]
    assert gate["numerical_gate_passed"] is False
    assert "ROLLBACK" in gate["action"]


def test_live_http_server_health_and_simulate() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
            assert resp.status == 200
            health = json.loads(resp.read().decode("utf-8"))
            assert health["repos"]["ai_hardware_analysis"]["connected"] is True

        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/simulate",
            data=json.dumps({"model_params_b": 120, "context_k": 4, "batch_size": 4, "roofline_pct": 97}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=5) as resp:
            assert resp.status == 200
            sim = json.loads(resp.read().decode("utf-8"))
            assert sim["metrics"]["afd_decode_tok_s"] > 0
            assert sim["live_repo_evidence"]["drawing_set_ledger"]["pack_count"] >= 52
    finally:
        httpd.shutdown()
        httpd.server_close()
