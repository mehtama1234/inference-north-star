"""Zero-Dependency SQLite WAL Persistence Layer for Inference North Star.

Persists multi-tenant FinOps telemetry, specialist sign-off attestations
(SHA-256 stamped), and cryptographic evidence receipts to a local SQLite
database in Write-Ahead Logging (WAL) mode (`evidence/north_star_state.sqlite`).
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH: Path = Path(__file__).resolve().parent / "evidence" / "north_star_state.sqlite"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def compute_signoff_sha256(role: str, signer_name: str, signed_ts: str, notes: str) -> str:
    """Compute a deterministic SHA-256 digest over a specialist sign-off record."""
    canonical = json.dumps(
        {
            "role": role,
            "signer_name": signer_name,
            "signed_ts": signed_ts,
            "notes": notes,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class NorthStarStateStore:
    """Thread-safe SQLite WAL persistence layer for Inference North Star state."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self._lock = threading.RLock()
        self._closed = False
        self.db_path: Path | str = ":memory:" if str(db_path) == ":memory:" else Path(db_path)

        if isinstance(self.db_path, Path):
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._configure_and_migrate()

    def _configure_and_migrate(self) -> None:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("PRAGMA journal_mode=WAL;")
            cur.execute("PRAGMA synchronous=NORMAL;")
            cur.execute("PRAGMA busy_timeout=5000;")
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tenant_finops (
                    tenant_id TEXT PRIMARY KEY,
                    requests INTEGER NOT NULL DEFAULT 0,
                    total_tokens INTEGER NOT NULL DEFAULT 0,
                    total_cost_usd REAL NOT NULL DEFAULT 0.0,
                    air_gapped_requests INTEGER NOT NULL DEFAULT 0,
                    budget_cap_usd REAL,
                    updated_ts TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS specialist_signoffs (
                    role TEXT PRIMARY KEY,
                    signer_name TEXT NOT NULL,
                    signed_ts TEXT NOT NULL,
                    notes TEXT NOT NULL DEFAULT '',
                    signature_sha256 TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS evidence_receipts (
                    receipt_id TEXT PRIMARY KEY,
                    receipt_type TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_ts TEXT NOT NULL
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_evidence_receipts_created_ts
                ON evidence_receipts (created_ts DESC)
                """
            )
            self._conn.commit()

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("NorthStarStateStore connection is closed.")

    def __enter__(self) -> NorthStarStateStore:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    # ------------------------------------------------------------------
    # Tenant FinOps
    # ------------------------------------------------------------------

    def upsert_tenant_usage(
        self,
        tenant_id: str,
        requests: int = 1,
        tokens: int = 0,
        cost_usd: float = 0.0,
        air_gapped: bool = False,
        budget_cap_usd: float | None = None,
    ) -> dict[str, Any]:
        """Accumulate usage metrics for a tenant and optionally set/update budget_cap_usd."""
        tid = str(tenant_id).strip()
        if not tid:
            raise ValueError("tenant_id must be a non-empty string.")

        req_delta = int(requests)
        tok_delta = int(tokens)
        cost_delta = float(cost_usd)
        ag_delta = req_delta if air_gapped else 0
        cap_val = float(budget_cap_usd) if budget_cap_usd is not None else None
        now_ts = _utc_now_iso()

        with self._lock:
            self._ensure_open()
            self._conn.execute(
                """
                INSERT INTO tenant_finops (
                    tenant_id,
                    requests,
                    total_tokens,
                    total_cost_usd,
                    air_gapped_requests,
                    budget_cap_usd,
                    updated_ts
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(tenant_id) DO UPDATE SET
                    requests = tenant_finops.requests + excluded.requests,
                    total_tokens = tenant_finops.total_tokens + excluded.total_tokens,
                    total_cost_usd = tenant_finops.total_cost_usd + excluded.total_cost_usd,
                    air_gapped_requests = tenant_finops.air_gapped_requests + excluded.air_gapped_requests,
                    budget_cap_usd = COALESCE(excluded.budget_cap_usd, tenant_finops.budget_cap_usd),
                    updated_ts = excluded.updated_ts
                """,
                (tid, req_delta, tok_delta, cost_delta, ag_delta, cap_val, now_ts),
            )
            self._conn.commit()
            rec = self.get_tenant(tid)
            assert rec is not None
            return rec

    def get_tenant(self, tenant_id: str) -> dict[str, Any] | None:
        """Retrieve a single tenant FinOps record, or None if not present."""
        with self._lock:
            self._ensure_open()
            row = self._conn.execute(
                """
                SELECT tenant_id, requests, total_tokens, total_cost_usd,
                       air_gapped_requests, budget_cap_usd, updated_ts
                FROM tenant_finops
                WHERE tenant_id = ?
                """,
                (str(tenant_id).strip(),),
            ).fetchone()
            return dict(row) if row is not None else None

    def list_tenants(self) -> list[dict[str, Any]]:
        """List all persisted tenant FinOps records ordered by tenant_id."""
        with self._lock:
            self._ensure_open()
            rows = self._conn.execute(
                """
                SELECT tenant_id, requests, total_tokens, total_cost_usd,
                       air_gapped_requests, budget_cap_usd, updated_ts
                FROM tenant_finops
                ORDER BY tenant_id ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Specialist Sign-Offs
    # ------------------------------------------------------------------

    def record_specialist_signoff(
        self,
        role: str,
        signer_name: str,
        notes: str = "",
    ) -> dict[str, Any]:
        """Record or update a specialist sign-off with a deterministic SHA-256 stamp."""
        role_clean = str(role).strip()
        signer_clean = str(signer_name).strip()
        notes_clean = str(notes)
        if not role_clean:
            raise ValueError("role must be a non-empty string.")
        if not signer_clean:
            raise ValueError("signer_name must be a non-empty string.")

        signed_ts = _utc_now_iso()
        sig_sha256 = compute_signoff_sha256(role_clean, signer_clean, signed_ts, notes_clean)

        with self._lock:
            self._ensure_open()
            self._conn.execute(
                """
                INSERT INTO specialist_signoffs (
                    role, signer_name, signed_ts, notes, signature_sha256
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(role) DO UPDATE SET
                    signer_name = excluded.signer_name,
                    signed_ts = excluded.signed_ts,
                    notes = excluded.notes,
                    signature_sha256 = excluded.signature_sha256
                """,
                (role_clean, signer_clean, signed_ts, notes_clean, sig_sha256),
            )
            self._conn.commit()
            return {
                "role": role_clean,
                "signer_name": signer_clean,
                "signed_ts": signed_ts,
                "notes": notes_clean,
                "signature_sha256": sig_sha256,
            }

    def list_specialist_signoffs(self) -> list[dict[str, Any]]:
        """List all persisted specialist sign-offs ordered by role."""
        with self._lock:
            self._ensure_open()
            rows = self._conn.execute(
                """
                SELECT role, signer_name, signed_ts, notes, signature_sha256
                FROM specialist_signoffs
                ORDER BY role ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Evidence Receipts
    # ------------------------------------------------------------------

    def save_receipt(
        self,
        receipt_id: str,
        receipt_type: str,
        sha256: str,
        payload: dict[str, Any] | list[Any] | str,
    ) -> dict[str, Any]:
        """Persist an evidence receipt with its SHA-256 hash and JSON payload."""
        rid = str(receipt_id).strip()
        rtype = str(receipt_type).strip()
        if not rid:
            raise ValueError("receipt_id must be a non-empty string.")
        if not rtype:
            raise ValueError("receipt_type must be a non-empty string.")

        if isinstance(payload, str):
            payload_json = payload
            try:
                parsed_payload: Any = json.loads(payload_json)
            except json.JSONDecodeError:
                parsed_payload = payload_json
        else:
            payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
            parsed_payload = payload

        digest = str(sha256).strip() or hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
        created_ts = _utc_now_iso()

        with self._lock:
            self._ensure_open()
            self._conn.execute(
                """
                INSERT INTO evidence_receipts (
                    receipt_id, receipt_type, sha256, payload_json, created_ts
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(receipt_id) DO UPDATE SET
                    receipt_type = excluded.receipt_type,
                    sha256 = excluded.sha256,
                    payload_json = excluded.payload_json,
                    created_ts = excluded.created_ts
                """,
                (rid, rtype, digest, payload_json, created_ts),
            )
            self._conn.commit()
            return {
                "receipt_id": rid,
                "receipt_type": rtype,
                "sha256": digest,
                "payload_json": payload_json,
                "payload": parsed_payload,
                "created_ts": created_ts,
            }

    def list_receipts(self, limit: int = 20) -> list[dict[str, Any]]:
        """List the most recent evidence receipts up to `limit`."""
        capped_limit = max(0, int(limit))
        with self._lock:
            self._ensure_open()
            rows = self._conn.execute(
                """
                SELECT receipt_id, receipt_type, sha256, payload_json, created_ts
                FROM evidence_receipts
                ORDER BY created_ts DESC, rowid DESC
                LIMIT ?
                """,
                (capped_limit,),
            ).fetchall()
            results: list[dict[str, Any]] = []
            for row in rows:
                item = dict(row)
                try:
                    item["payload"] = json.loads(item["payload_json"])
                except json.JSONDecodeError:
                    item["payload"] = item["payload_json"]
                results.append(item)
            return results

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def close(self) -> None:
        """Close the underlying SQLite connection safely (idempotent)."""
        with self._lock:
            if not self._closed:
                self._conn.close()
                self._closed = True
