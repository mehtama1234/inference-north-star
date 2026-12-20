"""End-to-end tests for server.py APIKeyAuth and TokenBucketRateLimiter guards."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import server
from security_middleware import APIKeyAuth, TokenBucketRateLimiter
from server import NorthStarHandler


def _start_server() -> tuple[ThreadingHTTPServer, int, urllib.request.OpenerDirector]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    return httpd, port, opener


def _chat_request(port: int, headers: dict[str, str] | None = None) -> urllib.request.Request:
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    payload = {
        "model": "gpt-oss-120b",
        "messages": [{"role": "user", "content": "ping"}],
    }
    return urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=req_headers,
        method="POST",
    )


def test_auth_guard_enforces_bearer_token_and_exempts_health(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    auth = APIKeyAuth(
        keys={"ns-secret-token": ("tenant-alpha", "tenant")},
        require_auth=True,
    )
    monkeypatch.setattr(server, "AUTH_GUARD", auth)
    monkeypatch.setattr(server, "RATE_LIMITER", None)

    httpd, port, opener = _start_server()
    try:
        # 1. Exempt health endpoint remains 200 without auth
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
            assert resp.status == 200

        # 2. Unauthenticated POST /v1/chat/completions returns 401
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            opener.open(_chat_request(port), timeout=5)
        assert exc_info.value.code == 401
        body = json.loads(exc_info.value.read().decode("utf-8"))
        assert body["error"] == "UNAUTHORIZED"

        # 3. Invalid Bearer token also returns 401
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            opener.open(
                _chat_request(port, headers={"Authorization": "Bearer wrong-token"}),
                timeout=5,
            )
        assert exc_info.value.code == 401

        # 4. Valid Bearer token returns 200
        with opener.open(
            _chat_request(port, headers={"Authorization": "Bearer ns-secret-token"}),
            timeout=5,
        ) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert "choices" in data
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_rate_limiter_returns_429_and_retry_after_on_burst(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    auth = APIKeyAuth(
        keys={"ns-burst-token": ("tenant-burst", "tenant")},
        require_auth=True,
    )
    limiter = TokenBucketRateLimiter(rate_per_sec=0.1, burst=2)
    monkeypatch.setattr(server, "AUTH_GUARD", auth)
    monkeypatch.setattr(server, "RATE_LIMITER", limiter)

    httpd, port, opener = _start_server()
    try:
        headers = {"Authorization": "Bearer ns-burst-token"}

        # First 2 requests consume the burst capacity and succeed
        for _ in range(2):
            with opener.open(_chat_request(port, headers=headers), timeout=5) as resp:
                assert resp.status == 200

        # 3rd immediate request exceeds the bucket -> 429 + Retry-After
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            opener.open(_chat_request(port, headers=headers), timeout=5)
        assert exc_info.value.code == 429
        retry_after_hdr = exc_info.value.headers.get("Retry-After")
        assert retry_after_hdr is not None
        assert float(retry_after_hdr) >= 1.0
        body = json.loads(exc_info.value.read().decode("utf-8"))
        assert body["error"] == "RATE_LIMIT_EXCEEDED"
        assert body["retry_after_s"] > 0.0

        # Exempt /api/health still returns 200 even after tenant is rate-limited
        with opener.open(f"http://127.0.0.1:{port}/api/health", timeout=5) as resp:
            assert resp.status == 200
    finally:
        httpd.shutdown()
        httpd.server_close()
