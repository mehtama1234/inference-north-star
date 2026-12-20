"""Tests for SQLite WAL persistence in TelemetryAndBanditRuntime."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from telemetry_bandit import TelemetryAndBanditRuntime, TenantBudgetExceededError


def test_telemetry_persists_tenant_metrics_to_sqlite_wal(tmp_path: Path) -> None:
    db_path = tmp_path / "telemetry_state.sqlite"
    rt1 = TelemetryAndBanditRuntime(db_path=db_path)
    try:
        rt1.record_completion(
            tenant_id="sovereign-bank",
            preset_key="kimi-k3-mla",
            tokens=1200,
            cost_usd=0.0024,
            decode_tok_s=210.0,
            cost_per_1m=0.18,
            air_gapped=True,
            kernel_passed=True,
            budget_cap_usd=0.01,
        )
        rt1.record_completion(
            tenant_id="sovereign-bank",
            preset_key="gpt-oss-120b",
            tokens=800,
            cost_usd=0.0016,
            decode_tok_s=195.0,
            cost_per_1m=0.20,
            air_gapped=False,
            kernel_passed=True,
        )
        rt1.record_completion(
            tenant_id="public-lab",
            preset_key="gpt-oss-20b",
            tokens=500,
            cost_usd=0.0005,
            decode_tok_s=300.0,
            cost_per_1m=0.10,
            air_gapped=False,
            kernel_passed=True,
            budget_cap_usd=1.0,
        )
    finally:
        rt1.close()

    assert db_path.exists()
    conn = sqlite3.connect(str(db_path))
    try:
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert str(journal_mode).lower() == "wal"

        row = conn.execute(
            """
            SELECT requests, total_tokens, total_cost_usd, air_gapped_requests, budget_cap_usd
            FROM tenant_finops
            WHERE tenant_id = ?
            """,
            ("sovereign-bank",),
        ).fetchone()
        assert row is not None
        assert row[0] == 2
        assert row[1] == 2000
        assert row[2] == pytest.approx(0.004, rel=1e-9, abs=1e-12)
        assert row[3] == 1
        assert row[4] == pytest.approx(0.01, rel=1e-9, abs=1e-12)
    finally:
        conn.close()


def test_telemetry_restart_restores_spend_and_enforces_budget_cap(tmp_path: Path) -> None:
    db_path = tmp_path / "budget_restart.sqlite"

    rt1 = TelemetryAndBanditRuntime(db_path=db_path)
    try:
        rt1.record_completion(
            tenant_id="capped-tenant",
            preset_key="gpt-oss-120b",
            tokens=1500,
            cost_usd=0.0055,
            decode_tok_s=185.0,
            cost_per_1m=0.22,
            air_gapped=True,
            kernel_passed=True,
            budget_cap_usd=0.0050,
        )
        rt1.record_completion(
            tenant_id="healthy-tenant",
            preset_key="gpt-oss-20b",
            tokens=400,
            cost_usd=0.0004,
            decode_tok_s=260.0,
            cost_per_1m=0.10,
            air_gapped=False,
            kernel_passed=True,
            budget_cap_usd=0.50,
        )
    finally:
        rt1.close()

    rt2 = TelemetryAndBanditRuntime(db_path=db_path)
    try:
        snap = rt2.snapshot()
        assert snap["totals"]["requests"] == 2
        assert snap["totals"]["tokens"] == 1900
        assert snap["totals"]["cost_usd"] == pytest.approx(0.0059, rel=1e-9, abs=1e-12)
        assert snap["totals"]["air_gapped_pinned"] == 1

        capped = snap["tenants"]["capped-tenant"]
        assert capped["requests"] == 1
        assert capped["total_tokens"] == 1500
        assert capped["total_cost_usd"] == pytest.approx(0.0055, rel=1e-9, abs=1e-12)
        assert capped["air_gapped_requests"] == 1
        assert capped["budget_cap_usd"] == pytest.approx(0.0050, rel=1e-9, abs=1e-12)

        with pytest.raises(TenantBudgetExceededError):
            rt2.check_tenant_budget("capped-tenant", None)

        # Under-cap tenant remains allowed after restart
        rt2.check_tenant_budget("healthy-tenant", None)
    finally:
        rt2.close()
