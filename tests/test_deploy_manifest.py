"""End-to-end tests for Production Policy-as-Code & K8s/Docker/Prometheus Deploy Pack."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from deploy_manifest import generate_deploy_pack
from mcp_server import handle_mcp_request
from server import NorthStarHandler


def test_generate_and_validate_deploy_pack_on_disk() -> None:
    pack = generate_deploy_pack(namespace="northstar-prod", replicas=4, write_disk=True)
    assert pack["validation"]["passed"] is True
    assert all(pack["validation"]["checks"].values())
    assert len(pack["deploy_pack_sha256"]) == 64

    deploy_dir = Path(pack["deploy_dir"])
    for fname in ("fabric-policy.json", "Dockerfile", "k8s-deployment.yaml", "prometheus-scrape.yaml"):
        assert (deploy_dir / fname).exists()


def test_http_deploy_pack_endpoint_and_10th_mcp_tool() -> None:
    mcp_resp = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 404,
            "method": "tools/call",
            "params": {"name": "north_star_generate_deploy_pack", "arguments": {"replicas": 5}},
        }
    )
    sc = mcp_resp["result"]["structuredContent"]
    assert sc["validation"]["passed"] is True
    assert sc["policy"]["replicas"] == 5

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/deploy-pack",
            data=json.dumps({"namespace": "eastlink-demo", "replicas": 3, "write_disk": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req, timeout=8) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["validation"]["passed"] is True
            assert data["policy"]["namespace"] == "eastlink-demo"
    finally:
        httpd.shutdown()
        httpd.server_close()
