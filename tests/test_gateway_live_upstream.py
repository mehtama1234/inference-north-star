"""Tests for live upstream HTTP forwarding and air-gapped sovereignty in gateway_proxy."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from gateway_proxy import handle_chat_completion
from upstream_connector import SovereignRouteViolationError


def _start_mock_upstream(
    reply_text: str = "Live response from local vLLM upstream.",
    prompt_tokens: int = 19,
    completion_tokens: int = 11,
) -> tuple[ThreadingHTTPServer, int, list[dict[str, Any]]]:
    received: list[dict[str, Any]] = []

    class MockOpenAIHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/v1/chat/completions":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8"))
            received.append(body)

            resp_payload = {
                "id": "chatcmpl-upstream-mock-001",
                "object": "chat.completion",
                "created": 1700000000,
                "model": body.get("model", "gpt-oss-120b"),
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": reply_text},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                },
            }
            encoded = json.dumps(resp_payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), MockOpenAIHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port, received


def test_live_upstream_forwarding_succeeds_and_merges_telemetry() -> None:
    expected_reply = "Disaggregated Attention-FFN live upstream token output."
    httpd, port, received = _start_mock_upstream(
        reply_text=expected_reply,
        prompt_tokens=24,
        completion_tokens=16,
    )
    try:
        resp_body, headers = handle_chat_completion(
            {
                "model": "gpt-oss-120b",
                "messages": [{"role": "user", "content": "Hello live vLLM"}],
                "max_tokens": 128,
                "sovereign_tier": "air_gapped",
                "upstream_url": f"http://127.0.0.1:{port}",
            }
        )
    finally:
        httpd.shutdown()
        httpd.server_close()

    assert len(received) == 1
    assert received[0]["model"] == "gpt-oss-120b"
    assert received[0]["max_tokens"] == 128

    assert headers["X-NorthStar-Upstream-Mode"] == "LIVE_FORWARD"
    assert headers["X-NorthStar-Sovereign-Lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
    assert resp_body["id"] == "chatcmpl-upstream-mock-001"
    assert resp_body["choices"][0]["message"]["content"] == expected_reply
    assert resp_body["usage"] == {
        "prompt_tokens": 24,
        "completion_tokens": 16,
        "total_tokens": 40,
    }
    assert resp_body["north_star_telemetry"]["upstream_mode"] == "LIVE_FORWARD"
    assert resp_body["north_star_telemetry"]["kernel_gate_passed"] is True
    assert len(resp_body["north_star_telemetry"]["kernel_receipt_sha256"]) == 64


def test_live_upstream_via_env_var_and_local_simulated_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    httpd, port, _ = _start_mock_upstream(reply_text="Env-configured upstream reply.")
    try:
        monkeypatch.setenv("NORTH_STAR_LIVE_UPSTREAM_URL", f"http://127.0.0.1:{port}")
        resp_live, headers_live = handle_chat_completion(
            {
                "model": "kimi-k3-mla",
                "messages": [{"role": "user", "content": "Ping via env"}],
            }
        )
        assert headers_live["X-NorthStar-Upstream-Mode"] == "LIVE_FORWARD"
        assert resp_live["choices"][0]["message"]["content"] == "Env-configured upstream reply."
    finally:
        httpd.shutdown()
        httpd.server_close()

    monkeypatch.delenv("NORTH_STAR_LIVE_UPSTREAM_URL", raising=False)
    _, headers_sim = handle_chat_completion(
        {
            "model": "gpt-oss-120b",
            "messages": [{"role": "user", "content": "Ping local simulated"}],
        }
    )
    assert headers_sim["X-NorthStar-Upstream-Mode"] == "LOCAL_SIMULATED"


def test_air_gapped_public_upstream_raises_sovereign_route_violation_preflight() -> None:
    with pytest.raises(SovereignRouteViolationError):
        handle_chat_completion(
            {
                "model": "gpt-oss-120b",
                "messages": [{"role": "user", "content": "Classified payload"}],
                "sovereign_tier": "air_gapped",
                "upstream_url": "https://api.openai.com",
            }
        )
