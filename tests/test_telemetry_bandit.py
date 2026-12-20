"""End-to-end tests for Multi-Tenant FinOps Ledger, Thompson-Sampling Bandit, and Prometheus /metrics."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from gateway_proxy import handle_chat_completion
from mcp_server import handle_mcp_request
from server import NorthStarHandler
from telemetry_bandit import GLOBAL_TELEMETRY


def test_auto_model_bandit_routing_and_posterior_updates() -> None:
    GLOBAL_TELEMETRY.reset()
    body, hdrs = handle_chat_completion(
        {
            "model": "auto",
            "tenant_id": "acme-ai",
            "messages": [{"role": "user", "content": "Route me to optimal verified silicon."}],
        }
    )
    assert body["object"] == "chat.completion"
    assert hdrs["X-NorthStar-Bandit-Arm"].endswith(":auto")
    snap = GLOBAL_TELEMETRY.snapshot()
    assert snap["totals"]["requests"] == 1
    assert "acme-ai" in snap["tenants"]
    chosen_key = body["north_star_telemetry"]["preset_key"]
    assert snap["bandit_arms"][chosen_key]["pulls"] == 1


def test_tenant_budget_cap_enforced_with_http_429() -> None:
    GLOBAL_TELEMETRY.reset()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # First request succeeds and records spend (~$0.000015) against tiny $0.000001 cap
        req1 = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "gpt-oss-120b",
                    "tenant_id": "capped-startup",
                    "tenant_budget_usd": 0.000001,
                    "messages": [{"role": "user", "content": "First request within initial check."}],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req1, timeout=5) as resp:
            assert resp.status == 200

        # Second request MUST be rejected with HTTP 429 TENANT_BUDGET_EXCEEDED
        req2 = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "gpt-oss-120b",
                    "tenant_id": "capped-startup",
                    "messages": [{"role": "user", "content": "Second request should hit 429."}],
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        hit_429 = False
        try:
            opener.open(req2, timeout=5)
        except urllib.error.HTTPError as err:
            hit_429 = err.code == 429
            payload = json.loads(err.read().decode("utf-8"))
            assert payload["error"] == "TENANT_BUDGET_EXCEEDED"
        assert hit_429 is True
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_prometheus_metrics_api_telemetry_and_mcp_tool() -> None:
    GLOBAL_TELEMETRY.reset()
    handle_chat_completion(
        {
            "model": "kimi-k3-mla",
            "tenant_id": "eastlink-demo",
            "sovereign_tier": "air_gapped",
            "messages": [{"role": "user", "content": "Sovereign metrics check."}],
        }
    )

    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 202,
            "method": "tools/call",
            "params": {"name": "north_star_telemetry_snapshot", "arguments": {}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["totals"]["air_gapped_pinned"] == 1

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/metrics", timeout=5) as resp:
            assert resp.status == 200
            text = resp.read().decode("utf-8")
            assert "north_star_requests_total 1" in text
            assert "north_star_air_gapped_pinned_total 1" in text
            assert 'north_star_bandit_ewma_tok_s{preset="kimi-k3-mla"}' in text

        with opener.open(f"http://127.0.0.1:{port}/api/telemetry", timeout=5) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["tenants"]["eastlink-demo"]["air_gapped_requests"] == 1
    finally:
        httpd.shutdown()
        httpd.server_close()
