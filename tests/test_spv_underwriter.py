"""End-to-end tests for GPU-SPV Private Credit & Mixed-Silicon CapEx Underwriting."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from mcp_server import handle_mcp_request
from server import NorthStarHandler
from spv_underwriter import underwrite_spv_facility


def test_spv_underwriting_dscr_superiority_and_stress_test() -> None:
    u = underwrite_spv_facility(nodes=32, ltv=0.65, annual_coupon=0.09, write_receipt=True)
    b_m = u["base_case"]["monolithic_8xh100"]
    b_a = u["base_case"]["heterogeneous_afd"]
    s_m = u["price_compression_stress_test"]["monolithic_8xh100"]
    s_a = u["price_compression_stress_test"]["heterogeneous_afd"]

    assert u["base_case"]["capex_saved_usd"] == 32 * (310_000.0 - 195_000.0)
    assert b_a["dscr"] > b_m["dscr"]
    assert b_a["covenant_status"] == "PASS"
    assert b_a["three_year_equity_moic"] > b_m["three_year_equity_moic"]
    # Under -50% API price compression, AFD still outperforms Monolithic on DSCR
    assert s_a["dscr"] > s_m["dscr"]
    assert len(u["underwriting_sha256"]) == 64
    assert u["epistemic_boundary"]["measured_on_silicon"] is False

    p = Path(u["receipt_path"])
    assert p.exists()
    on_disk = json.loads(p.read_text(encoding="utf-8"))
    assert on_disk["underwriting_sha256"] == u["underwriting_sha256"]


def test_http_spv_endpoint_and_mcp_tool() -> None:
    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 99,
            "method": "tools/call",
            "params": {"name": "north_star_underwrite_spv", "arguments": {"nodes": 16}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["facility_terms"]["nodes"] == 16
    assert sc["base_case"]["dscr_advantage_x"] > 0

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/spv",
            data=json.dumps({"nodes": 32, "ltv": 0.65, "stress_price_cut_pct": 0.50}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["base_case"]["capex_saved_usd"] == 3_680_000.0
    finally:
        httpd.shutdown()
        httpd.server_close()
