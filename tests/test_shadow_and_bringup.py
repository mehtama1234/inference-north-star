"""End-to-end tests for Track-A Customer Shadow Audit and Track-B Silicon Bring-Up Gate."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from mcp_server import handle_mcp_request
from server import NorthStarHandler
from shadow_audit import run_customer_shadow_audit
from silicon_bringup_gate import REQUIRED_ROLES, evaluate_silicon_bringup_gate


def test_customer_shadow_audit_passes_loi_gates_and_signs_receipt() -> None:
    rep = run_customer_shadow_audit(customer_name="Cursor-Like-Pilot", write_receipt=True)
    assert rep["loi_verdict"] == "LOI_ELIGIBLE_FOR_PAID_PILOT"
    assert all(rep["loi_conversion_gates"].values())
    assert rep["air_gapped_leaks"] == 0
    assert rep["verified_cogs_savings_pct"] >= 25.0
    assert len(rep["audit_sha256"]) == 64
    assert rep["epistemic_boundary"]["measured_on_silicon"] is False

    p = Path(rep["receipt_path"])
    assert p.exists()
    assert json.loads(p.read_text(encoding="utf-8"))["audit_sha256"] == rep["audit_sha256"]


def test_silicon_bringup_gate_blocks_presilicon_and_qualifies_complete_lab_attestation() -> None:
    # 1. Incomplete pre-silicon payload MUST be strictly blocked
    blocked = evaluate_silicon_bringup_gate({"target_silicon": "d-Matrix Corsair"}, write_receipt=False)
    assert blocked["status"] == "BLOCKED_PRE_SILICON"
    assert blocked["measured_on_silicon"] is False
    assert len(blocked["missing_specialist_roles"]) == 4

    # 2. Complete physical lab attestation with all 4 specialist sign-offs qualifies
    qualified = evaluate_silicon_bringup_gate(
        {
            "target_silicon": "2x H100 PCIe + 24x Corsair SRAM",
            "board_serial_id": "DMX-CORSAIR-RACK01-SN9941",
            "lab_timestamp_iso": "2027-02-15T10:30:00Z",
            "measured_tok_s": 194.2,
            "measured_cosine_similarity": 0.9996,
            "measured_power_watts": 16720.0,
            "specialist_signoffs": list(REQUIRED_ROLES),
        },
        write_receipt=False,
    )
    assert qualified["status"] == "QUALIFIED_FOR_MEASURED_SILICON"
    assert qualified["measured_on_silicon"] is True
    assert qualified["missing_specialist_roles"] == []


def test_http_endpoints_and_mcp_tools_13_and_14() -> None:
    m1 = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 701,
            "method": "tools/call",
            "params": {"name": "north_star_run_shadow_audit", "arguments": {"customer_name": "MedAI-HIPAA"}},
        }
    )
    assert m1["result"]["structuredContent"]["loi_verdict"] == "LOI_ELIGIBLE_FOR_PAID_PILOT"

    m2 = handle_mcp_request(
        {
            "jsonrpc": "2.0",
            "id": 702,
            "method": "tools/call",
            "params": {"name": "north_star_eval_bringup_gate", "arguments": {"target_silicon": "Etched-Sohu"}},
        }
    )
    assert m2["result"]["structuredContent"]["status"] == "BLOCKED_PRE_SILICON"

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        req1 = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/shadow-audit",
            data=json.dumps({"customer_name": "FinTech-Pilot", "write_receipt": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req1, timeout=8) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8"))["loi_verdict"] == "LOI_ELIGIBLE_FOR_PAID_PILOT"

        req2 = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/bringup-gate",
            data=json.dumps({"target_silicon": "Guide-Gen3"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(req2, timeout=8) as resp:
            assert resp.status == 200
            assert json.loads(resp.read().decode("utf-8"))["status"] == "BLOCKED_PRE_SILICON"
    finally:
        httpd.shutdown()
        httpd.server_close()
