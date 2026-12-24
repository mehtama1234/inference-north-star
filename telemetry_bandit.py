"""Live Multi-Tenant FinOps Ledger, Online Thompson-Sampling Silicon Bandit & Prometheus Exporter.

Milestone 11:
  - Tracks per-tenant requests, tokens, cumulative USD spend, air-gapped sovereign locks,
    and enforces hard per-tenant dollar budget caps (`TenantBudgetExceededError`).
  - Maintains Beta/EWMA posteriors across all 4 mixed-silicon presets so `"model": "auto"`
    on `/v1/chat/completions` adaptively selects the highest-reward verified silicon pool.
  - Exports scrape-ready Prometheus exposition text (`GET /metrics`) and JSON (`GET /api/telemetry`).
"""

from __future__ import annotations

import random
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from state_store import NorthStarStateStore


class TenantBudgetExceededError(RuntimeError):
    """Raised when a tenant's cumulative spend reaches or exceeds its configured dollar cap."""


@dataclass
class TenantRecord:
    tenant_id: str
    requests: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    air_gapped_requests: int = 0
    budget_cap_usd: float | None = None


@dataclass
class BanditArm:
    preset_key: str
    alpha: float = 2.0
    beta: float = 1.0
    pulls: int = 0
    ewma_tok_s: float = 180.0
    ewma_cost_per_1m: float = 0.20


class TelemetryAndBanditRuntime:
    """Thread-safe live telemetry store, FinOps budget guard, and Thompson-Sampling bandit."""

    def __init__(
        self,
        presets: list[str] | None = None,
        seed: int = 2026,
        db_path: str | Path | None = None,
    ) -> None:
        self._lock = threading.Lock()
        self._rng = random.Random(seed)
        keys = presets or ["gpt-oss-120b", "kimi-k3-mla", "gpt-oss-20b", "guide-32b-chiplet"]
        self._arms: dict[str, BanditArm] = {k: BanditArm(preset_key=k) for k in keys}
        self._tenants: dict[str, TenantRecord] = {}
        self.total_requests = 0
        self.total_tokens = 0
        self.total_cost_usd = 0.0
        self.total_air_gapped_pinned = 0
        self.total_kernel_rollbacks = 0
        self._store: NorthStarStateStore | None = None

        if db_path is not None:
            self._store = NorthStarStateStore(db_path)
            for row in self._store.list_tenants():
                rec = TenantRecord(
                    tenant_id=row["tenant_id"],
                    requests=int(row["requests"]),
                    total_tokens=int(row["total_tokens"]),
                    total_cost_usd=round(float(row["total_cost_usd"]), 8),
                    air_gapped_requests=int(row["air_gapped_requests"]),
                    budget_cap_usd=(
                        float(row["budget_cap_usd"])
                        if row["budget_cap_usd"] is not None
                        else None
                    ),
                )
                self._tenants[rec.tenant_id] = rec
                self.total_requests += rec.requests
                self.total_tokens += rec.total_tokens
                self.total_cost_usd = round(self.total_cost_usd + rec.total_cost_usd, 8)
                self.total_air_gapped_pinned += rec.air_gapped_requests

    def close(self) -> None:
        """Close the underlying SQLite state store if configured."""
        with self._lock:
            if self._store is not None:
                self._store.close()

    def reset(self) -> None:
        with self._lock:
            for k in list(self._arms.keys()):
                self._arms[k] = BanditArm(preset_key=k)
            self._tenants.clear()
            self.total_requests = 0
            self.total_tokens = 0
            self.total_cost_usd = 0.0
            self.total_air_gapped_pinned = 0
            self.total_kernel_rollbacks = 0

    def select_preset_auto(self) -> str:
        """Thompson Sampling over Beta(alpha, beta) scaled by EWMA tok/s efficiency."""
        with self._lock:
            best_key = "gpt-oss-120b"
            best_score = -1.0
            for key, arm in self._arms.items():
                sample = self._rng.betavariate(arm.alpha, arm.beta)
                efficiency_bonus = min(1.5, arm.ewma_tok_s / 180.0)
                score = sample * efficiency_bonus
                if score > best_score:
                    best_score = score
                    best_key = key
            return best_key

    def check_tenant_budget(self, tenant_id: str, budget_cap_usd: float | None) -> None:
        with self._lock:
            rec = self._tenants.get(tenant_id)
            cap = budget_cap_usd if budget_cap_usd is not None else (rec.budget_cap_usd if rec else None)
            if cap is not None and rec is not None and rec.total_cost_usd >= cap:
                raise TenantBudgetExceededError(
                    f"Tenant '{tenant_id}' exceeded budget cap (${rec.total_cost_usd:.6f} >= ${cap:.6f})."
                )

    def record_completion(
        self,
        *,
        tenant_id: str,
        preset_key: str,
        tokens: int,
        cost_usd: float,
        decode_tok_s: float,
        cost_per_1m: float,
        air_gapped: bool,
        kernel_passed: bool,
        budget_cap_usd: float | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            rec = self._tenants.get(tenant_id)
            if rec is None:
                rec = TenantRecord(tenant_id=tenant_id, budget_cap_usd=budget_cap_usd)
                self._tenants[tenant_id] = rec
            elif budget_cap_usd is not None:
                rec.budget_cap_usd = budget_cap_usd

            rec.requests += 1
            rec.total_tokens += int(tokens)
            rec.total_cost_usd = round(rec.total_cost_usd + float(cost_usd), 8)
            if air_gapped:
                rec.air_gapped_requests += 1

            self.total_requests += 1
            self.total_tokens += int(tokens)
            self.total_cost_usd = round(self.total_cost_usd + float(cost_usd), 8)
            if air_gapped:
                self.total_air_gapped_pinned += 1
            if not kernel_passed:
                self.total_kernel_rollbacks += 1

            arm = self._arms.setdefault(preset_key, BanditArm(preset_key=preset_key))
            arm.pulls += 1
            # Update EWMA (decay 0.3) and Beta posterior
            arm.ewma_tok_s = round(0.7 * arm.ewma_tok_s + 0.3 * float(decode_tok_s), 2)
            arm.ewma_cost_per_1m = round(0.7 * arm.ewma_cost_per_1m + 0.3 * float(cost_per_1m), 4)
            if kernel_passed and decode_tok_s >= 100.0:
                arm.alpha += 1.0
            else:
                arm.beta += 1.0

            if self._store is not None:
                self._store.upsert_tenant_usage(
                    tenant_id=tenant_id,
                    requests=1,
                    tokens=int(tokens),
                    cost_usd=float(cost_usd),
                    air_gapped=bool(air_gapped),
                    budget_cap_usd=budget_cap_usd,
                )

            return asdict(rec)

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "totals": {
                    "requests": self.total_requests,
                    "tokens": self.total_tokens,
                    "cost_usd": round(self.total_cost_usd, 8),
                    "air_gapped_pinned": self.total_air_gapped_pinned,
                    "kernel_rollbacks": self.total_kernel_rollbacks,
                },
                "bandit_arms": {k: asdict(v) for k, v in self._arms.items()},
                "tenants": {k: asdict(v) for k, v in self._tenants.items()},
            }

    def render_prometheus(self) -> str:
        snap = self.snapshot()
        t = snap["totals"]
        lines = [
            "# HELP north_star_requests_total Total inference requests served by the AFD gateway.",
            "# TYPE north_star_requests_total counter",
            f"north_star_requests_total {t['requests']}",
            "# HELP north_star_tokens_total Total tokens processed across all tenants.",
            "# TYPE north_star_tokens_total counter",
            f"north_star_tokens_total {t['tokens']}",
            "# HELP north_star_cost_usd_total Cumulative estimated inference COGS in USD.",
            "# TYPE north_star_cost_usd_total counter",
            f"north_star_cost_usd_total {t['cost_usd']:.8f}",
            "# HELP north_star_air_gapped_pinned_total Requests strictly pinned on-prem via sovereignty invariant.",
            "# TYPE north_star_air_gapped_pinned_total counter",
            f"north_star_air_gapped_pinned_total {t['air_gapped_pinned']}",
            "# HELP north_star_kernel_rollbacks_total Automated rollbacks triggered by numerical drift.",
            "# TYPE north_star_kernel_rollbacks_total counter",
            f"north_star_kernel_rollbacks_total {t['kernel_rollbacks']}",
            "# HELP north_star_bandit_ewma_tok_s Online Thompson-Sampling EWMA decode tok/s per silicon preset.",
            "# TYPE north_star_bandit_ewma_tok_s gauge",
        ]
        for key, arm in snap["bandit_arms"].items():
            lines.append(f'north_star_bandit_ewma_tok_s{{preset="{key}"}} {arm["ewma_tok_s"]}')
        return "\n".join(lines) + "\n"


GLOBAL_TELEMETRY = TelemetryAndBanditRuntime()
