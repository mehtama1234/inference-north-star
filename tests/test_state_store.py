"""Pytest suite for NorthStarStateStore SQLite WAL persistence layer."""

from __future__ import annotations

import sqlite3
import threading
from pathlib import Path

import pytest

from state_store import NorthStarStateStore, compute_signoff_sha256


def test_wal_mode_and_schema_creation(tmp_path: Path) -> None:
    db_path = tmp_path / "evidence" / "north_star_state.sqlite"
    store = NorthStarStateStore(db_path)
    try:
        assert db_path.exists()
        conn = sqlite3.connect(str(db_path))
        try:
            mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
            assert str(mode).lower() == "wal"

            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            assert {"tenant_finops", "specialist_signoffs", "evidence_receipts"}.issubset(tables)

            tenant_cols = [
                r[1] for r in conn.execute("PRAGMA table_info(tenant_finops)").fetchall()
            ]
            assert tenant_cols == [
                "tenant_id",
                "requests",
                "total_tokens",
                "total_cost_usd",
                "air_gapped_requests",
                "budget_cap_usd",
                "updated_ts",
            ]

            signoff_cols = [
                r[1] for r in conn.execute("PRAGMA table_info(specialist_signoffs)").fetchall()
            ]
            assert signoff_cols == [
                "role",
                "signer_name",
                "signed_ts",
                "notes",
                "signature_sha256",
            ]

            receipt_cols = [
                r[1] for r in conn.execute("PRAGMA table_info(evidence_receipts)").fetchall()
            ]
            assert receipt_cols == [
                "receipt_id",
                "receipt_type",
                "sha256",
                "payload_json",
                "created_ts",
            ]
        finally:
            conn.close()
    finally:
        store.close()


def test_tenant_finops_accumulation_persists_across_reopen(tmp_path: Path) -> None:
    db_path = tmp_path / "state.sqlite"

    store = NorthStarStateStore(db_path)
    assert store.get_tenant("missing-tenant") is None

    rec1 = store.upsert_tenant_usage(
        "acme-defense",
        requests=2,
        tokens=1500,
        cost_usd=0.0045,
        air_gapped=True,
        budget_cap_usd=25.0,
    )
    assert rec1["requests"] == 2
    assert rec1["total_tokens"] == 1500
    assert rec1["total_cost_usd"] == pytest.approx(0.0045)
    assert rec1["air_gapped_requests"] == 2
    assert rec1["budget_cap_usd"] == pytest.approx(25.0)
    assert rec1["updated_ts"]

    # Accumulate additional usage without resetting budget_cap_usd
    rec2 = store.upsert_tenant_usage(
        "acme-defense",
        requests=3,
        tokens=2500,
        cost_usd=0.0055,
        air_gapped=False,
        budget_cap_usd=None,
    )
    assert rec2["requests"] == 5
    assert rec2["total_tokens"] == 4000
    assert rec2["total_cost_usd"] == pytest.approx(0.01)
    assert rec2["air_gapped_requests"] == 2
    assert rec2["budget_cap_usd"] == pytest.approx(25.0)

    # Add a second tenant
    store.upsert_tenant_usage(
        "beta-research",
        requests=1,
        tokens=512,
        cost_usd=0.001,
        air_gapped=False,
        budget_cap_usd=10.0,
    )
    store.close()

    # Reopen from disk and verify full persistence
    reopened = NorthStarStateStore(db_path)
    try:
        acme = reopened.get_tenant("acme-defense")
        assert acme is not None
        assert acme["requests"] == 5
        assert acme["total_tokens"] == 4000
        assert acme["total_cost_usd"] == pytest.approx(0.01)
        assert acme["air_gapped_requests"] == 2
        assert acme["budget_cap_usd"] == pytest.approx(25.0)

        # Update budget cap after reopen
        updated = reopened.upsert_tenant_usage(
            "acme-defense",
            requests=1,
            tokens=100,
            cost_usd=0.0005,
            air_gapped=True,
            budget_cap_usd=50.0,
        )
        assert updated["requests"] == 6
        assert updated["total_tokens"] == 4100
        assert updated["total_cost_usd"] == pytest.approx(0.0105)
        assert updated["air_gapped_requests"] == 3
        assert updated["budget_cap_usd"] == pytest.approx(50.0)

        tenants = reopened.list_tenants()
        assert [t["tenant_id"] for t in tenants] == ["acme-defense", "beta-research"]
    finally:
        reopened.close()


def test_specialist_signoffs_sha256_persists_across_reopen(tmp_path: Path) -> None:
    db_path = tmp_path / "signoffs.sqlite"

    store = NorthStarStateStore(db_path)
    s1 = store.record_specialist_signoff(
        role="silicon_architect",
        signer_name="Dr. Maya Lin",
        notes="Verified R3 SPICE timing closure on AFD attention pool.",
    )
    s2 = store.record_specialist_signoff(
        role="finops_controller",
        signer_name="Alex Rivera",
        notes="Approved SPV depreciation schedule.",
    )

    assert len(s1["signature_sha256"]) == 64
    assert s1["signature_sha256"] == compute_signoff_sha256(
        s1["role"], s1["signer_name"], s1["signed_ts"], s1["notes"]
    )
    assert s2["signature_sha256"] == compute_signoff_sha256(
        s2["role"], s2["signer_name"], s2["signed_ts"], s2["notes"]
    )
    store.close()

    reopened = NorthStarStateStore(db_path)
    try:
        signoffs = reopened.list_specialist_signoffs()
        assert [s["role"] for s in signoffs] == ["finops_controller", "silicon_architect"]
        by_role = {s["role"]: s for s in signoffs}
        assert by_role["silicon_architect"] == s1
        assert by_role["finops_controller"] == s2

        # Updating an existing role replaces the record and updates the SHA-256
        s1_updated = reopened.record_specialist_signoff(
            role="silicon_architect",
            signer_name="Dr. Maya Lin",
            notes="Re-verified after HBM4 thermal derating.",
        )
        assert s1_updated["signature_sha256"] != s1["signature_sha256"]
        assert s1_updated["signature_sha256"] == compute_signoff_sha256(
            s1_updated["role"],
            s1_updated["signer_name"],
            s1_updated["signed_ts"],
            s1_updated["notes"],
        )
    finally:
        reopened.close()

    # Verify update persisted on third open
    with NorthStarStateStore(db_path) as final_store:
        final_map = {s["role"]: s for s in final_store.list_specialist_signoffs()}
        assert final_map["silicon_architect"]["notes"] == "Re-verified after HBM4 thermal derating."
        assert final_map["silicon_architect"]["signature_sha256"] == s1_updated["signature_sha256"]


def test_evidence_receipts_storage_limit_and_reopen(tmp_path: Path) -> None:
    db_path = tmp_path / "receipts.sqlite"

    store = NorthStarStateStore(db_path)
    saved = []
    for i in range(5):
        rec = store.save_receipt(
            receipt_id=f"rcpt-{i:03d}",
            receipt_type="kernel_verification",
            sha256=f"{i:064x}",
            payload={"index": i, "cosine_similarity": 0.9999, "passed": True},
        )
        saved.append(rec)

    # Also test auto-hash when sha256 is empty string and raw JSON string payload
    auto_rec = store.save_receipt(
        receipt_id="rcpt-auto",
        receipt_type="canary_gate",
        sha256="",
        payload='{"status":"promoted"}',
    )
    assert len(auto_rec["sha256"]) == 64
    assert auto_rec["payload"] == {"status": "promoted"}
    store.close()

    reopened = NorthStarStateStore(db_path)
    try:
        top3 = reopened.list_receipts(limit=3)
        assert len(top3) == 3
        assert top3[0]["receipt_id"] == "rcpt-auto"
        assert top3[1]["receipt_id"] == "rcpt-004"
        assert top3[2]["receipt_id"] == "rcpt-003"
        assert top3[1]["payload"] == {"index": 4, "cosine_similarity": 0.9999, "passed": True}
        assert top3[1]["sha256"] == f"{4:064x}"

        all_receipts = reopened.list_receipts(limit=20)
        assert len(all_receipts) == 6
    finally:
        reopened.close()


def test_thread_safe_concurrent_writes(tmp_path: Path) -> None:
    db_path = tmp_path / "concurrent.sqlite"
    store = NorthStarStateStore(db_path)
    errors: list[Exception] = []

    def worker(worker_id: int) -> None:
        try:
            for step in range(10):
                store.upsert_tenant_usage(
                    "shared-tenant",
                    requests=1,
                    tokens=100,
                    cost_usd=0.001,
                    air_gapped=(step % 2 == 0),
                )
                store.save_receipt(
                    receipt_id=f"w{worker_id}-s{step}",
                    receipt_type="concurrent_probe",
                    sha256="",
                    payload={"worker": worker_id, "step": step},
                )
        except Exception as exc:  # pragma: no cover - asserted empty below
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    store.close()
    assert errors == []

    with NorthStarStateStore(db_path) as reopened:
        tenant = reopened.get_tenant("shared-tenant")
        assert tenant is not None
        assert tenant["requests"] == 60
        assert tenant["total_tokens"] == 6000
        assert tenant["total_cost_usd"] == pytest.approx(0.06)
        assert tenant["air_gapped_requests"] == 30
        assert len(reopened.list_receipts(limit=100)) == 60


def test_validation_and_closed_store_guards(tmp_path: Path) -> None:
    db_path = tmp_path / "guards.sqlite"
    store = NorthStarStateStore(db_path)

    with pytest.raises(ValueError):
        store.upsert_tenant_usage("   ")
    with pytest.raises(ValueError):
        store.record_specialist_signoff("", "Signer")
    with pytest.raises(ValueError):
        store.record_specialist_signoff("architect", "   ")
    with pytest.raises(ValueError):
        store.save_receipt("", "type", "abc", {})
    with pytest.raises(ValueError):
        store.save_receipt("id-1", "   ", "abc", {})

    store.close()
    # Second close is idempotent
    store.close()

    with pytest.raises(RuntimeError):
        store.list_tenants()
