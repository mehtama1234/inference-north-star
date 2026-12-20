"""End-to-end tests for Rack-Level Thermal, Power Envelope & PUE Feasibility Auditor."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from mcp_server import handle_mcp_request
from rack_physics import audit_rack_physics
from server import NorthStarHandler


def test_rack_physics_afd_fits_20kw_air_cooled_and_survives_38c_stress() -> None:
    a = audit_rack_physics(nodes_per_rack=4, rack_breaker_kw=20.0, write_receipt=True)
    n_mono = a["nominal"]["monolithic_8xh100"]
    n_afd = a["nominal"]["heterogeneous_afd"]
    s = a["heat_wave_stress_test"]

    # AFD fits inside standard 20kW air-cooled enterprise colo rack; 8x H100 exceeds it
    assert n_afd["fits_enterprise_breaker"] is True
    assert n_afd["cooling_regime"] == "STANDARD_AIR_COOLED_20KW"
    assert n_mono["fits_enterprise_breaker"] is False
    assert n_mono["cooling_regime"] == "LIQUID_OR_RDHX_REQUIRED"

    # Tokens/Watt advantage and power OPEX savings
    assert a["nominal"]["tok_per_watt_advantage_x"] >= 3.0
    assert a["nominal"]["annual_power_opex_saved_usd"] > 0

    # 38C heat-wave stress test
    assert s["afd_remains_thermally_safe"] is True
    assert s["monolithic_triggers_throttle"] is True
    assert len(a["audit_sha256"]) == 64
    assert a["epistemic_boundary"]["measured_on_silicon"] is False

    p = Path(a["receipt_path"])
    assert p.exists()
    on_disk = json.loads(p.read_text(encoding="utf-8"))
    assert on_disk["audit_sha256"] == a["audit_sha256"]


def test_http_rack_endpoint_and_mcp_tool() -> None:
    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 101,
            "method": "tools/call",
            "params": {"name": "north_star_audit_rack", "arguments": {"nodes_per_rack": 4}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["nominal"]["heterogeneous_afd"]["fits_enterprise_breaker"] is True

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/rack",
            data=json.dumps({"nodes_per_rack": 4, "rack_breaker_kw": 20.0}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["nominal"]["tok_per_watt_advantage_x"] >= 3.0
    finally:
        httpd.shutdown()
        httpd.server_close()
