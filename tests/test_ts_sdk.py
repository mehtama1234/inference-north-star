"""Live cross-runtime E2E test for the Zero-Dependency Node.js ESM SDK."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from server import NorthStarHandler
from telemetry_bandit import GLOBAL_TELEMETRY

REPO_ROOT = Path(__file__).resolve().parent.parent
SDK_URI = (REPO_ROOT / "sdk" / "north_star_client.mjs").resolve().as_uri()


def _clean_node_env() -> dict[str, str]:
    """Strip proxy env vars so Node.js fetch connects to 127.0.0.1 directly."""
    env = dict(os.environ)
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(key, None)
    return env


def test_node_esm_sdk_live_cross_runtime() -> None:
    GLOBAL_TELEMETRY.reset()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    node_script = f"""
import {{ NorthStarClient }} from {json.dumps(SDK_URI)};

const client = new NorthStarClient("http://127.0.0.1:{port}");

const health = await client.health();
const chatRes = await client.chat(
  [{{ role: "user", content: "Run Node.js ESM SDK live smoke test" }}],
  {{ model: "auto", sovereign_tier: "air_gapped" }}
);
const compileOk = await client.compileKernel("kimi-k3-mla", false);
const compileDrift = await client.compileKernel("kimi-k3-mla", true);
const shadow = await client.shadowAudit("NodeSDK-Pilot");
const audit = await client.auditVerify();
const metrics = await client.metrics();

console.log(JSON.stringify({{
  healthStatus: health.status,
  chatObject: chatRes.body.object,
  sovereignLock: chatRes.headers["X-NorthStar-Sovereign-Lock"],
  sovereignLockLower: chatRes.headers["x-northstar-sovereign-lock"],
  banditArm: chatRes.headers["X-NorthStar-Bandit-Arm"],
  compileOkPassed: compileOk.numerical_verification.numerical_gate_passed,
  compileDriftPassed: compileDrift.numerical_verification.numerical_gate_passed,
  shadowVerdict: shadow.loi_verdict,
  auditValid: audit.valid,
  auditEntries: audit.entries,
  metricsText: metrics,
}}));
"""

    try:
        proc = subprocess.run(
            ["node", "--input-type=module", "-e", node_script],
            capture_output=True,
            text=True,
            timeout=30,
            env=_clean_node_env(),
            check=False,
        )
        assert proc.returncode == 0, f"Node.js SDK failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"

        result = json.loads(proc.stdout.strip())
        assert result["healthStatus"] == "ok"
        assert result["chatObject"] == "chat.completion"
        assert result["sovereignLock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
        assert result["sovereignLockLower"] == "ENFORCED_ON_PREM_NEVER_SPILL"
        assert result["banditArm"].endswith(":auto")
        assert result["compileOkPassed"] is True
        assert result["compileDriftPassed"] is False
        assert result["shadowVerdict"] == "LOI_ELIGIBLE_FOR_PAID_PILOT"
        assert result["auditValid"] is True
        assert result["auditEntries"] >= 4
        assert "north_star_requests_total 1" in result["metricsText"]
    finally:
        httpd.shutdown()
        httpd.server_close()
