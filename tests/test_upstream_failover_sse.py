"""Tests for live multi-upstream failover, SSE streaming, and air-gapped sovereignty."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from gateway_proxy import format_sse_stream, handle_chat_completion
from upstream_connector import (
    SovereignRouteViolationError,
    UpstreamPool,
    UpstreamTarget,
    forward_with_failover,
)


def _start_mock_server(
    *,
    status_code: int = 200,
    reply_text: str = "Secondary healthy upstream reply.",
    response_id: str = "chatcmpl-secondary-001",
    prompt_tokens: int = 18,
    completion_tokens: int = 12,
) -> tuple[ThreadingHTTPServer, str, list[dict[str, Any]]]:
    received: list[dict[str, Any]] = []

    class MockHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/v1/chat/completions":
                self.send_response(404)
                self.end_headers()
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            body = json.loads(raw.decode("utf-8"))
            received.append(body)

            if status_code != 200:
                err = json.dumps({"error": "primary_overloaded"}).encode("utf-8")
                self.send_response(status_code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(err)))
                self.end_headers()
                self.wfile.write(err)
                return

            resp_payload = {
                "id": response_id,
                "object": "chat.completion",
                "created": 1700000123,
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

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}", received


def test_failover_primary_500_to_secondary_200_and_sse_stream() -> None:
    expected_reply = "Failover succeeded on secondary local H100 node with verified AFD routing."
    primary_srv, primary_url, primary_hits = _start_mock_server(status_code=500)
    secondary_srv, secondary_url, secondary_hits = _start_mock_server(
        status_code=200,
        reply_text=expected_reply,
        response_id="chatcmpl-failover-sec-42",
        prompt_tokens=21,
        completion_tokens=14,
    )
    try:
        resp_body, headers = handle_chat_completion(
            {
                "model": "gpt-oss-120b",
                "messages": [{"role": "user", "content": "Test failover with streaming"}],
                "max_tokens": 128,
                "stream": True,
                "sovereign_tier": "air_gapped",
                "upstream_urls": [primary_url, secondary_url],
            }
        )
    finally:
        primary_srv.shutdown()
        primary_srv.server_close()
        secondary_srv.shutdown()
        secondary_srv.server_close()

    assert len(primary_hits) == 1
    assert len(secondary_hits) == 1

    assert headers["X-NorthStar-Upstream-Mode"] == "LIVE_FAILOVER"
    assert headers["X-NorthStar-Upstream-Target"] == "upstream-1"
    assert headers["X-NorthStar-Sovereign-Lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"
    assert resp_body["id"] == "chatcmpl-failover-sec-42"
    assert resp_body["choices"][0]["message"]["content"] == expected_reply
    assert resp_body["north_star_telemetry"]["upstream_mode"] == "LIVE_FAILOVER"
    assert resp_body["north_star_telemetry"]["upstream_target"] == "upstream-1"

    sse_bytes = format_sse_stream(resp_body)
    sse_text = sse_bytes.decode("utf-8")
    events = [block for block in sse_text.strip().split("\n\n") if block]
    assert events[-1] == "data: [DONE]"
    assert all(ev.startswith("data: ") for ev in events)

    reconstructed_parts: list[str] = []
    parsed_chunks: list[dict[str, Any]] = []
    for ev in events[:-1]:
        chunk = json.loads(ev[len("data: ") :])
        parsed_chunks.append(chunk)
        assert chunk["object"] == "chat.completion.chunk"
        delta = chunk["choices"][0]["delta"]
        if "content" in delta:
            reconstructed_parts.append(delta["content"])

    assert "".join(reconstructed_parts) == expected_reply
    assert parsed_chunks[0]["choices"][0]["delta"] == {"role": "assistant"}
    assert parsed_chunks[-1]["choices"][0]["finish_reason"] == "stop"
    assert parsed_chunks[-1]["north_star_telemetry"]["upstream_mode"] == "LIVE_FAILOVER"


def test_failover_via_env_var_comma_separated(monkeypatch: pytest.MonkeyPatch) -> None:
    expected_reply = "Env-var failover secondary reply."
    primary_srv, primary_url, primary_hits = _start_mock_server(status_code=500)
    secondary_srv, secondary_url, secondary_hits = _start_mock_server(
        status_code=200,
        reply_text=expected_reply,
    )
    try:
        monkeypatch.setenv(
            "NORTH_STAR_LIVE_UPSTREAM_URLS",
            f"{primary_url}, {secondary_url}",
        )
        resp_body, headers = handle_chat_completion(
            {
                "model": "kimi-k3-mla",
                "messages": [{"role": "user", "content": "Env failover check"}],
            }
        )
    finally:
        primary_srv.shutdown()
        primary_srv.server_close()
        secondary_srv.shutdown()
        secondary_srv.server_close()

    assert len(primary_hits) == 1
    assert len(secondary_hits) == 1
    assert headers["X-NorthStar-Upstream-Mode"] == "LIVE_FAILOVER"
    assert headers["X-NorthStar-Upstream-Target"] == "upstream-1"
    assert resp_body["choices"][0]["message"]["content"] == expected_reply


def test_all_upstreams_failed_raises_runtime_error() -> None:
    srv1, url1, _ = _start_mock_server(status_code=500)
    srv2, url2, _ = _start_mock_server(status_code=500)
    try:
        with pytest.raises(RuntimeError, match="ALL_UPSTREAMS_FAILED"):
            handle_chat_completion(
                {
                    "model": "gpt-oss-120b",
                    "messages": [{"role": "user", "content": "Both down"}],
                    "upstream_urls": [url1, url2],
                }
            )
    finally:
        srv1.shutdown()
        srv1.server_close()
        srv2.shutdown()
        srv2.server_close()


def test_air_gapped_public_urls_raises_sovereign_route_violation_preflight() -> None:
    with pytest.raises(SovereignRouteViolationError):
        handle_chat_completion(
            {
                "model": "gpt-oss-120b",
                "messages": [{"role": "user", "content": "Classified air-gapped query"}],
                "sovereign_tier": "air_gapped",
                "upstream_urls": [
                    "https://api.openai.com",
                    "https://api.anthropic.com",
                ],
            }
        )

    pool = UpstreamPool(
        [
            UpstreamTarget(
                name="cloud-0",
                base_url="https://api.openai.com",
                silicon_class="cloud_api",
                is_on_prem=False,
            ),
            UpstreamTarget(
                name="cloud-1",
                base_url="https://api.anthropic.com",
                silicon_class="cloud_api",
                is_on_prem=False,
            ),
        ]
    )
    with pytest.raises(SovereignRouteViolationError):
        forward_with_failover(
            pool,
            {"model": "gpt-oss-120b", "messages": [{"role": "user", "content": "Secret"}]},
            sovereign_tier="air_gapped",
        )
