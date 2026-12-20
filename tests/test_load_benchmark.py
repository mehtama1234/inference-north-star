"""End-to-end tests for Live Concurrent Multi-Tenant Gateway Load Benchmark."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from load_benchmark import run_concurrent_load_benchmark
from mcp_server import handle_mcp_request
from server import NorthStarHandler


def test_concurrent_load_benchmark_100pct_ok_and_prometheus_reconciled() -> None:
    res = run_concurrent_load_benchmark(total_requests=24, concurrent_workers=6, write_receipt=True)
    m = res["measured_http_gateway"]

    assert m["success_200_count"] == 24
    assert m["success_rate_pct"] == 100.0
    assert m["air_gapped_leaks"] == 0
    assert m["sse_streams_verified"] > 0
    assert m["auto_bandit_routed"] > 0
    assert m["prometheus_counters_reconciled"] is True
    assert m["p50_latency_ms"] > 0
    assert m["throughput_req_s"] > 0
    assert len(res["benchmark_sha256"]) == 64
    assert res["epistemic_boundary"]["gateway_http_measured_locally"] is True
    assert res["epistemic_boundary"]["silicon_kernels_measured_on_hardware"] is False

    p = Path(res["receipt_path"])
    assert p.exists()
    on_disk = json.loads(p.read_text(encoding="utf-8"))
    assert on_disk["benchmark_sha256"] == res["benchmark_sha256"]


def test_http_load_bench_endpoint_and_11th_mcp_tool() -> None:
    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 505,
            "method": "tools/call",
            "params": {"name": "north_star_run_load_bench", "arguments": {"total_requests": 8, "concurrent_workers": 4}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["measured_http_gateway"]["success_rate_pct"] == 100.0
    assert sc["measured_http_gateway"]["prometheus_counters_reconciled"] is True

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/load-bench",
            data=json.dumps({"total_requests": 8, "concurrent_workers": 4, "write_receipt": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=15) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["measured_http_gateway"]["success_200_count"] == 8
    finally:
        httpd.shutdown()
        httpd.server_close()
