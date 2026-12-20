"""End-to-end tests for Native MCP JSON-RPC 2.0 server, OpenAI SSE streaming, and tamper detection."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from mcp_server import handle_mcp_request
from north_star_cli import cmd_export_bundle, cmd_verify_bundle
from server import NorthStarHandler


def test_mcp_initialize_list_and_call_tools() -> None:
    init_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp["result"]["serverInfo"]["name"] == "inference-north-star-mcp"

    list_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    names = [t["name"] for t in list_resp["result"]["tools"]]
    assert len(names) == 25
    assert "north_star_compile_kernel" in names
    assert "north_star_verify_bundle" in names
    assert "north_star_underwrite_spv" in names
    assert "north_star_audit_rack" in names
    assert "north_star_telemetry_snapshot" in names
    assert "north_star_run_canary" in names
    assert "north_star_generate_deploy_pack" in names
    assert "north_star_run_load_bench" in names
    assert "north_star_run_chaos" in names
    assert "north_star_run_shadow_audit" in names
    assert "north_star_eval_bringup_gate" in names
    assert "north_star_fleet_route" in names
    assert "north_star_run_eval" in names
    assert "north_star_generate_pilot_kit" in names
    assert "north_star_optimize_precision_spec" in names
    assert "north_star_heal_slo" in names
    assert "north_star_plan_kv_tier" in names
    assert "north_star_probe_hardware" in names
    assert "north_star_run_compliance_audit" in names
    assert "north_star_prefix_route" in names
    assert "north_star_submit_batch" in names
    assert "north_star_scan_pii" in names

    call_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "north_star_compile_kernel",
                "arguments": {"preset_key": "kimi-k3-mla", "inject_drift": False},
            },
        }
    )
    sc = call_resp["result"]["structuredContent"]
    assert sc["numerical_verification"]["numerical_gate_passed"] is True
    assert len(sc["receipt_sha256"]) == 64


def test_http_mcp_and_openai_sse_streaming() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # 1. Live HTTP POST /mcp
        mcp_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/mcp",
            data=json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 10,
                    "method": "tools/call",
                    "params": {"name": "north_star_doctor", "arguments": {}},
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(mcp_req, timeout=5) as resp:
            assert resp.status == 200
            mcp_data = json.loads(resp.read().decode("utf-8"))
            assert mcp_data["result"]["structuredContent"]["status"] == "ok"

        # 2. Live HTTP POST /v1/chat/completions with stream=True (SSE)
        sse_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(
                {
                    "model": "gpt-oss-120b",
                    "messages": [{"role": "user", "content": "Stream AFD metrics."}],
                    "stream": True,
                    "sovereign_tier": "air_gapped",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(sse_req, timeout=5) as resp:
            assert resp.status == 200
            assert "text/event-stream" in resp.headers.get("Content-Type", "")
            assert resp.headers.get("X-NorthStar-Sovereign-Lock") == "ENFORCED_ON_PREM_NEVER_SPILL"
            raw_sse = resp.read().decode("utf-8")
            assert "data: [DONE]" in raw_sse
            assert '"object": "chat.completion.chunk"' in raw_sse
            assert "LOCAL_AFD_AIR_GAPPED_PINNED" in raw_sse
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_verify_bundle_passes_and_catches_tampering(tmp_path: Path) -> None:
    bundle = cmd_export_bundle(write_disk=True)
    ok_res = cmd_verify_bundle(bundle["bundle_path"])
    assert ok_res["verified"] is True
    assert all(ok_res["checks"].values())

    # Tamper with a single field on a copy and verify cryptographic detection
    tampered_path = tmp_path / "tampered_bundle.json"
    tampered = json.loads(Path(bundle["bundle_path"]).read_text(encoding="utf-8"))
    tampered["replay_underwriting_summary"]["cogs_reduction_pct"] = 99.9
    tampered_path.write_text(json.dumps(tampered, indent=2), encoding="utf-8")

    bad_res = cmd_verify_bundle(str(tampered_path))
    assert bad_res["verified"] is False
    assert bad_res["checks"]["sha256_match"] is False
