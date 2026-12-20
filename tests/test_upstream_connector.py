"""Pytest suite for upstream_connector.py using a real local HTTP server on 127.0.0.1:0."""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from upstream_connector import (
    CircuitOpenError,
    SovereignRouteViolationError,
    UpstreamPool,
    UpstreamRequestError,
    UpstreamTarget,
    forward_chat_completion,
    is_private_or_local_url,
)


class _MockUpstreamServer:
    """Real local HTTP server on 127.0.0.1:0 simulating vLLM/SGLang/OpenAI."""

    def __init__(self) -> None:
        self.request_count = 0
        self.last_path: str | None = None
        self.last_headers: dict[str, str] = {}
        self.last_payload: dict[str, Any] | None = None
        self.status_code: int = 200
        self.delay_s: float = 0.0
        self.response_body: dict[str, Any] = {
            "id": "chatcmpl-mock-001",
            "object": "chat.completion",
            "model": "gpt-oss-120b",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": "Hello from local vLLM"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 12, "completion_tokens": 6, "total_tokens": 18},
        }
        self._lock = threading.Lock()
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length > 0 else b"{}"
                parsed = json.loads(raw.decode("utf-8"))

                with parent._lock:
                    parent.request_count += 1
                    parent.last_path = self.path
                    parent.last_headers = {k.lower(): v for k, v in self.headers.items()}
                    parent.last_payload = parsed
                    status = parent.status_code
                    delay = parent.delay_s
                    body = parent.response_body

                if delay > 0:
                    time.sleep(delay)

                if status >= 400:
                    err_bytes = json.dumps({"error": "upstream_failure"}).encode("utf-8")
                    self.send_response(status)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(err_bytes)))
                    self.end_headers()
                    self.wfile.write(err_bytes)
                    return

                out_bytes = json.dumps(body).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(out_bytes)))
                self.end_headers()
                self.wfile.write(out_bytes)

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                # Silence HTTP server logs during pytest output.
                return

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        host, port = self._httpd.server_address
        self.base_url = f"http://{host}:{port}"
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._thread.join(timeout=2.0)


@pytest.fixture()
def mock_upstream() -> _MockUpstreamServer:
    srv = _MockUpstreamServer()
    try:
        yield srv
    finally:
        srv.close()


@pytest.mark.parametrize(
    "url",
    [
        "http://localhost:8000",
        "https://localhost/api",
        "http://127.0.0.1:8080",
        "http://[::1]:8000",
        "http://10.0.0.1:8000",
        "http://10.255.255.254:8000",
        "http://172.16.0.1:8000",
        "http://172.31.255.254:8000",
        "http://192.168.0.1:8000",
        "https://192.168.100.55:8443",
    ],
)
def test_is_private_or_local_url_accepts_private_and_loopback(url: str) -> None:
    assert is_private_or_local_url(url) is True


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com",
        "https://api.openai.com/v1",
        "http://8.8.8.8:8000",
        "http://1.1.1.1",
        "http://172.15.255.255:8000",
        "http://172.32.0.1:8000",
        "http://169.254.169.254/latest/meta-data",
        "http://127.0.0.2:8000",
        "http://localhost.evil.com:8000",
        "http://localhost@evil.com:8000",
        "ftp://127.0.0.1:21",
        "file:///etc/passwd",
        "",
        "not-a-url",
    ],
)
def test_is_private_or_local_url_rejects_public_and_invalid(url: str) -> None:
    assert is_private_or_local_url(url) is False


def test_upstream_target_validation() -> None:
    t = UpstreamTarget(
        name="local-h100",
        base_url="http://127.0.0.1:8000",
        silicon_class="h100_gpu",
        is_on_prem=True,
    )
    assert t.timeout_s == 10.0

    with pytest.raises(ValueError, match="silicon_class"):
        UpstreamTarget(
            name="bad",
            base_url="http://127.0.0.1:8000",
            silicon_class="quantum_tpu",  # type: ignore[arg-type]
            is_on_prem=True,
        )

    with pytest.raises(ValueError, match="timeout_s"):
        UpstreamTarget(
            name="bad-timeout",
            base_url="http://127.0.0.1:8000",
            silicon_class="corsair_sram",
            is_on_prem=True,
            timeout_s=0.0,
        )


def test_live_forwarding_succeeds_and_updates_ewma_latency(
    mock_upstream: _MockUpstreamServer,
) -> None:
    mock_upstream.delay_s = 0.015
    target = UpstreamTarget(
        name="vllm-h100-local",
        base_url=mock_upstream.base_url,
        silicon_class="h100_gpu",
        is_on_prem=True,
        timeout_s=5.0,
        api_key="test-token-123",
    )
    pool = UpstreamPool([target], ewma_alpha=0.5)
    payload = {
        "model": "gpt-oss-120b",
        "messages": [{"role": "user", "content": "Verify live connector"}],
    }

    resp1 = forward_chat_completion(target, payload, "air_gapped", pool=pool)
    assert resp1["id"] == "chatcmpl-mock-001"
    assert resp1["choices"][0]["message"]["content"] == "Hello from local vLLM"
    assert mock_upstream.last_path == "/v1/chat/completions"
    assert mock_upstream.last_payload == payload
    assert mock_upstream.last_headers.get("authorization") == "Bearer test-token-123"

    state1 = pool.get_state(target.name)
    assert state1.total_requests == 1
    assert state1.consecutive_failures == 0
    assert state1.ewma_latency_ms is not None
    assert state1.ewma_latency_ms >= 10.0

    # Second call with no artificial delay should pull EWMA downward.
    mock_upstream.delay_s = 0.0
    resp2 = pool.forward_chat_completion(target.name, payload, "global")
    assert resp2["id"] == "chatcmpl-mock-001"
    state2 = pool.get_state(target.name)
    assert state2.total_requests == 2
    assert state2.ewma_latency_ms is not None
    assert state2.ewma_latency_ms < state1.ewma_latency_ms


def test_air_gapped_strictly_refuses_public_urls_before_network_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    network_called = False

    def _forbid_network(*args: Any, **kwargs: Any) -> Any:
        nonlocal network_called
        network_called = True
        raise AssertionError("Network opener must NOT be called for air_gapped public URLs!")

    monkeypatch.setattr(urllib.request, "build_opener", _forbid_network)

    public_target = UpstreamTarget(
        name="openai-cloud",
        base_url="https://api.openai.com",
        silicon_class="cloud_api",
        is_on_prem=False,
    )
    pool = UpstreamPool([public_target])
    payload = {"model": "gpt-4o", "messages": [{"role": "user", "content": "Classified"}]}

    with pytest.raises(SovereignRouteViolationError):
        forward_chat_completion(public_target, payload, "air_gapped", pool=pool)

    assert network_called is False
    # Sovereignty rejection occurs pre-flight and must not count as a network failure.
    state = pool.get_state(public_target.name)
    assert state.total_requests == 0
    assert state.consecutive_failures == 0
    assert pool.is_circuit_open(public_target.name) is False


def test_circuit_breaker_opens_after_three_consecutive_failures_and_recovers(
    mock_upstream: _MockUpstreamServer,
) -> None:
    now = [100.0]
    pool = UpstreamPool(
        failure_threshold=3,
        cooldown_s=30.0,
        clock=lambda: now[0],
    )
    target = UpstreamTarget(
        name="sglang-etched-local",
        base_url=mock_upstream.base_url,
        silicon_class="etched_asic",
        is_on_prem=True,
        timeout_s=5.0,
    )
    pool.register(target)
    payload = {"model": "gpt-oss-120b", "messages": [{"role": "user", "content": "Ping"}]}

    mock_upstream.status_code = 503

    # Failures 1 and 2 keep circuit closed.
    for expected_failures in (1, 2):
        with pytest.raises(UpstreamRequestError):
            forward_chat_completion(target, payload, "global", pool=pool)
        st = pool.get_state(target.name)
        assert st.consecutive_failures == expected_failures
        assert pool.is_circuit_open(target.name) is False
        assert pool.circuit_status(target.name) == "closed"

    # Failure 3 trips the circuit breaker to OPEN.
    with pytest.raises(UpstreamRequestError):
        forward_chat_completion(target, payload, "global", pool=pool)

    assert mock_upstream.request_count == 3
    assert pool.is_circuit_open(target.name) is True
    assert pool.circuit_status(target.name) == "open"

    # 4th call while circuit is open MUST fail fast without touching the server.
    with pytest.raises(CircuitOpenError):
        forward_chat_completion(target, payload, "global", pool=pool)
    assert mock_upstream.request_count == 3

    # Advance clock past cooldown_s -> circuit becomes half_open and allows a probe.
    now[0] += 30.5
    assert pool.is_circuit_open(target.name) is False
    assert pool.circuit_status(target.name) == "half_open"

    # Upstream recovers -> probe succeeds and closes the circuit.
    mock_upstream.status_code = 200
    resp = forward_chat_completion(target, payload, "global", pool=pool)
    assert resp["id"] == "chatcmpl-mock-001"
    assert mock_upstream.request_count == 4
    assert pool.circuit_status(target.name) == "closed"
    assert pool.get_state(target.name).consecutive_failures == 0


def test_pool_select_target_respects_sovereignty_and_ewma() -> None:
    cloud = UpstreamTarget("cloud", "https://api.openai.com", "cloud_api", False)
    sram_fast = UpstreamTarget("sram-fast", "http://10.0.0.10:8000", "corsair_sram", True)
    sram_slow = UpstreamTarget("sram-slow", "http://192.168.1.20:8000", "corsair_sram", True)

    pool = UpstreamPool([cloud, sram_fast, sram_slow])
    pool.record_success("cloud", 5.0)
    pool.record_success("sram-fast", 12.0)
    pool.record_success("sram-slow", 45.0)

    # Global tier picks lowest EWMA (cloud).
    assert pool.select_target(sovereign_tier="global") == cloud
    # Air-gapped tier excludes cloud and picks fastest private target (sram-fast).
    assert pool.select_target(sovereign_tier="air_gapped") == sram_fast

    # Open circuit on sram-fast -> air-gapped falls back to sram-slow.
    for _ in range(3):
        pool.record_failure("sram-fast", "500")
    assert pool.select_target(sovereign_tier="air_gapped") == sram_slow

    snap = pool.snapshot()
    assert snap["sram-fast"]["circuit_status"] == "open"
    assert snap["sram-slow"]["ewma_latency_ms"] == 45.0
