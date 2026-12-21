"""Unit and integration tests for the Enterprise Scale Pack.

Covers:
- ``enterprise_store.py``: ``SQLiteBackend`` & ``PostgresBackend`` (mock driver)
  CRUD, WAL mode, SHA-256 audit-chain integrity and tamper detection,
  ``SlidingWindowRateLimiter`` enforcement & window reset, and factory env routing.
- ``oidc_auth.py``: HS256 JWT issuance & constant-time verification, expiry,
  not-before, tampered signature, wrong issuer/audience, ``OIDCConfig.from_env()``,
  and RBAC ``require_role()``.
- ``asgi_app.py``: direct ``asyncio.run(...)`` ASGI 3.0 tests for ``lifespan``,
  ``GET /api/health``, ``GET /api/enterprise/status``, ``GET /v1/models``,
  ``GET /api/presets``, ``GET /openapi.json``, ``GET /`` (200 HTML + security
  headers), and path-traversal protection.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

import pytest

from asgi_app import app as default_asgi_app
from asgi_app import create_asgi_app
from enterprise_store import (
    GENESIS_HASH,
    POSTGRES_SCHEMA_SQL,
    REDIS_SLIDING_WINDOW_LUA,
    InMemoryPostgresDriver,
    PostgresBackend,
    SlidingWindowRateLimiter,
    SQLiteBackend,
    StateBackend,
    create_enterprise_store,
)
from oidc_auth import (
    AuthContext,
    ForbiddenRoleError,
    InvalidClaimError,
    InvalidSignatureError,
    OIDCConfig,
    TokenExpiredError,
    TokenNotYetValidError,
    issue_hs256_jwt,
    require_role,
    verify_hs256_jwt,
)


# ---------------------------------------------------------------------------
# ASGI 3.0 zero-dependency test harness helpers
# ---------------------------------------------------------------------------


async def _asgi_http_request(
    asgi_app: Any,
    path: str,
    *,
    method: str = "GET",
    headers: list[tuple[bytes, bytes]] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "headers": headers or [],
    }
    sent: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    await asgi_app(scope, receive, send)

    start_msg = next(m for m in sent if m["type"] == "http.response.start")
    body = b"".join(
        m.get("body", b"") for m in sent if m["type"] == "http.response.body"
    )
    resp_headers = {
        k.decode("latin-1").lower(): v.decode("latin-1")
        for k, v in start_msg.get("headers", [])
    }
    return int(start_msg["status"]), resp_headers, body


async def _asgi_lifespan_cycle(asgi_app: Any) -> list[str]:
    scope = {"type": "lifespan", "asgi": {"version": "3.0"}}
    incoming = iter(
        [
            {"type": "lifespan.startup"},
            {"type": "lifespan.shutdown"},
        ]
    )
    outgoing: list[str] = []

    async def receive() -> dict[str, Any]:
        return next(incoming)

    async def send(message: dict[str, Any]) -> None:
        outgoing.append(str(message["type"]))

    await asgi_app(scope, receive, send)
    return outgoing


# ---------------------------------------------------------------------------
# 1. enterprise_store.py: SQLiteBackend
# ---------------------------------------------------------------------------


def test_sqlite_backend_crud_wal_and_audit_chain_tamper_detection(tmp_path: Path) -> None:
    db_file = tmp_path / "enterprise_test.sqlite"
    with SQLiteBackend(db_path=db_file) as backend:
        assert isinstance(backend, StateBackend)

        # CRUD put/get/overwrite/missing
        assert backend.get_record("tenants", "acme") is None
        saved = backend.put_record("tenants", "acme", {"tier": "enterprise", "cap": 5000})
        assert saved["value"] == {"tier": "enterprise", "cap": 5000}

        loaded = backend.get_record("tenants", "acme")
        assert loaded is not None
        assert loaded["value"]["tier"] == "enterprise"

        backend.put_record("tenants", "acme", {"tier": "sovereign", "cap": 9000})
        updated = backend.get_record("tenants", "acme")
        assert updated is not None
        assert updated["value"]["tier"] == "sovereign"

        # Health & WAL mode on disk
        health = backend.health()
        assert health["ok"] is True
        assert health["backend"] == "sqlite"
        assert health["journal_mode"] == "wal"
        assert health["record_count"] == 1

        # Audit chain append & verify
        e1 = backend.append_audit("alice", "deploy", {"env": "prod"}, tenant_id="acme")
        e2 = backend.append_audit("bob", "scale", {"replicas": 4}, tenant_id="acme")
        assert e1["prev_sha256"] == GENESIS_HASH
        assert e2["prev_sha256"] == e1["entry_sha256"]

        verified = backend.verify_audit_chain()
        assert verified["valid"] is True
        assert verified["count"] == 2
        assert verified["head_sha256"] == e2["entry_sha256"]
        assert verified["broken_index"] is None

        # Tamper directly with row 1 in SQLite and verify detection
        conn = sqlite3.connect(str(db_file))
        try:
            conn.execute(
                "UPDATE audit_chain SET payload_json = ? WHERE seq = ?",
                ('{"env":"tampered"}', e1["seq"]),
            )
            conn.commit()
        finally:
            conn.close()

        tampered = backend.verify_audit_chain()
        assert tampered["valid"] is False
        assert tampered["broken_index"] == 0
        assert "tamper" in str(tampered["error"]).lower()


# ---------------------------------------------------------------------------
# 2. enterprise_store.py: PostgresBackend (mock driver) & factory
# ---------------------------------------------------------------------------


def test_postgres_backend_schema_crud_and_audit_tamper_detection() -> None:
    # Verify full SQL DDL includes required enterprise tables
    for table_name in ("tenants", "telemetry_events", "audit_chain"):
        assert f"CREATE TABLE IF NOT EXISTS {table_name}" in POSTGRES_SCHEMA_SQL

    driver = InMemoryPostgresDriver()
    with PostgresBackend(
        dsn="postgresql://user:pass@pg-primary:5432/north_star",
        driver=driver,
    ) as backend:
        assert isinstance(backend, StateBackend)
        assert driver.schema_applied is True
        assert backend.driver_mode == "mock"

        # CRUD
        assert backend.get_record("routing", "policy-1") is None
        backend.put_record("routing", "policy-1", {"weight": 0.75, "region": "us-east"})
        rec = backend.get_record("routing", "policy-1")
        assert rec is not None
        assert rec["value"] == {"weight": 0.75, "region": "us-east"}

        # Health
        health = backend.health()
        assert health["ok"] is True
        assert health["backend"] == "postgres"
        assert health["record_count"] == 1

        # Audit chain + tamper detection
        a1 = backend.append_audit("svc-router", "policy_update", {"v": 1}, tenant_id="t1")
        a2 = backend.append_audit("svc-router", "policy_update", {"v": 2}, tenant_id="t1")
        assert a1["prev_sha256"] == GENESIS_HASH
        assert a2["prev_sha256"] == a1["entry_sha256"]

        ok_check = backend.verify_audit_chain()
        assert ok_check["valid"] is True
        assert ok_check["count"] == 2

        # Tamper with second audit entry in mock driver
        driver.audit_chain[1]["action"] = "policy_delete"
        bad_check = backend.verify_audit_chain()
        assert bad_check["valid"] is False
        assert bad_check["broken_index"] == 1


def test_create_enterprise_store_env_routing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("NORTH_STAR_POSTGRES_URL", raising=False)
    monkeypatch.delenv("NORTH_STAR_REDIS_URL", raising=False)
    monkeypatch.setenv("NORTH_STAR_SQLITE_PATH", str(tmp_path / "factory.sqlite"))

    bundle = create_enterprise_store()
    try:
        assert bundle.backend_mode == "sqlite"
        assert bundle.rate_limiter_mode == "in_memory"
        status = bundle.status()
        assert status["store_backend"] == "sqlite"
        assert status["store_health"]["ok"] is True
    finally:
        bundle.close()

    monkeypatch.setenv("NORTH_STAR_POSTGRES_URL", "postgresql://mock/north_star")
    pg_bundle = create_enterprise_store(
        postgres_driver=InMemoryPostgresDriver(),
    )
    try:
        assert pg_bundle.backend_mode == "postgres"
        assert pg_bundle.status()["store_health"]["ok"] is True
    finally:
        pg_bundle.close()


# ---------------------------------------------------------------------------
# 3. enterprise_store.py: SlidingWindowRateLimiter
# ---------------------------------------------------------------------------


def test_sliding_window_rate_limiter_enforcement_and_window_reset() -> None:
    assert "ZREMRANGEBYSCORE" in REDIS_SLIDING_WINDOW_LUA
    assert "ZCARD" in REDIS_SLIDING_WINDOW_LUA

    now = [1000.0]
    limiter = SlidingWindowRateLimiter(redis_url="", clock=lambda: now[0])
    assert limiter.mode == "in_memory"

    # Limit 3 requests per 10 seconds
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (True, 2)
    now[0] += 1.0
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (True, 1)
    now[0] += 1.0
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (True, 0)
    # 4th request within window must be rejected
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (False, 0)

    # Independent key is unaffected
    assert limiter.allow("tenant-b", limit=3, window_sec=10.0) == (True, 2)

    # Advance past the first request's 10s window -> 1 slot opens
    now[0] = 1010.5
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (True, 0)
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (False, 0)

    # Advance past entire window -> full capacity restored
    now[0] = 1025.0
    assert limiter.allow("tenant-a", limit=3, window_sec=10.0) == (True, 2)


def test_sliding_window_rate_limiter_mock_redis_client() -> None:
    calls: list[tuple[Any, ...]] = []

    class FakeRedisClient:
        def eval(self, script: str, numkeys: int, *args: Any) -> list[int]:
            calls.append((script, numkeys, args))
            return [1, 4]

    limiter = SlidingWindowRateLimiter(redis_client=FakeRedisClient(), clock=lambda: 500.0)
    assert limiter.mode == "redis"
    allowed, remaining = limiter.allow("tenant-r", limit=5, window_sec=60.0)
    assert (allowed, remaining) == (True, 4)
    assert len(calls) == 1
    assert calls[0][0] == REDIS_SLIDING_WINDOW_LUA
    assert calls[0][1] == 1


# ---------------------------------------------------------------------------
# 4. oidc_auth.py: HS256 JWT, claims, OIDCConfig, RBAC
# ---------------------------------------------------------------------------


def test_oidc_hs256_valid_token_and_rbac() -> None:
    secret = "super-secret-enterprise-signing-key"
    now = 1_750_000_000
    token = issue_hs256_jwt(
        {
            "sub": "user-42",
            "tenant_id": "acme-corp",
            "role": "admin",
            "iss": "https://sso.northstar.example",
            "aud": "north-star-api",
            "scope": "read write audit",
            "nbf": now - 5,
            "exp": now + 300,
        },
        secret,
        now=now,
    )

    ctx = verify_hs256_jwt(
        token,
        secret,
        expected_issuer="https://sso.northstar.example",
        expected_audience="north-star-api",
        now=now,
    )
    assert isinstance(ctx, AuthContext)
    assert ctx.subject == "user-42"
    assert ctx.tenant_id == "acme-corp"
    assert ctx.role == "admin"
    assert ctx.issuer == "https://sso.northstar.example"
    assert ctx.scopes == ("read", "write", "audit")

    # RBAC role check
    assert require_role(ctx, {"admin", "operator"}) is ctx
    with pytest.raises(ForbiddenRoleError):
        require_role(ctx, {"auditor"})


def test_oidc_hs256_rejects_expired_nbf_tampered_issuer_audience() -> None:
    secret = "signing-key-2026"
    base_now = 1_750_000_000

    # Expired token (beyond default 30s clock skew)
    expired_tok = issue_hs256_jwt(
        {"sub": "u1", "exp": base_now - 120},
        secret,
        now=base_now - 200,
    )
    with pytest.raises(TokenExpiredError):
        verify_hs256_jwt(expired_tok, secret, now=base_now)

    # Not-yet-valid token (nbf in future beyond clock skew)
    future_tok = issue_hs256_jwt(
        {"sub": "u1", "nbf": base_now + 120, "exp": base_now + 600},
        secret,
        now=base_now,
    )
    with pytest.raises(TokenNotYetValidError):
        verify_hs256_jwt(future_tok, secret, now=base_now)

    # Tampered signature
    valid_tok = issue_hs256_jwt(
        {
            "sub": "u1",
            "iss": "https://idp.good",
            "aud": "api-good",
            "exp": base_now + 300,
        },
        secret,
        now=base_now,
    )
    header_b64, payload_b64, sig_b64 = valid_tok.split(".")
    flipped = ("A" if sig_b64[0] != "A" else "B") + sig_b64[1:]
    tampered_tok = f"{header_b64}.{payload_b64}.{flipped}"
    with pytest.raises(InvalidSignatureError):
        verify_hs256_jwt(tampered_tok, secret, now=base_now)

    # Wrong secret
    with pytest.raises(InvalidSignatureError):
        verify_hs256_jwt(valid_tok, "wrong-secret", now=base_now)

    # Wrong issuer
    with pytest.raises(InvalidClaimError):
        verify_hs256_jwt(valid_tok, secret, expected_issuer="https://idp.other", now=base_now)

    # Wrong audience
    with pytest.raises(InvalidClaimError):
        verify_hs256_jwt(valid_tok, secret, expected_audience="api-other", now=base_now)


def test_oidc_config_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NORTH_STAR_OIDC_ISSUER", "https://auth.corp.local")
    monkeypatch.setenv("NORTH_STAR_OIDC_AUDIENCE", "inference-north-star")
    monkeypatch.setenv("NORTH_STAR_OIDC_JWKS_URL", "https://auth.corp.local/.well-known/jwks.json")
    monkeypatch.setenv("NORTH_STAR_JWT_SECRET", "env-secret-123")

    cfg = OIDCConfig.from_env()
    assert cfg.issuer == "https://auth.corp.local"
    assert cfg.audience == "inference-north-star"
    assert cfg.jwks_url == "https://auth.corp.local/.well-known/jwks.json"
    assert cfg.jwt_secret == "env-secret-123"
    assert cfg.enabled is True
    assert cfg.mode == "oidc_jwks+hs256"

    tok = issue_hs256_jwt(
        {
            "sub": "svc-account",
            "iss": cfg.issuer,
            "aud": cfg.audience,
            "role": "tenant",
            "exp": int(time.time()) + 120,
        },
        cfg.jwt_secret,
    )
    ctx = cfg.authenticate_header(f"Bearer {tok}")
    assert ctx.subject == "svc-account"
    assert ctx.role == "tenant"


# ---------------------------------------------------------------------------
# 5. asgi_app.py: Direct asyncio.run(...) ASGI 3.0 tests
# ---------------------------------------------------------------------------


def test_asgi_lifespan_and_endpoints(tmp_path: Path) -> None:
    bundle = create_enterprise_store(sqlite_path=tmp_path / "asgi.sqlite")
    oidc = OIDCConfig(
        issuer="https://sso.northstar.test",
        audience="north-star",
        jwt_secret="asgi-test-secret",
    )
    test_app = create_asgi_app(store_bundle=bundle, oidc_config=oidc)

    async def _run_all() -> None:
        # 1. Lifespan startup & shutdown
        events = await _asgi_lifespan_cycle(test_app)
        assert events == ["lifespan.startup.complete", "lifespan.shutdown.complete"]

        # 2. GET /api/health
        status, headers, body = await _asgi_http_request(test_app, "/api/health")
        assert status == 200
        assert "application/json" in headers["content-type"]
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        health_payload = json.loads(body.decode("utf-8"))
        assert isinstance(health_payload, dict)

        # 3. GET /api/enterprise/status
        status, headers, body = await _asgi_http_request(test_app, "/api/enterprise/status")
        assert status == 200
        ent = json.loads(body.decode("utf-8"))
        assert ent["status"] == "ok"
        assert ent["asgi_version"] == "3.0"
        assert ent["store_backend"] == "sqlite"
        assert ent["oidc_mode"] == "hs256_jwt"
        assert ent["rate_limiter_mode"] == "in_memory"
        assert ent["measured_on_silicon"] is False

        # 4. GET /v1/models
        status, _, body = await _asgi_http_request(test_app, "/v1/models")
        assert status == 200
        models = json.loads(body.decode("utf-8"))
        assert models["object"] == "list"
        assert isinstance(models["data"], list)

        # 5. GET /api/presets & GET /openapi.json
        status, _, body = await _asgi_http_request(test_app, "/api/presets")
        assert status == 200
        assert "presets" in json.loads(body.decode("utf-8"))

        status, _, body = await _asgi_http_request(test_app, "/openapi.json")
        assert status == 200
        assert "openapi" in json.loads(body.decode("utf-8"))

        # 6. GET / (200 HTML + security headers)
        status, headers, body = await _asgi_http_request(test_app, "/")
        assert status == 200
        assert "text/html" in headers["content-type"]
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        assert b"<html" in body.lower() or b"<!doctype html" in body.lower()

        # 7. Path traversal blocked
        status, _, _ = await _asgi_http_request(test_app, "/assets/../../server.py")
        assert status == 404

    try:
        asyncio.run(_run_all())
    finally:
        bundle.close()


def test_default_module_level_asgi_app_health() -> None:
    status, headers, body = asyncio.run(_asgi_http_request(default_asgi_app, "/api/health"))
    assert status == 200
    assert headers["x-content-type-options"] == "nosniff"
    assert isinstance(json.loads(body.decode("utf-8")), dict)
