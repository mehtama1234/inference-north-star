"""Enterprise multi-node state storage and distributed rate-limiter abstraction.

Pure Python 3.12 standard library implementation with clean optional driver hooks
for PostgreSQL (``psycopg``) and Redis (``redis``), keeping local and CI test
runs 100% zero-dependency and self-contained.

Exports:
- ``StateBackend``: Runtime-checkable protocol for pluggable storage backends.
- ``SQLiteBackend``: Default zero-dependency SQLite WAL backend with SHA-256
  tamper-evident audit chain.
- ``PostgresBackend`` & ``POSTGRES_SCHEMA_SQL``: PostgreSQL backend reading
  ``NORTH_STAR_POSTGRES_URL`` with optional ``psycopg`` driver and injectable
  ``InMemoryPostgresDriver`` for deterministic unit testing.
- ``SlidingWindowRateLimiter`` & ``REDIS_SLIDING_WINDOW_LUA``: Distributed
  sliding-window rate limiter supporting ``NORTH_STAR_REDIS_URL`` via optional
  ``redis`` client with thread-safe in-memory fallback.
- ``create_enterprise_store()``: Environment-driven factory returning an
  ``EnterpriseStoreBundle``.
"""

from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import os
import sqlite3
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

__all__ = [
    "DEFAULT_ENTERPRISE_DB_PATH",
    "GENESIS_HASH",
    "POSTGRES_SCHEMA_SQL",
    "REDIS_SLIDING_WINDOW_LUA",
    "EnterpriseStoreBundle",
    "InMemoryPostgresDriver",
    "PostgresBackend",
    "SQLiteBackend",
    "SlidingWindowRateLimiter",
    "StateBackend",
    "compute_audit_entry_sha256",
    "create_enterprise_store",
]

DEFAULT_ENTERPRISE_DB_PATH: Path = (
    Path(__file__).resolve().parent / "evidence" / "enterprise_state.sqlite"
)
GENESIS_HASH: str = "0" * 64

POSTGRES_SCHEMA_SQL: str = """
CREATE TABLE IF NOT EXISTS tenants (
    tenant_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL DEFAULT '',
    tier TEXT NOT NULL DEFAULT 'standard',
    budget_cap_usd DOUBLE PRECISION,
    metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_ts TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS telemetry_events (
    event_id BIGSERIAL PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    model_id TEXT NOT NULL,
    tokens_in INTEGER NOT NULL DEFAULT 0,
    tokens_out INTEGER NOT NULL DEFAULT 0,
    latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    air_gapped BOOLEAN NOT NULL DEFAULT FALSE,
    recorded_ts TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_telemetry_events_tenant_ts
    ON telemetry_events (tenant_id, recorded_ts DESC);

CREATE TABLE IF NOT EXISTS kv_records (
    namespace TEXT NOT NULL,
    record_key TEXT NOT NULL,
    value_json JSONB NOT NULL,
    updated_ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (namespace, record_key)
);

CREATE TABLE IF NOT EXISTS audit_chain (
    seq BIGSERIAL PRIMARY KEY,
    ts TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    prev_sha256 CHAR(64) NOT NULL,
    entry_sha256 CHAR(64) NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_chain_tenant_seq
    ON audit_chain (tenant_id, seq DESC);
""".strip()

REDIS_SLIDING_WINDOW_LUA: str = """
local key = KEYS[1]
local now_ms = tonumber(ARGV[1])
local window_ms = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]

redis.call('ZREMRANGEBYSCORE', key, '-inf', now_ms - window_ms)
local current = redis.call('ZCARD', key)
if current >= limit then
    return {0, 0}
end

redis.call('ZADD', key, now_ms, member)
redis.call('PEXPIRE', key, window_ms)
local remaining = limit - (current + 1)
return {1, remaining}
""".strip()


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def compute_audit_entry_sha256(
    *,
    ts: str,
    tenant_id: str,
    actor: str,
    action: str,
    payload_json: str,
    prev_sha256: str,
) -> str:
    """Compute the deterministic SHA-256 hash linking an audit record to its predecessor."""
    canonical = json.dumps(
        {
            "ts": ts,
            "tenant_id": tenant_id,
            "actor": actor,
            "action": action,
            "payload_json": payload_json,
            "prev_sha256": prev_sha256,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _verify_audit_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify hash-chain integrity across an ordered sequence of audit rows."""
    expected_prev = GENESIS_HASH
    head_sha256 = GENESIS_HASH
    for idx, row in enumerate(rows):
        prev_sha = str(row.get("prev_sha256", ""))
        entry_sha = str(row.get("entry_sha256", ""))
        if not hmac.compare_digest(prev_sha, expected_prev):
            return {
                "valid": False,
                "count": len(rows),
                "head_sha256": head_sha256,
                "broken_index": idx,
                "error": f"prev_sha256 mismatch at index {idx}",
            }
        recomputed = compute_audit_entry_sha256(
            ts=str(row.get("ts", "")),
            tenant_id=str(row.get("tenant_id", "")),
            actor=str(row.get("actor", "")),
            action=str(row.get("action", "")),
            payload_json=str(row.get("payload_json", "")),
            prev_sha256=prev_sha,
        )
        if not hmac.compare_digest(entry_sha, recomputed):
            return {
                "valid": False,
                "count": len(rows),
                "head_sha256": head_sha256,
                "broken_index": idx,
                "error": f"entry_sha256 tamper detected at index {idx}",
            }
        expected_prev = entry_sha
        head_sha256 = entry_sha

    return {
        "valid": True,
        "count": len(rows),
        "head_sha256": head_sha256,
        "broken_index": None,
        "error": None,
    }


@runtime_checkable
class StateBackend(Protocol):
    """Pluggable multi-node state storage and tamper-evident audit protocol."""

    backend_name: str

    def put_record(
        self,
        namespace: str,
        key: str,
        value: dict[str, Any],
    ) -> dict[str, Any]:
        ...

    def get_record(self, namespace: str, key: str) -> dict[str, Any] | None:
        ...

    def append_audit(
        self,
        actor: str,
        action: str,
        payload: dict[str, Any],
        tenant_id: str = "default",
    ) -> dict[str, Any]:
        ...

    def verify_audit_chain(self) -> dict[str, Any]:
        ...

    def health(self) -> dict[str, Any]:
        ...

    def close(self) -> None:
        ...


class SQLiteBackend(StateBackend):
    """Zero-dependency SQLite WAL backend with SHA-256 tamper-evident audit chain."""

    backend_name: str = "sqlite"

    def __init__(self, db_path: str | Path = DEFAULT_ENTERPRISE_DB_PATH) -> None:
        self._lock = threading.RLock()
        self._closed = False
        self.db_path: Path | str = (
            ":memory:" if str(db_path) == ":memory:" else Path(db_path)
        )
        if isinstance(self.db_path, Path):
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._journal_mode = "memory"
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            row = cur.execute("PRAGMA journal_mode=WAL;").fetchone()
            if row is not None:
                self._journal_mode = str(row[0]).lower()
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA busy_timeout=5000;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS kv_records (
                    namespace TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    value_json TEXT NOT NULL,
                    updated_ts TEXT NOT NULL,
                    PRIMARY KEY (namespace, record_key)
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_chain (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    tenant_id TEXT NOT NULL,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    prev_sha256 TEXT NOT NULL,
                    entry_sha256 TEXT NOT NULL
                )
                """
            )
            self._conn.commit()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("SQLiteBackend connection is closed.")

    def __enter__(self) -> SQLiteBackend:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def put_record(
        self,
        namespace: str,
        key: str,
        value: dict[str, Any],
    ) -> dict[str, Any]:
        ns = str(namespace).strip()
        rk = str(key).strip()
        if not ns or not rk:
            raise ValueError("namespace and key must be non-empty strings.")
        now_ts = _utc_now_iso()
        serialized = json.dumps(value, sort_keys=True, separators=(",", ":"))
        with self._lock:
            self._ensure_open()
            self._conn.execute(
                """
                INSERT INTO kv_records (namespace, record_key, value_json, updated_ts)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(namespace, record_key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_ts = excluded.updated_ts
                """,
                (ns, rk, serialized, now_ts),
            )
            self._conn.commit()
        return {
            "namespace": ns,
            "key": rk,
            "value": json.loads(serialized),
            "updated_ts": now_ts,
        }

    def get_record(self, namespace: str, key: str) -> dict[str, Any] | None:
        with self._lock:
            self._ensure_open()
            row = self._conn.execute(
                """
                SELECT namespace, record_key, value_json, updated_ts
                FROM kv_records
                WHERE namespace = ? AND record_key = ?
                """,
                (str(namespace).strip(), str(key).strip()),
            ).fetchone()
            if row is None:
                return None
            return {
                "namespace": row["namespace"],
                "key": row["record_key"],
                "value": json.loads(row["value_json"]),
                "updated_ts": row["updated_ts"],
            }

    def append_audit(
        self,
        actor: str,
        action: str,
        payload: dict[str, Any],
        tenant_id: str = "default",
    ) -> dict[str, Any]:
        now_ts = _utc_now_iso()
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        tid = str(tenant_id).strip() or "default"
        act = str(actor).strip() or "system"
        op = str(action).strip() or "event"
        with self._lock:
            self._ensure_open()
            prev_row = self._conn.execute(
                "SELECT entry_sha256 FROM audit_chain ORDER BY seq DESC LIMIT 1"
            ).fetchone()
            prev_sha256 = str(prev_row["entry_sha256"]) if prev_row else GENESIS_HASH
            entry_sha256 = compute_audit_entry_sha256(
                ts=now_ts,
                tenant_id=tid,
                actor=act,
                action=op,
                payload_json=payload_json,
                prev_sha256=prev_sha256,
            )
            cur = self._conn.execute(
                """
                INSERT INTO audit_chain (
                    ts, tenant_id, actor, action, payload_json, prev_sha256, entry_sha256
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (now_ts, tid, act, op, payload_json, prev_sha256, entry_sha256),
            )
            self._conn.commit()
            seq = int(cur.lastrowid or 0)
        return {
            "seq": seq,
            "ts": now_ts,
            "tenant_id": tid,
            "actor": act,
            "action": op,
            "payload": json.loads(payload_json),
            "prev_sha256": prev_sha256,
            "entry_sha256": entry_sha256,
        }

    def verify_audit_chain(self) -> dict[str, Any]:
        with self._lock:
            self._ensure_open()
            rows = [
                dict(r)
                for r in self._conn.execute(
                    """
                    SELECT seq, ts, tenant_id, actor, action, payload_json,
                           prev_sha256, entry_sha256
                    FROM audit_chain
                    ORDER BY seq ASC
                    """
                ).fetchall()
            ]
        return _verify_audit_rows(rows)

    def health(self) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                return {"backend": self.backend_name, "ok": False, "closed": True}
            try:
                self._conn.execute("SELECT 1").fetchone()
                audit_count = int(
                    self._conn.execute("SELECT COUNT(*) FROM audit_chain").fetchone()[0]
                )
                record_count = int(
                    self._conn.execute("SELECT COUNT(*) FROM kv_records").fetchone()[0]
                )
                return {
                    "backend": self.backend_name,
                    "ok": True,
                    "db_path": str(self.db_path),
                    "journal_mode": self._journal_mode,
                    "record_count": record_count,
                    "audit_count": audit_count,
                }
            except Exception as exc:
                return {"backend": self.backend_name, "ok": False, "error": str(exc)}

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._conn.close()
                self._closed = True


class InMemoryPostgresDriver:
    """Deterministic in-memory mock driver implementing the PostgresBackend contract.

    Used for zero-dependency unit tests and offline CI validation of
    ``PostgresBackend`` without requiring a live PostgreSQL server or ``psycopg``.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.schema_applied: bool = False
        self.kv_records: dict[tuple[str, str], dict[str, Any]] = {}
        self.audit_chain: list[dict[str, Any]] = []
        self.closed: bool = False

    def apply_schema(self, ddl: str) -> None:
        with self._lock:
            if not ddl.strip():
                raise ValueError("DDL cannot be empty.")
            self.schema_applied = True

    def put_record(
        self,
        namespace: str,
        key: str,
        value_json: str,
        updated_ts: str,
    ) -> None:
        with self._lock:
            self.kv_records[(namespace, key)] = {
                "namespace": namespace,
                "record_key": key,
                "value_json": value_json,
                "updated_ts": updated_ts,
            }

    def get_record(self, namespace: str, key: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self.kv_records.get((namespace, key))
            return dict(rec) if rec is not None else None

    def get_last_audit_hash(self) -> str:
        with self._lock:
            if not self.audit_chain:
                return GENESIS_HASH
            return str(self.audit_chain[-1]["entry_sha256"])

    def insert_audit(self, entry: dict[str, Any]) -> int:
        with self._lock:
            seq = len(self.audit_chain) + 1
            stored = dict(entry)
            stored["seq"] = seq
            self.audit_chain.append(stored)
            return seq

    def list_audit_rows(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(r) for r in self.audit_chain]

    def ping(self) -> bool:
        return not self.closed

    def close(self) -> None:
        with self._lock:
            self.closed = True


class PostgresBackend(StateBackend):
    """Multi-node PostgreSQL state backend with optional ``psycopg`` and mock driver.

    Reads ``NORTH_STAR_POSTGRES_URL`` by default. When a ``driver`` (such as
    ``InMemoryPostgresDriver``) is injected, all operations run deterministically
    in memory. Otherwise, if ``psycopg`` is installed, a live connection is
    opened; if ``psycopg`` is unavailable and ``allow_mock_fallback=True``, it
    falls back to ``InMemoryPostgresDriver``.
    """

    backend_name: str = "postgres"
    SCHEMA_SQL: str = POSTGRES_SCHEMA_SQL

    def __init__(
        self,
        dsn: str | None = None,
        *,
        driver: InMemoryPostgresDriver | Any | None = None,
        allow_mock_fallback: bool = False,
    ) -> None:
        self._lock = threading.RLock()
        self._closed = False
        self.dsn: str = (
            dsn if dsn is not None else os.environ.get("NORTH_STAR_POSTGRES_URL", "").strip()
        )
        self._driver: Any | None = driver
        self._conn: Any | None = None
        self.driver_mode: str = "mock"

        if self._driver is not None:
            self.driver_mode = "mock"
            if hasattr(self._driver, "apply_schema"):
                self._driver.apply_schema(POSTGRES_SCHEMA_SQL)
        else:
            self._init_psycopg_or_fallback(allow_mock_fallback=allow_mock_fallback)

    def _init_psycopg_or_fallback(self, *, allow_mock_fallback: bool) -> None:
        if not self.dsn:
            if allow_mock_fallback:
                self._driver = InMemoryPostgresDriver()
                self._driver.apply_schema(POSTGRES_SCHEMA_SQL)
                self.driver_mode = "mock"
                return
            raise ValueError(
                "NORTH_STAR_POSTGRES_URL (or explicit dsn) is required for PostgresBackend."
            )
        try:
            psycopg = importlib.import_module("psycopg")
        except ImportError as exc:
            if allow_mock_fallback:
                self._driver = InMemoryPostgresDriver()
                self._driver.apply_schema(POSTGRES_SCHEMA_SQL)
                self.driver_mode = "mock"
                return
            raise RuntimeError(
                "Optional dependency 'psycopg' is not installed. Install psycopg[binary] "
                "or pass an injectable mock driver."
            ) from exc

        self._conn = psycopg.connect(self.dsn, autocommit=False)
        self.driver_mode = "psycopg"
        with self._conn.cursor() as cur:
            cur.execute(POSTGRES_SCHEMA_SQL)
        self._conn.commit()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("PostgresBackend connection is closed.")

    def __enter__(self) -> PostgresBackend:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def put_record(
        self,
        namespace: str,
        key: str,
        value: dict[str, Any],
    ) -> dict[str, Any]:
        ns = str(namespace).strip()
        rk = str(key).strip()
        if not ns or not rk:
            raise ValueError("namespace and key must be non-empty strings.")
        now_ts = _utc_now_iso()
        serialized = json.dumps(value, sort_keys=True, separators=(",", ":"))
        with self._lock:
            self._ensure_open()
            if self._driver is not None:
                self._driver.put_record(ns, rk, serialized, now_ts)
            else:
                assert self._conn is not None
                with self._conn.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO kv_records (namespace, record_key, value_json, updated_ts)
                        VALUES (%s, %s, %s::jsonb, %s)
                        ON CONFLICT (namespace, record_key) DO UPDATE SET
                            value_json = EXCLUDED.value_json,
                            updated_ts = EXCLUDED.updated_ts
                        """,
                        (ns, rk, serialized, now_ts),
                    )
                self._conn.commit()
        return {
            "namespace": ns,
            "key": rk,
            "value": json.loads(serialized),
            "updated_ts": now_ts,
        }

    def get_record(self, namespace: str, key: str) -> dict[str, Any] | None:
        ns = str(namespace).strip()
        rk = str(key).strip()
        with self._lock:
            self._ensure_open()
            if self._driver is not None:
                row = self._driver.get_record(ns, rk)
                if row is None:
                    return None
                raw_val = row["value_json"]
                val = json.loads(raw_val) if isinstance(raw_val, str) else raw_val
                return {
                    "namespace": row["namespace"],
                    "key": row["record_key"],
                    "value": val,
                    "updated_ts": row["updated_ts"],
                }
            assert self._conn is not None
            with self._conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT namespace, record_key, value_json, updated_ts
                    FROM kv_records
                    WHERE namespace = %s AND record_key = %s
                    """,
                    (ns, rk),
                )
                row = cur.fetchone()
            if row is None:
                return None
            raw_val = row[2]
            val = json.loads(raw_val) if isinstance(raw_val, str) else raw_val
            return {
                "namespace": row[0],
                "key": row[1],
                "value": val,
                "updated_ts": str(row[3]),
            }

    def append_audit(
        self,
        actor: str,
        action: str,
        payload: dict[str, Any],
        tenant_id: str = "default",
    ) -> dict[str, Any]:
        now_ts = _utc_now_iso()
        payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        tid = str(tenant_id).strip() or "default"
        act = str(actor).strip() or "system"
        op = str(action).strip() or "event"
        with self._lock:
            self._ensure_open()
            if self._driver is not None:
                prev_sha256 = self._driver.get_last_audit_hash()
                entry_sha256 = compute_audit_entry_sha256(
                    ts=now_ts,
                    tenant_id=tid,
                    actor=act,
                    action=op,
                    payload_json=payload_json,
                    prev_sha256=prev_sha256,
                )
                seq = self._driver.insert_audit(
                    {
                        "ts": now_ts,
                        "tenant_id": tid,
                        "actor": act,
                        "action": op,
                        "payload_json": payload_json,
                        "prev_sha256": prev_sha256,
                        "entry_sha256": entry_sha256,
                    }
                )
            else:
                assert self._conn is not None
                with self._conn.cursor() as cur:
                    cur.execute(
                        "SELECT entry_sha256 FROM audit_chain ORDER BY seq DESC LIMIT 1"
                    )
                    prev_row = cur.fetchone()
                    prev_sha256 = str(prev_row[0]) if prev_row else GENESIS_HASH
                    entry_sha256 = compute_audit_entry_sha256(
                        ts=now_ts,
                        tenant_id=tid,
                        actor=act,
                        action=op,
                        payload_json=payload_json,
                        prev_sha256=prev_sha256,
                    )
                    cur.execute(
                        """
                        INSERT INTO audit_chain (
                            ts, tenant_id, actor, action, payload_json, prev_sha256, entry_sha256
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING seq
                        """,
                        (now_ts, tid, act, op, payload_json, prev_sha256, entry_sha256),
                    )
                    seq = int(cur.fetchone()[0])
                self._conn.commit()
        return {
            "seq": seq,
            "ts": now_ts,
            "tenant_id": tid,
            "actor": act,
            "action": op,
            "payload": json.loads(payload_json),
            "prev_sha256": prev_sha256,
            "entry_sha256": entry_sha256,
        }

    def verify_audit_chain(self) -> dict[str, Any]:
        with self._lock:
            self._ensure_open()
            if self._driver is not None:
                rows = self._driver.list_audit_rows()
            else:
                assert self._conn is not None
                with self._conn.cursor() as cur:
                    cur.execute(
                        """
                        SELECT seq, ts, tenant_id, actor, action, payload_json,
                               prev_sha256, entry_sha256
                        FROM audit_chain
                        ORDER BY seq ASC
                        """
                    )
                    rows = [
                        {
                            "seq": r[0],
                            "ts": r[1],
                            "tenant_id": r[2],
                            "actor": r[3],
                            "action": r[4],
                            "payload_json": r[5],
                            "prev_sha256": r[6],
                            "entry_sha256": r[7],
                        }
                        for r in cur.fetchall()
                    ]
        return _verify_audit_rows(rows)

    def health(self) -> dict[str, Any]:
        with self._lock:
            if self._closed:
                return {
                    "backend": self.backend_name,
                    "driver_mode": self.driver_mode,
                    "ok": False,
                    "closed": True,
                }
            try:
                if self._driver is not None:
                    ok = bool(self._driver.ping())
                    return {
                        "backend": self.backend_name,
                        "driver_mode": self.driver_mode,
                        "ok": ok,
                        "schema_applied": bool(getattr(self._driver, "schema_applied", True)),
                        "record_count": len(getattr(self._driver, "kv_records", {})),
                        "audit_count": len(getattr(self._driver, "audit_chain", [])),
                    }
                assert self._conn is not None
                with self._conn.cursor() as cur:
                    cur.execute("SELECT 1")
                    cur.fetchone()
                return {
                    "backend": self.backend_name,
                    "driver_mode": self.driver_mode,
                    "ok": True,
                }
            except Exception as exc:
                return {
                    "backend": self.backend_name,
                    "driver_mode": self.driver_mode,
                    "ok": False,
                    "error": str(exc),
                }

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                if self._driver is not None and hasattr(self._driver, "close"):
                    self._driver.close()
                if self._conn is not None:
                    self._conn.close()
                self._closed = True


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter with optional Redis Lua backend.

    Supports ``NORTH_STAR_REDIS_URL`` via the optional ``redis`` package using
    ``REDIS_SLIDING_WINDOW_LUA`` for atomic multi-node enforcement, and falls
    back cleanly to an in-memory per-key sliding-window limiter.
    """

    LUA_SCRIPT: str = REDIS_SLIDING_WINDOW_LUA

    def __init__(
        self,
        redis_url: str | None = None,
        *,
        redis_client: Any | None = None,
        clock: Callable[[], float] | None = None,
        key_prefix: str = "northstar:rl:",
    ) -> None:
        self._lock = threading.Lock()
        self._clock: Callable[[], float] = clock or time.monotonic
        self._key_prefix = key_prefix
        self._windows: dict[str, deque[float]] = {}
        self._seq = 0
        self._redis_client: Any | None = redis_client
        self._redis_url = (
            redis_url
            if redis_url is not None
            else os.environ.get("NORTH_STAR_REDIS_URL", "").strip()
        )
        self.mode: str = "in_memory"

        if self._redis_client is not None:
            self.mode = "redis"
        elif self._redis_url:
            try:
                redis_mod = importlib.import_module("redis")
                self._redis_client = redis_mod.Redis.from_url(self._redis_url)
                self.mode = "redis"
            except Exception:
                self._redis_client = None
                self.mode = "in_memory"

    def allow(self, key: str, limit: int, window_sec: float) -> tuple[bool, int]:
        """Check and record one request for ``key`` under ``(limit, window_sec)``.

        Returns ``(allowed, remaining)``.
        """
        if limit <= 0:
            return (False, 0)
        if window_sec <= 0:
            raise ValueError("window_sec must be positive.")

        if self._redis_client is not None:
            now_ms = int(self._clock() * 1000)
            window_ms = max(1, int(window_sec * 1000))
            with self._lock:
                self._seq += 1
                member = f"{now_ms}-{self._seq}"
            full_key = f"{self._key_prefix}{key}"
            result = self._redis_client.eval(
                REDIS_SLIDING_WINDOW_LUA,
                1,
                full_key,
                now_ms,
                window_ms,
                int(limit),
                member,
            )
            return (bool(result[0]), int(result[1]))

        now = float(self._clock())
        cutoff = now - float(window_sec)
        with self._lock:
            bucket = self._windows.get(key)
            if bucket is None:
                bucket = deque()
                self._windows[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return (False, 0)
            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return (True, remaining)

    def reset(self, key: str | None = None) -> None:
        """Clear in-memory rate-limit state for one key or all keys."""
        with self._lock:
            if key is None:
                self._windows.clear()
            else:
                self._windows.pop(key, None)

    def health(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "ok": True,
            "redis_configured": bool(self._redis_url or self._redis_client is not None),
        }


@dataclass
class EnterpriseStoreBundle:
    """Combined enterprise state backend and rate limiter bundle."""

    backend: StateBackend
    rate_limiter: SlidingWindowRateLimiter

    @property
    def backend_mode(self) -> str:
        return self.backend.backend_name

    @property
    def rate_limiter_mode(self) -> str:
        return self.rate_limiter.mode

    def status(self) -> dict[str, Any]:
        return {
            "store_backend": self.backend_mode,
            "store_health": self.backend.health(),
            "rate_limiter_mode": self.rate_limiter_mode,
            "rate_limiter_health": self.rate_limiter.health(),
        }

    def close(self) -> None:
        self.backend.close()


def create_enterprise_store(
    *,
    postgres_url: str | None = None,
    sqlite_path: str | Path | None = None,
    redis_url: str | None = None,
    postgres_driver: Any | None = None,
    allow_postgres_mock_fallback: bool = True,
) -> EnterpriseStoreBundle:
    """Factory reading environment variables to build the active enterprise store.

    Environment variables:
    - ``NORTH_STAR_POSTGRES_URL``: When set, selects ``PostgresBackend``.
    - ``NORTH_STAR_SQLITE_PATH``: Optional path override for ``SQLiteBackend``.
    - ``NORTH_STAR_REDIS_URL``: Optional Redis URL for ``SlidingWindowRateLimiter``.
    """
    pg_url = (
        postgres_url
        if postgres_url is not None
        else os.environ.get("NORTH_STAR_POSTGRES_URL", "").strip()
    )
    backend: StateBackend
    if pg_url or postgres_driver is not None:
        backend = PostgresBackend(
            dsn=pg_url or "postgresql://mock/north_star",
            driver=postgres_driver,
            allow_mock_fallback=allow_postgres_mock_fallback,
        )
    else:
        db_path = (
            sqlite_path
            if sqlite_path is not None
            else os.environ.get("NORTH_STAR_SQLITE_PATH", "").strip()
            or DEFAULT_ENTERPRISE_DB_PATH
        )
        backend = SQLiteBackend(db_path=db_path)

    limiter = SlidingWindowRateLimiter(redis_url=redis_url)
    return EnterpriseStoreBundle(backend=backend, rate_limiter=limiter)
