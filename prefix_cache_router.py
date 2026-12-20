"""Zero-dependency stateful prefix-affinity KV-cache router (RadixAttention economics)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import time


WARM_HIT_COST_MULTIPLIER = 0.10
COLD_WRITE_COST_MULTIPLIER = 1.25
KV_SATURATION_THRESHOLD_PCT = 88.0


@dataclass
class ReplicaState:
    """Runtime KV-cache and pricing state for a single inference replica."""

    replica_id: str
    is_on_prem: bool
    kv_util_pct: float = 35.0
    base_cost_per_1m_usd: float = 0.20


class PrefixCacheRouter:
    """Stateful prefix-affinity router preserving RadixAttention / prompt-cache discounts."""

    def __init__(
        self,
        replicas: list[ReplicaState],
        *,
        ttl_s: float = 300.0,
        clock: Callable[[], float] | None = None,
        kv_saturation_threshold_pct: float = KV_SATURATION_THRESHOLD_PCT,
    ) -> None:
        if not replicas:
            raise ValueError("PrefixCacheRouter requires at least one replica")
        if ttl_s <= 0:
            raise ValueError("ttl_s must be positive")

        self.replicas: dict[str, ReplicaState] = {r.replica_id: r for r in replicas}
        self.ttl_s = float(ttl_s)
        self.kv_saturation_threshold_pct = float(kv_saturation_threshold_pct)
        self._clock: Callable[[], float] = clock or time.monotonic
        # prefix_hash -> (replica_id, expires_ts)
        self._leases: dict[str, tuple[str, float]] = {}

    @staticmethod
    def normalize_prefix(prefix_text: str) -> str:
        """Normalize leading/trailing and internal whitespace before hashing."""
        return " ".join(prefix_text.strip().split())

    @classmethod
    def hash_prefix(cls, prefix_text: str) -> str:
        """Return a 16-hex-char SHA-256 digest for the normalized prefix."""
        normalized = cls.normalize_prefix(prefix_text)
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]

    def evict_expired(self) -> int:
        """Evict all expired warm leases and return the number removed."""
        now = self._clock()
        expired = [k for k, (_, exp) in self._leases.items() if now >= exp]
        for key in expired:
            del self._leases[key]
        return len(expired)

    def active_leases(self) -> dict[str, tuple[str, float]]:
        """Return a snapshot of non-expired warm leases."""
        self.evict_expired()
        return dict(self._leases)

    def route_prefix(
        self,
        *,
        prefix_text: str,
        prompt_tokens: int = 8192,
        sovereign_tier: str = "global",
    ) -> dict[str, object]:
        """Route a prefix request with warm-lease affinity, saturation failover, and sovereignty enforcement."""
        if prompt_tokens < 0:
            raise ValueError("prompt_tokens must be non-negative")

        eligible = [
            replica
            for replica in self.replicas.values()
            if sovereign_tier != "air_gapped" or replica.is_on_prem
        ]
        if not eligible:
            raise ValueError(
                f"No eligible replicas available for sovereign_tier={sovereign_tier!r}"
            )
        eligible_by_id = {replica.replica_id: replica for replica in eligible}

        now = self._clock()
        prefix_hash = self.hash_prefix(prefix_text)

        chosen: ReplicaState | None = None
        cache_status = "COLD_WRITE"
        cost_multiplier = COLD_WRITE_COST_MULTIPLIER

        lease = self._leases.get(prefix_hash)
        if lease is not None:
            leased_replica_id, expires_ts = lease
            if now >= expires_ts:
                del self._leases[prefix_hash]
            else:
                leased_replica = eligible_by_id.get(leased_replica_id)
                if (
                    leased_replica is not None
                    and leased_replica.kv_util_pct < self.kv_saturation_threshold_pct
                ):
                    chosen = leased_replica
                    cache_status = "WARM_HIT"
                    cost_multiplier = WARM_HIT_COST_MULTIPLIER

        if chosen is None:
            chosen = min(
                eligible,
                key=lambda replica: (replica.kv_util_pct, replica.replica_id),
            )
            self._leases[prefix_hash] = (chosen.replica_id, now + self.ttl_s)
            cache_status = "COLD_WRITE"
            cost_multiplier = COLD_WRITE_COST_MULTIPLIER

        base_cost_usd = (prompt_tokens / 1_000_000.0) * chosen.base_cost_per_1m_usd
        effective_cost_usd = base_cost_usd * cost_multiplier
        savings_vs_cold_pct = (
            (1.0 - (cost_multiplier / COLD_WRITE_COST_MULTIPLIER)) * 100.0
        )

        return {
            "chosen_replica": chosen.replica_id,
            "prefix_hash": prefix_hash,
            "cache_status": cache_status,
            "cost_multiplier": cost_multiplier,
            "effective_cost_usd": round(effective_cost_usd, 8),
            "savings_vs_cold_pct": round(savings_vs_cold_pct, 2),
            "sovereign_tier": sovereign_tier,
        }


def build_default_prefix_router(
    *,
    ttl_s: float = 300.0,
    clock: Callable[[], float] | None = None,
) -> PrefixCacheRouter:
    """Build the default 3-replica prefix-affinity router (2 on-prem, 1 cloud burst)."""
    replicas = [
        ReplicaState(
            replica_id="afd-onprem-01",
            is_on_prem=True,
            kv_util_pct=30.0,
            base_cost_per_1m_usd=0.20,
        ),
        ReplicaState(
            replica_id="afd-onprem-02",
            is_on_prem=True,
            kv_util_pct=45.0,
            base_cost_per_1m_usd=0.20,
        ),
        ReplicaState(
            replica_id="cloud-burst-01",
            is_on_prem=False,
            kv_util_pct=55.0,
            base_cost_per_1m_usd=0.25,
        ),
    ]
    return PrefixCacheRouter(replicas, ttl_s=ttl_s, clock=clock)
