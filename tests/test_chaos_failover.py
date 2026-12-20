"""End-to-end tests for Chaos Engineering & Disaggregated Hardware Fault-Failover."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from chaos_failover import VALID_FAULTS, run_chaos_drill
from mcp_server import handle_mcp_request
from server import NorthStarHandler


@pytest.mark.parametrize("fault", list(VALID_FAULTS))
def test_all_three_chaos_drills_preserve_sovereignty_and_sign_receipt(fault: str) -> None:
    r = run_chaos_drill(fault=fault, write_receipt=(fault == "sram_card_drop"))
    assert r["service_resilience_passed"] is True
    assert r["sovereignty_preserved"] is True
    assert r["air_gapped_leaks"] == 0
    assert r["mttr_ms"] < 600.0
    assert len(r["chaos_sha256"]) == 64
    assert r["epistemic_boundary"]["measured_on_silicon"] is False

    if fault == "sram_card_drop":
        p = Path(r["receipt_path"])
        assert p.exists()
        assert json.loads(p.read_text(encoding="utf-8"))["chaos_sha256"] == r["chaos_sha256"]
    elif fault == "interconnect_partition":
        assert "FAIL_CLOSED" in r["air_gapped_recovery_action"]


def test_http_chaos_endpoint_and_12th_mcp_tool() -> None:
    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 606,
            "method": "tools/call",
            "params": {"name": "north_star_run_chaos", "arguments": {"fault": "h100_ecc_fault"}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["air_gapped_leaks"] == 0
    assert sc["global_recovery_action"] == "CLOUD_SPILLOVER_ACTIVATED_BY_ROUTER_XRAY"

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/chaos",
            data=json.dumps({"fault": "interconnect_partition", "write_receipt": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["air_gapped_leaks"] == 0
            assert "FAIL_CLOSED" in data["air_gapped_recovery_action"]
    finally:
        httpd.shutdown()
        httpd.server_close()
