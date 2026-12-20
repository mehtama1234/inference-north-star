"""Live HTTP tests for `incident_notifier.py`."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest

from incident_notifier import (
    SIGNATURE_HEADER,
    SovereignWebhookViolationError,
    dispatch_incident_webhook,
    sign_webhook_payload,
    verify_webhook_signature,
)


def _start_mock_receiver(status_sequence: list[int]) -> tuple[HTTPServer, str, list[dict[str, Any]]]:
    """Start a real local HTTP webhook receiver on `127.0.0.1:0`."""
    received: list[dict[str, Any]] = []
    lock = threading.Lock()

    class WebhookHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            content_length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(content_length)
            signature = self.headers.get(SIGNATURE_HEADER, "")

            with lock:
                idx = len(received)
                status = (
                    status_sequence[idx]
                    if idx < len(status_sequence)
                    else status_sequence[-1]
                )
                received.append(
                    {
                        "path": self.path,
                        "raw_body": raw_body,
                        "signature": signature,
                        "status_returned": status,
                    }
                )

            response_body = json.dumps({"ok": 200 <= status < 300}).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response_body)))
            self.end_headers()
            self.wfile.write(response_body)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    server = HTTPServer(("127.0.0.1", 0), WebhookHandler)
    host, port = server.server_address
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://{host}:{port}/webhook", received


def test_live_delivery_and_signature_verification() -> None:
    server, url, received = _start_mock_receiver([200])
    try:
        secret = "top-secret-hmac-key"
        incident = {
            "incident_id": "inc-001",
            "severity": "critical",
            "summary": "GPU H100 cluster circuit breaker opened",
        }
        result = dispatch_incident_webhook(
            webhook_url=url,
            incident=incident,
            secret=secret,
            sovereign_tier="air_gapped",
        )

        assert result["delivered"] is True
        assert result["attempts"] == 1
        assert result["http_status"] == 200
        assert result["dead_lettered"] is False
        assert result["signature"].startswith("sha256=")

        assert len(received) == 1
        raw_body = received[0]["raw_body"]
        sig_header = received[0]["signature"]
        assert sig_header == result["signature"]
        assert sig_header == sign_webhook_payload(raw_body, secret)
        assert verify_webhook_signature(raw_body, secret, sig_header) is True
        assert verify_webhook_signature(raw_body, "wrong-secret", sig_header) is False
        assert verify_webhook_signature(raw_body + b" ", secret, sig_header) is False
        assert json.loads(raw_body.decode("utf-8")) == incident
    finally:
        server.shutdown()
        server.server_close()


def test_flaky_receiver_succeeds_via_retry() -> None:
    server, url, received = _start_mock_receiver([500, 200])
    try:
        incident = {"incident_id": "inc-flaky-002", "severity": "high"}
        result = dispatch_incident_webhook(
            webhook_url=url,
            incident=incident,
            secret="retry-secret",
            max_retries=2,
        )

        assert result["delivered"] is True
        assert result["attempts"] == 2
        assert result["http_status"] == 200
        assert result["dead_lettered"] is False
        assert len(received) == 2
        assert verify_webhook_signature(
            received[1]["raw_body"], "retry-secret", received[1]["signature"]
        )
    finally:
        server.shutdown()
        server.server_close()


def test_always_failing_receiver_writes_dead_letter(tmp_path: Path) -> None:
    server, url, received = _start_mock_receiver([503])
    dead_letter_file = tmp_path / "dead_letter.jsonl"
    try:
        incident = {"incident_id": "inc-dlq-003", "severity": "critical"}
        result = dispatch_incident_webhook(
            webhook_url=url,
            incident=incident,
            secret="dlq-secret",
            max_retries=2,
            dead_letter_path=dead_letter_file,
        )

        assert result["delivered"] is False
        assert result["attempts"] == 3
        assert result["http_status"] == 503
        assert result["dead_lettered"] is True
        assert len(received) == 3

        assert dead_letter_file.exists()
        lines = dead_letter_file.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert entry["webhook_url"] == url
        assert entry["attempts"] == 3
        assert entry["http_status"] == 503
        assert entry["signature"] == result["signature"]
        assert entry["incident"] == incident
    finally:
        server.shutdown()
        server.server_close()


def test_air_gapped_public_url_raises_sovereign_violation_preflight() -> None:
    incident = {"incident_id": "inc-sov-004", "severity": "critical"}
    with pytest.raises(SovereignWebhookViolationError):
        dispatch_incident_webhook(
            webhook_url="https://hooks.slack.com/services/test",
            incident=incident,
            sovereign_tier="air_gapped",
        )
