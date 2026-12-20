"""Zero-dependency production security and tamper-evident audit middleware.

Built exclusively on the Python 3.12 standard library. Provides:
- ``SECURITY_HEADERS``: Standard HTTP hardening response headers.
- ``APIKeyAuth``: Constant-time Bearer token RBAC authentication
  (``admin``, ``tenant``, ``auditor``) with opt-in enforcement via
  ``NORTH_STAR_REQUIRE_AUTH=1`` or explicit key registration.
- ``TokenBucketRateLimiter``: Thread-safe per-key token bucket rate limiter.
- ``HashChainedAuditLogger`` & ``verify_chain``: Thread-safe, tamper-evident
  SHA-256 hash-chained JSONL audit logger and verifier.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import threading
import time
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

__all__ = [
    "GENESIS_HASH",
    "ROLE_PERMISSIONS",
    "SECURITY_HEADERS",
    "VALID_ROLES",
    "APIKeyAuth",
    "HashChainedAuditLogger",
    "TokenBucketRateLimiter",
    "apply_security_headers",
    "verify_chain",
]

SECURITY_HEADERS: dict[str, str] = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}

VALID_ROLES: frozenset[str] = frozenset({"admin", "tenant", "auditor"})

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "admin": frozenset({"read", "write", "audit", "admin"}),
    "tenant": frozenset({"read", "write"}),
    "auditor": frozenset({"read", "audit"}),
}

GENESIS_HASH: str = "0" * 64

_REQUIRED_AUDIT_FIELDS: frozenset[str] = frozenset(
    {
        "ts",
        "request_id",
        "tenant_id",
        "method",
        "path",
        "status",
        "prev_sha256",
        "entry_sha256",
    }
)


def apply_security_headers(headers: dict[str, str]) -> dict[str, str]:
    """Return a copy of ``headers`` merged with ``SECURITY_HEADERS``."""
    merged = dict(headers)
    merged.update(SECURITY_HEADERS)
    return merged


def _env_truthy(name: str) -> bool:
    return os.environ.get(name, "").strip().lower() in {"1", "true", "yes", "on"}


def _parse_env_keys(raw: str) -> dict[str, tuple[str, str]]:
    """Parse ``NORTH_STAR_API_KEYS`` as JSON or comma-separated ``key:tenant:role``."""
    raw = raw.strip()
    if not raw:
        return {}
    if raw.startswith("{"):
        parsed = json.loads(raw)
        if not isinstance(parsed, dict):
            raise ValueError("NORTH_STAR_API_KEYS JSON must be an object")
        result: dict[str, tuple[str, str]] = {}
        for token, identity in parsed.items():
            if not isinstance(identity, (list, tuple)) or len(identity) != 2:
                raise ValueError(
                    f"Invalid identity for token {token!r}; expected [tenant_id, role]"
                )
            result[str(token)] = (str(identity[0]), str(identity[1]))
        return result

    result = {}
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        parts = item.split(":")
        if len(parts) != 3:
            raise ValueError(
                "NORTH_STAR_API_KEYS entries must follow 'token:tenant_id:role'"
            )
        token, tenant_id, role = (p.strip() for p in parts)
        result[token] = (tenant_id, role)
    return result


class APIKeyAuth:
    """Bearer-token RBAC authenticator mapping tokens to ``(tenant_id, role)``.

    Enforcement is disabled by default so existing unauthenticated callers and
    tests continue to work seamlessly. Enforcement activates automatically when:
    - ``require_auth=True`` is passed, OR
    - ``keys`` are explicitly passed (non-empty), OR
    - ``NORTH_STAR_REQUIRE_AUTH=1`` is set in the environment.
    """

    def __init__(
        self,
        keys: Mapping[str, tuple[str, str]] | None = None,
        *,
        require_auth: bool | None = None,
        default_identity: tuple[str, str] = ("anonymous", "admin"),
    ) -> None:
        self._lock = threading.RLock()
        self._keys: dict[str, tuple[str, str]] = {}

        if default_identity[1] not in VALID_ROLES:
            raise ValueError(
                f"Invalid default role {default_identity[1]!r}; "
                f"must be one of {sorted(VALID_ROLES)}"
            )
        self._default_identity = default_identity

        explicit_keys_provided = keys is not None and len(keys) > 0
        source_keys: Mapping[str, tuple[str, str]]
        if keys is not None:
            source_keys = keys
        else:
            env_raw = os.environ.get("NORTH_STAR_API_KEYS", "")
            source_keys = _parse_env_keys(env_raw) if env_raw.strip() else {}

        for token, (tenant_id, role) in source_keys.items():
            self.register_key(token, tenant_id, role)

        if require_auth is not None:
            self._require_auth = bool(require_auth)
        else:
            self._require_auth = explicit_keys_provided or _env_truthy(
                "NORTH_STAR_REQUIRE_AUTH"
            )

    @property
    def enabled(self) -> bool:
        """Return True if authentication is enforced."""
        return self._require_auth

    def register_key(self, token: str, tenant_id: str, role: str) -> None:
        """Register or update a Bearer token mapped to ``(tenant_id, role)``."""
        if not token or not token.strip():
            raise ValueError("API token must be a non-empty string")
        if not tenant_id or not tenant_id.strip():
            raise ValueError("tenant_id must be a non-empty string")
        if role not in VALID_ROLES:
            raise ValueError(
                f"Invalid role {role!r}; must be one of {sorted(VALID_ROLES)}"
            )
        with self._lock:
            self._keys[token] = (tenant_id, role)

    def revoke_key(self, token: str) -> bool:
        """Remove a token from the registry. Returns True if it existed."""
        with self._lock:
            return self._keys.pop(token, None) is not None

    @staticmethod
    def extract_bearer_token(authorization_header: str | None) -> str | None:
        """Extract the token from an ``Authorization: Bearer <token>`` header."""
        if not authorization_header:
            return None
        parts = authorization_header.strip().split(None, 1)
        if len(parts) != 2 or parts[0].lower() != "bearer":
            return None
        token = parts[1].strip()
        return token if token else None

    def _lookup(self, candidate: str) -> tuple[str, str] | None:
        """Constant-time token lookup across all registered keys."""
        matched: tuple[str, str] | None = None
        with self._lock:
            items = list(self._keys.items())
        for stored_token, identity in items:
            if hmac.compare_digest(candidate, stored_token):
                matched = identity
        return matched

    def authenticate(
        self, authorization_header: str | None
    ) -> tuple[str, str] | None:
        """Authenticate a request header and return ``(tenant_id, role)`` or ``None``.

        When enforcement is disabled, a valid Bearer token still resolves to
        its registered identity; missing/unrecognized tokens fall back to
        ``default_identity``.
        """
        token = self.extract_bearer_token(authorization_header)
        if token is not None:
            identity = self._lookup(token)
            if identity is not None:
                return identity
            if self._require_auth:
                return None
            return self._default_identity

        if not self._require_auth:
            return self._default_identity
        return None

    def authorize(
        self,
        authorization_header: str | None,
        *,
        allowed_roles: Iterable[str] | None = None,
        action: str | None = None,
        target_tenant_id: str | None = None,
    ) -> tuple[bool, tuple[str, str] | None, int, str]:
        """Authenticate and enforce RBAC and tenant-isolation rules.

        Returns ``(allowed, identity, http_status, reason)``.
        """
        identity = self.authenticate(authorization_header)
        if identity is None:
            return (False, None, 401, "Unauthorized: valid Bearer token required")

        tenant_id, role = identity

        if allowed_roles is not None:
            allowed_set = set(allowed_roles)
            if role not in allowed_set:
                return (
                    False,
                    identity,
                    403,
                    f"Forbidden: role {role!r} not in allowed roles",
                )

        if action is not None and not self.has_permission(role, action):
            return (
                False,
                identity,
                403,
                f"Forbidden: role {role!r} lacks permission {action!r}",
            )

        if (
            target_tenant_id is not None
            and role == "tenant"
            and tenant_id != target_tenant_id
        ):
            return (
                False,
                identity,
                403,
                f"Forbidden: tenant {tenant_id!r} cannot access {target_tenant_id!r}",
            )

        return (True, identity, 200, "OK")

    @staticmethod
    def has_permission(role: str, action: str) -> bool:
        """Return True if ``role`` is granted ``action``."""
        return action in ROLE_PERMISSIONS.get(role, frozenset())


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


class TokenBucketRateLimiter:
    """Thread-safe per-key token bucket rate limiter."""

    def __init__(
        self,
        rate_per_sec: float,
        burst: int | float,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if rate_per_sec <= 0:
            raise ValueError("rate_per_sec must be positive")
        if burst <= 0:
            raise ValueError("burst must be positive")
        self._rate = float(rate_per_sec)
        self._burst = float(burst)
        self._clock = clock
        self._lock = threading.Lock()
        self._buckets: dict[str, _Bucket] = {}

    @property
    def rate_per_sec(self) -> float:
        return self._rate

    @property
    def burst(self) -> float:
        return self._burst

    def allow(self, key: str, cost: float = 1.0) -> tuple[bool, float]:
        """Attempt to consume ``cost`` tokens for ``key``.

        Returns ``(allowed, retry_after_s)``. When ``allowed`` is True,
        ``retry_after_s`` is ``0.0``.
        """
        if cost <= 0:
            raise ValueError("cost must be positive")
        if cost > self._burst:
            return (False, (cost - self._burst) / self._rate)

        now = self._clock()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = _Bucket(tokens=self._burst, last_refill=now)
                self._buckets[key] = bucket
            else:
                elapsed = max(0.0, now - bucket.last_refill)
                bucket.tokens = min(
                    self._burst, bucket.tokens + elapsed * self._rate
                )
                bucket.last_refill = now

            if bucket.tokens >= cost:
                bucket.tokens -= cost
                return (True, 0.0)

            deficit = cost - bucket.tokens
            retry_after_s = deficit / self._rate
            return (False, retry_after_s)

    def remaining(self, key: str) -> float:
        """Return currently available tokens for ``key`` without consuming."""
        now = self._clock()
        with self._lock:
            bucket = self._buckets.get(key)
            if bucket is None:
                return self._burst
            elapsed = max(0.0, now - bucket.last_refill)
            return min(self._burst, bucket.tokens + elapsed * self._rate)

    def reset(self, key: str | None = None) -> None:
        """Reset rate-limit state for one key or all keys."""
        with self._lock:
            if key is None:
                self._buckets.clear()
            else:
                self._buckets.pop(key, None)


def _canonical_hash(payload: Mapping[str, Any]) -> str:
    """Compute SHA-256 hex digest over canonical JSON of ``payload``."""
    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()


class HashChainedAuditLogger:
    """Thread-safe JSONL audit logger with SHA-256 tamper-evident hash chaining."""

    def __init__(
        self, path: str | Path = Path("evidence/audit_trail.jsonl")
    ) -> None:
        self._path = Path(path)
        self._lock = threading.Lock()
        self._last_hash = self._load_tail_hash()

    @property
    def path(self) -> Path:
        return self._path

    @property
    def head_sha256(self) -> str:
        with self._lock:
            return self._last_hash

    def _load_tail_hash(self) -> str:
        if not self._path.exists():
            return GENESIS_HASH
        last_line = ""
        with self._path.open("r", encoding="utf-8") as fh:
            for line in fh:
                stripped = line.strip()
                if stripped:
                    last_line = stripped
        if not last_line:
            return GENESIS_HASH
        try:
            entry = json.loads(last_line)
        except json.JSONDecodeError:
            return GENESIS_HASH
        tail_hash = entry.get("entry_sha256")
        return str(tail_hash) if isinstance(tail_hash, str) else GENESIS_HASH

    def log(
        self,
        *,
        tenant_id: str,
        method: str,
        path: str,
        status: int,
        request_id: str | None = None,
        ts: str | None = None,
        extra: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append a hash-chained audit entry and return the written record."""
        with self._lock:
            payload: dict[str, Any] = {
                "ts": ts or datetime.now(timezone.utc).isoformat(),
                "request_id": request_id or uuid.uuid4().hex,
                "tenant_id": tenant_id,
                "method": method.upper(),
                "path": path,
                "status": int(status),
                "prev_sha256": self._last_hash,
            }
            if extra:
                for key, value in extra.items():
                    if key not in payload and key != "entry_sha256":
                        payload[key] = value

            entry_hash = _canonical_hash(payload)
            entry = dict(payload)
            entry["entry_sha256"] = entry_hash

            self._path.parent.mkdir(parents=True, exist_ok=True)
            line = json.dumps(
                entry,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            )
            with self._path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
                fh.flush()

            self._last_hash = entry_hash
            return entry

    @staticmethod
    def verify_chain(path: str | Path) -> dict[str, Any]:
        """Verify integrity of a hash-chained JSONL audit log."""
        return verify_chain(path)


def verify_chain(path: str | Path) -> dict[str, Any]:
    """Verify every entry and hash link in a JSONL audit trail.

    Returns a dict with:
    - ``valid`` (bool): True iff the entire chain is intact.
    - ``entries`` (int): Number of valid entries verified before completion/error.
    - ``tampered_line`` (int | None): 1-based line number of first defect, if any.
    - ``error`` (str | None): Human-readable failure reason, if any.
    - ``head_sha256`` (str | None): Final verified hash (or ``GENESIS_HASH`` if empty).
    """
    log_path = Path(path)
    if not log_path.exists():
        return {
            "valid": False,
            "entries": 0,
            "tampered_line": None,
            "error": f"Audit log file not found: {log_path}",
            "head_sha256": None,
        }

    expected_prev = GENESIS_HASH
    count = 0

    with log_path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue

            try:
                entry = json.loads(stripped)
            except json.JSONDecodeError as exc:
                return {
                    "valid": False,
                    "entries": count,
                    "tampered_line": line_no,
                    "error": f"Invalid JSON on line {line_no}: {exc.msg}",
                    "head_sha256": expected_prev,
                }

            if not isinstance(entry, dict):
                return {
                    "valid": False,
                    "entries": count,
                    "tampered_line": line_no,
                    "error": f"Line {line_no} is not a JSON object",
                    "head_sha256": expected_prev,
                }

            missing = _REQUIRED_AUDIT_FIELDS - entry.keys()
            if missing:
                return {
                    "valid": False,
                    "entries": count,
                    "tampered_line": line_no,
                    "error": (
                        f"Missing required fields on line {line_no}: "
                        f"{sorted(missing)}"
                    ),
                    "head_sha256": expected_prev,
                }

            prev_hash = entry["prev_sha256"]
            if not isinstance(prev_hash, str) or not hmac.compare_digest(
                prev_hash, expected_prev
            ):
                return {
                    "valid": False,
                    "entries": count,
                    "tampered_line": line_no,
                    "error": (
                        f"Broken chain on line {line_no}: prev_sha256 does not "
                        "match previous entry"
                    ),
                    "head_sha256": expected_prev,
                }

            stored_hash = entry["entry_sha256"]
            payload = {k: v for k, v in entry.items() if k != "entry_sha256"}
            computed_hash = _canonical_hash(payload)
            if not isinstance(stored_hash, str) or not hmac.compare_digest(
                stored_hash, computed_hash
            ):
                return {
                    "valid": False,
                    "entries": count,
                    "tampered_line": line_no,
                    "error": (
                        f"Tampered entry on line {line_no}: entry_sha256 mismatch"
                    ),
                    "head_sha256": expected_prev,
                }

            expected_prev = stored_hash
            count += 1

    return {
        "valid": True,
        "entries": count,
        "tampered_line": None,
        "error": None,
        "head_sha256": expected_prev,
    }
