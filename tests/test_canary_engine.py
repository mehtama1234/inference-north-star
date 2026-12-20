"""End-to-end tests for Automated Canary Rollout & Shadow A/B Kernel Promotion Engine."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from canary_engine import run_canary_rollout
from mcp_server import handle_mcp_request
from server import NorthStarHandler


def test_clean_canary_promotes_through_all_three_stages() -> None:
    r = run_canary_rollout(preset_key="kimi-k3-mla", inject_drift=False, write_receipt=True)
    assert r["final_decision"] == "PROMOTED_TO_100_PCT"
    assert r["stages_completed"] == 3
    assert [s["traffic_pct"] for s in r["stages"]] == [5, 25, 100]
    assert all(s["stage_status"] == "PASS" for s in r["stages"])
    assert r["stages"][-1]["speedup_pct"] > 0
    assert len(r["canary_sha256"]) == 64
    assert r["epistemic_boundary"]["measured_on_silicon"] is False

    p = Path(r["receipt_path"])
    assert p.exists()
    on_disk = json.loads(p.read_text(encoding="utf-8"))
    assert on_disk["canary_sha256"] == r["canary_sha256"]


def test_drifted_canary_aborts_immediately_at_5_pct() -> None:
    r = run_canary_rollout(preset_key="kimi-k3-mla", inject_drift=True, write_receipt=False)
    assert r["final_decision"] == "ABORTED_AND_ROLLED_BACK_AT_5_PCT"
    assert r["aborted_at_pct"] == 5
    assert r["stages_completed"] == 1
    assert r["stages"][0]["gates"]["numerical_equivalence"] is False
    assert r["stages"][0]["stage_status"] == "ABORT_ROLLBACK"


def test_http_canary_endpoint_and_9th_mcp_tool() -> None:
    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 303,
            "method": "tools/call",
            "params": {"name": "north_star_run_canary", "arguments": {"preset_key": "gpt-oss-120b", "inject_drift": False}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["final_decision"] == "PROMOTED_TO_100_PCT"

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/canary",
            data=json.dumps({"preset_key": "kimi-k3-mla", "inject_drift": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["final_decision"] == "ABORTED_AND_ROLLED_BACK_AT_5_PCT"
    finally:
        httpd.shutdown()
        httpd.server_close()
