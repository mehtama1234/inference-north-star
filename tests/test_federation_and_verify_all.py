"""End-to-end tests for OpenAPI 3.1.0, Deep-Tech Meta-Hub Federation, and CLI verify-all."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from north_star_cli import cmd_verify_all
from server import NorthStarHandler


def test_http_openapi_and_meta_hub_federation_endpoints() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(f"http://127.0.0.1:{port}/openapi.json", timeout=5) as resp:
            assert resp.status == 200
            spec = json.loads(resp.read().decode("utf-8"))
            assert spec["openapi"] == "3.1.0"
            assert "/v1/chat/completions" in spec["paths"]
            assert "/mcp" in spec["paths"]
            assert "/metrics" in spec["paths"]
            assert len(spec["paths"]) >= 17

        with opener.open(f"http://127.0.0.1:{port}/api/federation", timeout=5) as resp:
            assert resp.status == 200
            fed = json.loads(resp.read().decode("utf-8"))
            assert fed["slug"] == "inference-north-star"
            assert fed["operating_mode"] == "ADVISORY_SHADOW_ONLY"
            assert fed["measured_verified"] is False
            assert fed["protocols"]["mcp_tool_count"] == 20
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_cli_verify_all_seals_master_verification_report() -> None:
    report = cmd_verify_all(write_disk=True)
    assert report["all_invariants_passed"] is True
    assert all(report["invariants"].values())
    assert len(report["master_report_sha256"]) == 64
    p = Path(report["report_path"])
    assert p.exists()
    on_disk = json.loads(p.read_text(encoding="utf-8"))
    assert on_disk["master_report_sha256"] == report["master_report_sha256"]
