"""End-to-end production hardening tests for server.py (Security headers, Audit Chain, SQLite Sign-Offs, Upstreams)."""

from __future__ import annotations

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from server import NorthStarHandler


def test_production_security_headers_audit_chain_signoffs_and_upstreams() -> None:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        # 1. Security headers + X-Request-ID present on /api/health
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
            assert resp.status == 200
            assert resp.headers.get("X-Content-Type-Options") == "nosniff"
            assert resp.headers.get("X-Frame-Options") == "DENY"
            assert resp.headers.get("Referrer-Policy") == "no-referrer"
            assert resp.headers.get("X-Request-ID", "").startswith("req-")

        # 2. Persistent specialist sign-off via SQLite WAL
        post_req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/signoffs",
            data=json.dumps(
                {
                    "role": "hardware_systems_architect",
                    "signer_name": "Alex Rivera, PE",
                    "notes": "Verified 16.72kW rack envelope",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with opener.open(post_req, timeout=5) as resp:
            assert resp.status == 200
            rec = json.loads(resp.read().decode("utf-8"))
            assert len(rec["signature_sha256"]) == 64

        with opener.open(f"http://127.0.0.1:{port}/api/signoffs", timeout=5) as resp:
            assert resp.status == 200
            signoffs = json.loads(resp.read().decode("utf-8"))["signoffs"]
            assert any(s["role"] == "hardware_systems_architect" for s in signoffs)

        # 3. Live upstream pool status
        with opener.open(f"http://127.0.0.1:{port}/api/upstreams", timeout=5) as resp:
            assert resp.status == 200
            ups = json.loads(resp.read().decode("utf-8"))["upstreams"]
            assert len(ups) >= 2

        # 4. Tamper-evident SHA-256 hash-chained audit trail verifies clean
        with opener.open(f"http://127.0.0.1:{port}/api/audit-verify", timeout=5) as resp:
            assert resp.status == 200
            audit = json.loads(resp.read().decode("utf-8"))
            assert audit["valid"] is True
            assert audit["entries"] >= 1
    finally:
        httpd.shutdown()
        httpd.server_close()
