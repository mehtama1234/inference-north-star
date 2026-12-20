"""End-to-end tests for the 24-Tick Autonomous Replay & Eastlink CapEx Underwriting Engine."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from autonomous_loop import run_autonomous_replay
from server import NorthStarHandler


def test_24_tick_replay_beats_monolithic_and_holds_sovereignty() -> None:
    dossier = run_autonomous_replay(ticks=24, model_params_b=120.0, write_dossier=False)
    u = dossier["eastlink_capex_underwriting"]
    s = dossier["sla_and_sovereignty"]

    assert len(dossier["tick_trace"]) == 24
    # Hard sovereignty invariant: zero air-gapped requests ever spill off-prem
    assert s["air_gapped_spillover_events"] == 0
    assert s["sovereignty_invariant_held"] is True
    assert s["p99_ttft_afd_ms"] < s["p99_ttft_monolithic_ms"]

    # Unit economics & CapEx underwriting
    assert u["cogs_reduction_pct"] >= 35.0
    assert u["annual_cogs_savings_usd"] > 0
    assert u["afd_gross_margin_pct"] > u["monolithic_gross_margin_pct"]
    assert u["afd_capex_payback_months"] > 0
    assert len(dossier["dossier_sha256"]) == 64
    assert dossier["epistemic_boundary"]["measured_on_silicon"] is False


def test_eastlink_diligence_dossier_persisted_with_valid_sha256() -> None:
    dossier = run_autonomous_replay(ticks=24, model_params_b=120.0, write_dossier=True)
    p = Path(dossier["dossier_path"])
    assert p.exists()
    on_disk = json.loads(p.read_text(encoding="utf-8"))
    assert on_disk["dossier_sha256"] == dossier["dossier_sha256"]


def test_live_http_replay_endpoint() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/replay",
            data=json.dumps({"ticks": 24, "model_params_b": 120.0, "api_price_per_1m_usd": 0.60}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["sla_and_sovereignty"]["sovereignty_invariant_held"] is True
            assert data["eastlink_capex_underwriting"]["cogs_reduction_pct"] >= 35.0
    finally:
        httpd.shutdown()
        httpd.server_close()
