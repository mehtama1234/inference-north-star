"""Unit tests for stateful prefix-affinity KV-cache routing."""

from __future__ import annotations

import pytest

from prefix_cache_router import (
    PrefixCacheRouter,
    ReplicaState,
    build_default_prefix_router,
)


class FakeClock:
    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_cold_write_then_warm_hit_preserves_discount() -> None:
    clock = FakeClock()
    router = build_default_prefix_router(ttl_s=300.0, clock=clock)
    prefix = "You are a sovereign enterprise inference assistant.\nFollow policy v2."

    first = router.route_prefix(prefix_text=prefix, prompt_tokens=100_000)
    assert first["cache_status"] == "COLD_WRITE"
    assert first["cost_multiplier"] == pytest.approx(1.25)
    assert first["savings_vs_cold_pct"] == pytest.approx(0.0)
    assert first["chosen_replica"] == "afd-onprem-01"
    assert len(str(first["prefix_hash"])) == 16
    assert first["sovereign_tier"] == "global"

    # Normalized whitespace should hash to the exact same prefix and hit warm cache.
    clock.advance(15.0)
    second = router.route_prefix(
        prefix_text="  You are a sovereign enterprise inference assistant.   Follow policy v2.  ",
        prompt_tokens=100_000,
    )
    assert second["cache_status"] == "WARM_HIT"
    assert second["chosen_replica"] == first["chosen_replica"]
    assert second["prefix_hash"] == first["prefix_hash"]
    assert second["cost_multiplier"] == pytest.approx(0.10)
    assert second["savings_vs_cold_pct"] > 90.0
    assert second["savings_vs_cold_pct"] == pytest.approx(92.0)
    assert second["effective_cost_usd"] < first["effective_cost_usd"]


def test_saturated_leased_replica_reroutes_to_healthy_replica() -> None:
    clock = FakeClock()
    router = build_default_prefix_router(ttl_s=300.0, clock=clock)
    prefix = "Shared financial filings system prompt"

    first = router.route_prefix(prefix_text=prefix, prompt_tokens=8192)
    assert first["chosen_replica"] == "afd-onprem-01"
    assert first["cache_status"] == "COLD_WRITE"

    # Saturate the leased replica above the 88% KV-cache watermark.
    router.replicas["afd-onprem-01"].kv_util_pct = 92.0

    rerouted = router.route_prefix(prefix_text=prefix, prompt_tokens=8192)
    assert rerouted["chosen_replica"] == "afd-onprem-02"
    assert rerouted["cache_status"] == "COLD_WRITE"
    assert rerouted["cost_multiplier"] == pytest.approx(1.25)

    # Subsequent request should now have warm affinity to the new healthy replica.
    follow_up = router.route_prefix(prefix_text=prefix, prompt_tokens=8192)
    assert follow_up["chosen_replica"] == "afd-onprem-02"
    assert follow_up["cache_status"] == "WARM_HIT"
    assert follow_up["cost_multiplier"] == pytest.approx(0.10)


def test_ttl_expiration_evicts_stale_lease() -> None:
    clock = FakeClock(start=500.0)
    router = build_default_prefix_router(ttl_s=300.0, clock=clock)
    prefix = "Long-context legal contract preamble"

    first = router.route_prefix(prefix_text=prefix, prompt_tokens=16_384)
    assert first["cache_status"] == "COLD_WRITE"
    assert first["chosen_replica"] == "afd-onprem-01"
    assert first["prefix_hash"] in router.active_leases()

    # Still warm just before TTL expiry.
    clock.advance(299.0)
    warm = router.route_prefix(prefix_text=prefix, prompt_tokens=16_384)
    assert warm["cache_status"] == "WARM_HIT"
    assert warm["chosen_replica"] == "afd-onprem-01"

    # Advance past TTL; make afd-onprem-02 less utilized so eviction + re-selection is visible.
    clock.advance(2.0)
    assert router.active_leases() == {}

    router.replicas["afd-onprem-01"].kv_util_pct = 60.0
    router.replicas["afd-onprem-02"].kv_util_pct = 20.0

    after_expiry = router.route_prefix(prefix_text=prefix, prompt_tokens=16_384)
    assert after_expiry["cache_status"] == "COLD_WRITE"
    assert after_expiry["cost_multiplier"] == pytest.approx(1.25)
    assert after_expiry["chosen_replica"] == "afd-onprem-02"


def test_air_gapped_never_routes_to_cloud_burst_even_when_on_prem_busy() -> None:
    clock = FakeClock()
    router = build_default_prefix_router(ttl_s=300.0, clock=clock)

    # On-prem replicas are heavily loaded while cloud-burst-01 is nearly idle.
    router.replicas["afd-onprem-01"].kv_util_pct = 94.0
    router.replicas["afd-onprem-02"].kv_util_pct = 91.0
    router.replicas["cloud-burst-01"].kv_util_pct = 5.0

    # Even if a global request first establishes a lease on cloud-burst-01 for the same prefix,
    # an air_gapped request must NEVER route to cloud-burst-01.
    prefix = "Classified defense telemetry system prompt"
    global_res = router.route_prefix(
        prefix_text=prefix, prompt_tokens=8192, sovereign_tier="global"
    )
    assert global_res["chosen_replica"] == "cloud-burst-01"

    for _ in range(5):
        air_res = router.route_prefix(
            prefix_text=prefix, prompt_tokens=8192, sovereign_tier="air_gapped"
        )
        assert air_res["chosen_replica"] != "cloud-burst-01"
        assert air_res["chosen_replica"] == "afd-onprem-02"
        assert air_res["sovereign_tier"] == "air_gapped"


def test_air_gapped_raises_when_no_on_prem_replicas_exist() -> None:
    router = PrefixCacheRouter(
        [ReplicaState(replica_id="cloud-only-01", is_on_prem=False, kv_util_pct=10.0)]
    )
    with pytest.raises(ValueError, match="No eligible replicas"):
        router.route_prefix(prefix_text="secret", sovereign_tier="air_gapped")
