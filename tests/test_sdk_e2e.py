"""End-to-end integration tests for the Zero-Dependency Python Client SDK."""

from __future__ import annotations

import threading
from http.server import ThreadingHTTPServer

from north_star_sdk import NorthStarClient
from server import NorthStarHandler
from telemetry_bandit import GLOBAL_TELEMETRY


def test_sdk_drives_full_platform_end_to_end() -> None:
    GLOBAL_TELEMETRY.reset()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        client = NorthStarClient(f"http://127.0.0.1:{port}")

        assert client.health()["status"] == "ok"

        body, hdrs = client.chat(
            [{"role": "user", "content": "Run SDK smoke test"}],
            model="auto",
            sovereign_tier="air_gapped",
            tenant_id="sdk-enterprise",
        )
        assert body["object"] == "chat.completion"
        assert hdrs["X-NorthStar-Sovereign-Lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
        assert hdrs["X-NorthStar-Bandit-Arm"].endswith(":auto")

        sse_raw, _ = client.chat([{"role": "user", "content": "Stream via SDK"}], stream=True)
        assert "data: [DONE]" in sse_raw

        assert client.compile_kernel("kimi-k3-mla")["numerical_verification"]["numerical_gate_passed"] is True
        assert client.run_replay(ticks=12)["sla_and_sovereignty"]["sovereignty_invariant_held"] is True
        assert client.underwrite_spv(nodes=32)["base_case"]["capex_saved_usd"] == 3_680_000.0
        assert client.audit_rack(nodes_per_rack=4)["nominal"]["heterogeneous_afd"]["fits_enterprise_breaker"] is True
        assert client.run_canary("kimi-k3-mla", inject_drift=False)["final_decision"] == "PROMOTED_TO_100_PCT"
        assert client.run_chaos("h100_ecc_fault")["air_gapped_leaks"] == 0
        assert client.shadow_audit("SDK-Customer")["loi_verdict"] == "LOI_ELIGIBLE_FOR_PAID_PILOT"
        assert client.eval_bringup_gate({"target_silicon": "Corsair"})["status"] == "BLOCKED_PRE_SILICON"

        prom = client.metrics()
        assert "north_star_requests_total 2" in prom
        assert client.telemetry()["tenants"]["sdk-enterprise"]["air_gapped_requests"] == 1
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_sdk_catches_drifted_canary_and_kernel_rollback() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        client = NorthStarClient(f"http://127.0.0.1:{port}")
        comp = client.compile_kernel("kimi-k3-mla", inject_drift=True)
        assert comp["numerical_verification"]["numerical_gate_passed"] is False
        can = client.run_canary("kimi-k3-mla", inject_drift=True)
        assert can["final_decision"] == "ABORTED_AND_ROLLED_BACK_AT_5_PCT"
    finally:
        httpd.shutdown()
        httpd.server_close()
