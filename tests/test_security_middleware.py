"""Pytest suite for security_middleware (RBAC, rate limiting, headers, audit chain)."""

from __future__ import annotations

import json
import sys
import threading
from pathlib import Path

import pytest

# Ensure project root is importable regardless of pytest invocation directory.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from security_middleware import (
    GENESIS_HASH,
    SECURITY_HEADERS,
    APIKeyAuth,
    HashChainedAuditLogger,
    TokenBucketRateLimiter,
    apply_security_headers,
    verify_chain,
)


# ---------------------------------------------------------------------------
# Security Headers
# ---------------------------------------------------------------------------


class TestSecurityHeaders:
    def test_required_security_headers_present(self) -> None:
        assert SECURITY_HEADERS["X-Content-Type-Options"] == "nosniff"
        assert SECURITY_HEADERS["X-Frame-Options"] == "DENY"
        assert SECURITY_HEADERS["Referrer-Policy"] == "no-referrer"

    def test_apply_security_headers_non_mutating(self) -> None:
        original = {"Content-Type": "application/json"}
        merged = apply_security_headers(original)
        assert original == {"Content-Type": "application/json"}
        assert merged["Content-Type"] == "application/json"
        for k, v in SECURITY_HEADERS.items():
            assert merged[k] == v


# ---------------------------------------------------------------------------
# APIKeyAuth & RBAC
# ---------------------------------------------------------------------------


class TestAPIKeyAuth:
    def test_disabled_by_default_allows_unauthenticated(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("NORTH_STAR_REQUIRE_AUTH", raising=False)
        monkeypatch.delenv("NORTH_STAR_API_KEYS", raising=False)
        auth = APIKeyAuth()
        assert auth.enabled is False
        assert auth.authenticate(None) == ("anonymous", "admin")
        ok, identity, status, _ = auth.authorize(None, action="write")
        assert ok is True
        assert identity == ("anonymous", "admin")
        assert status == 200

    def test_env_flag_enables_enforcement(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("NORTH_STAR_REQUIRE_AUTH", "1")
        monkeypatch.setenv(
            "NORTH_STAR_API_KEYS",
            "tok-admin:ops:admin,tok-tenant:acme:tenant,tok-audit:sec:auditor",
        )
        auth = APIKeyAuth()
        assert auth.enabled is True
        assert auth.authenticate(None) is None
        assert auth.authenticate("Bearer tok-admin") == ("ops", "admin")
        assert auth.authenticate("bearer tok-tenant") == ("acme", "tenant")
        assert auth.authenticate("Bearer tok-audit") == ("sec", "auditor")

    def test_env_json_keys_loading(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("NORTH_STAR_REQUIRE_AUTH", "1")
        monkeypatch.setenv(
            "NORTH_STAR_API_KEYS",
            json.dumps({"k1": ["t1", "tenant"], "k2": ["root", "admin"]}),
        )
        auth = APIKeyAuth()
        assert auth.authenticate("Bearer k1") == ("t1", "tenant")
        assert auth.authenticate("Bearer k2") == ("root", "admin")

    def test_explicit_keys_enable_enforcement(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("NORTH_STAR_REQUIRE_AUTH", raising=False)
        auth = APIKeyAuth(
            keys={
                "secret-admin": ("platform", "admin"),
                "secret-acme": ("acme", "tenant"),
                "secret-audit": ("compliance", "auditor"),
            }
        )
        assert auth.enabled is True
        assert auth.authenticate(None) is None
        assert auth.authenticate("Basic dXNlcjpwYXNz") is None
        assert auth.authenticate("Bearer ") is None
        assert auth.authenticate("Bearer wrong-token") is None
        assert auth.authenticate("Bearer secret-acme") == ("acme", "tenant")

    def test_rbac_role_permissions_and_tenant_isolation(self) -> None:
        auth = APIKeyAuth(
            keys={
                "adm": ("platform", "admin"),
                "ten-a": ("tenant-a", "tenant"),
                "aud": ("compliance", "auditor"),
            }
        )

        # Unauthenticated -> 401
        ok, ident, status, _ = auth.authorize(None, action="read")
        assert (ok, ident, status) == (False, None, 401)

        # Admin: full access across tenants
        for action in ("read", "write", "audit", "admin"):
            ok, ident, status, _ = auth.authorize(
                "Bearer adm", action=action, target_tenant_id="tenant-a"
            )
            assert ok is True
            assert ident == ("platform", "admin")
            assert status == 200

        # Tenant: read/write own tenant, denied audit/admin and other tenants
        ok, _, status, _ = auth.authorize(
            "Bearer ten-a", action="write", target_tenant_id="tenant-a"
        )
        assert (ok, status) == (True, 200)

        ok, _, status, _ = auth.authorize(
            "Bearer ten-a", action="read", target_tenant_id="tenant-b"
        )
        assert (ok, status) == (False, 403)

        ok, _, status, _ = auth.authorize("Bearer ten-a", action="audit")
        assert (ok, status) == (False, 403)

        # Auditor: read & audit allowed, write denied
        ok, _, status, _ = auth.authorize("Bearer aud", action="audit")
        assert (ok, status) == (True, 200)

        ok, _, status, _ = auth.authorize("Bearer aud", action="write")
        assert (ok, status) == (False, 403)

        # Explicit allowed_roles check
        ok, _, status, _ = auth.authorize(
            "Bearer aud", allowed_roles=("admin", "auditor")
        )
        assert (ok, status) == (True, 200)
        ok, _, status, _ = auth.authorize(
            "Bearer ten-a", allowed_roles=("admin", "auditor")
        )
        assert (ok, status) == (False, 403)

    def test_invalid_role_and_key_revocation(self) -> None:
        with pytest.raises(ValueError, match="Invalid role"):
            APIKeyAuth(keys={"k": ("t", "superuser")})

        auth = APIKeyAuth(keys={"tok1": ("t1", "tenant")})
        assert auth.authenticate("Bearer tok1") == ("t1", "tenant")
        assert auth.revoke_key("tok1") is True
        assert auth.revoke_key("tok1") is False
        assert auth.authenticate("Bearer tok1") is None


# ---------------------------------------------------------------------------
# TokenBucketRateLimiter
# ---------------------------------------------------------------------------


class _FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class TestTokenBucketRateLimiter:
    def test_burst_and_rejection_with_retry_after(self) -> None:
        clock = _FakeClock()
        limiter = TokenBucketRateLimiter(rate_per_sec=2.0, burst=3, clock=clock)

        # First 3 requests consume the full burst
        for _ in range(3):
            allowed, retry_after = limiter.allow("tenant-a")
            assert allowed is True
            assert retry_after == 0.0

        # 4th request at same instant is rejected; 1 token @ 2/sec => 0.5s
        allowed, retry_after = limiter.allow("tenant-a")
        assert allowed is False
        assert retry_after == pytest.approx(0.5, rel=1e-6)

        # Advance 0.25s => still short by 0.5 tokens => retry_after 0.25s
        clock.advance(0.25)
        allowed, retry_after = limiter.allow("tenant-a")
        assert allowed is False
        assert retry_after == pytest.approx(0.25, rel=1e-6)

        # Advance another 0.25s => 1 token available
        clock.advance(0.25)
        allowed, retry_after = limiter.allow("tenant-a")
        assert allowed is True
        assert retry_after == 0.0

    def test_per_key_isolation_and_burst_cap(self) -> None:
        clock = _FakeClock()
        limiter = TokenBucketRateLimiter(rate_per_sec=10.0, burst=2, clock=clock)

        assert limiter.allow("key-1") == (True, 0.0)
        assert limiter.allow("key-1") == (True, 0.0)
        assert limiter.allow("key-1")[0] is False

        # Independent key-2 still has full burst
        assert limiter.allow("key-2") == (True, 0.0)

        # Long idle period caps refill at burst=2
        clock.advance(60.0)
        assert limiter.remaining("key-1") == pytest.approx(2.0)

    def test_invalid_arguments(self) -> None:
        with pytest.raises(ValueError):
            TokenBucketRateLimiter(rate_per_sec=0, burst=5)
        with pytest.raises(ValueError):
            TokenBucketRateLimiter(rate_per_sec=5, burst=0)
        limiter = TokenBucketRateLimiter(rate_per_sec=5, burst=2)
        with pytest.raises(ValueError):
            limiter.allow("k", cost=0)

    def test_thread_safety_exact_burst_admission(self) -> None:
        clock = _FakeClock()
        burst = 10
        limiter = TokenBucketRateLimiter(
            rate_per_sec=1.0, burst=burst, clock=clock
        )
        results: list[bool] = []
        results_lock = threading.Lock()
        barrier = threading.Barrier(25)

        def worker() -> None:
            barrier.wait()
            allowed, _ = limiter.allow("shared-key")
            with results_lock:
                results.append(allowed)

        threads = [threading.Thread(target=worker) for _ in range(25)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert results.count(True) == burst
        assert results.count(False) == 15


# ---------------------------------------------------------------------------
# HashChainedAuditLogger & verify_chain
# ---------------------------------------------------------------------------


class TestHashChainedAuditLogger:
    def test_chain_creation_and_verification(self, tmp_path: Path) -> None:
        audit_file = tmp_path / "evidence" / "audit_trail.jsonl"
        logger = HashChainedAuditLogger(audit_file)

        e1 = logger.log(
            tenant_id="acme",
            method="POST",
            path="/v1/infer",
            status=200,
            request_id="req-1",
        )
        e2 = logger.log(
            tenant_id="acme",
            method="GET",
            path="/v1/metrics",
            status=200,
            request_id="req-2",
        )
        e3 = logger.log(
            tenant_id="beta",
            method="DELETE",
            path="/v1/models/x",
            status=403,
            request_id="req-3",
        )

        # Verify required fields and hash linkage
        for entry in (e1, e2, e3):
            for field in (
                "ts",
                "request_id",
                "tenant_id",
                "method",
                "path",
                "status",
                "prev_sha256",
                "entry_sha256",
            ):
                assert field in entry

        assert e1["prev_sha256"] == GENESIS_HASH
        assert e2["prev_sha256"] == e1["entry_sha256"]
        assert e3["prev_sha256"] == e2["entry_sha256"]

        report = verify_chain(audit_file)
        assert report["valid"] is True
        assert report["entries"] == 3
        assert report["tampered_line"] is None
        assert report["error"] is None
        assert report["head_sha256"] == e3["entry_sha256"]
        assert HashChainedAuditLogger.verify_chain(audit_file) == report

    def test_resume_existing_chain_across_restarts(
        self, tmp_path: Path
    ) -> None:
        audit_file = tmp_path / "audit_trail.jsonl"
        logger1 = HashChainedAuditLogger(audit_file)
        first = logger1.log(
            tenant_id="t1", method="GET", path="/health", status=200
        )

        logger2 = HashChainedAuditLogger(audit_file)
        second = logger2.log(
            tenant_id="t1", method="POST", path="/v1/infer", status=201
        )
        assert second["prev_sha256"] == first["entry_sha256"]

        report = verify_chain(audit_file)
        assert report["valid"] is True
        assert report["entries"] == 2

    def test_detects_modified_field_tampering(self, tmp_path: Path) -> None:
        audit_file = tmp_path / "audit_trail.jsonl"
        logger = HashChainedAuditLogger(audit_file)
        for i in range(4):
            logger.log(
                tenant_id=f"t{i}",
                method="POST",
                path=f"/v1/job/{i}",
                status=200,
            )

        # Tamper with line 2 (change status 200 -> 500)
        lines = audit_file.read_text(encoding="utf-8").splitlines()
        tampered = json.loads(lines[1])
        tampered["status"] = 500
        lines[1] = json.dumps(tampered, sort_keys=True)
        audit_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

        report = verify_chain(audit_file)
        assert report["valid"] is False
        assert report["tampered_line"] == 2
        assert "entry_sha256" in report["error"]

    def test_detects_deleted_line_broken_link(self, tmp_path: Path) -> None:
        audit_file = tmp_path / "audit_trail.jsonl"
        logger = HashChainedAuditLogger(audit_file)
        for i in range(3):
            logger.log(
                tenant_id="t1", method="GET", path=f"/r/{i}", status=200
            )

        # Delete line 2 -> line 3 (now line 2) has broken prev_sha256
        lines = audit_file.read_text(encoding="utf-8").splitlines()
        del lines[1]
        audit_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

        report = verify_chain(audit_file)
        assert report["valid"] is False
        assert report["tampered_line"] == 2
        assert "prev_sha256" in report["error"]

    def test_detects_corrupt_json_and_missing_file(
        self, tmp_path: Path
    ) -> None:
        missing = tmp_path / "does_not_exist.jsonl"
        report_missing = verify_chain(missing)
        assert report_missing["valid"] is False
        assert report_missing["entries"] == 0

        empty = tmp_path / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        report_empty = verify_chain(empty)
        assert report_empty["valid"] is True
        assert report_empty["entries"] == 0
        assert report_empty["head_sha256"] == GENESIS_HASH

        corrupt = tmp_path / "corrupt.jsonl"
        corrupt.write_text("{not valid json\n", encoding="utf-8")
        report_corrupt = verify_chain(corrupt)
        assert report_corrupt["valid"] is False
        assert report_corrupt["tampered_line"] == 1

    def test_thread_safe_concurrent_audit_logging(
        self, tmp_path: Path
    ) -> None:
        audit_file = tmp_path / "concurrent_audit.jsonl"
        logger = HashChainedAuditLogger(audit_file)
        num_threads = 8
        entries_per_thread = 15

        def worker(tid: int) -> None:
            for j in range(entries_per_thread):
                logger.log(
                    tenant_id=f"tenant-{tid}",
                    method="POST",
                    path=f"/v1/infer/{j}",
                    status=200,
                )

        threads = [
            threading.Thread(target=worker, args=(i,))
            for i in range(num_threads)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        report = verify_chain(audit_file)
        assert report["valid"] is True
        assert report["entries"] == num_threads * entries_per_thread
