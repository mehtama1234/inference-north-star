"""Pytest suite for multi-region & geo-sovereign FleetFederationRouter."""

from __future__ import annotations

import pytest

from fleet_federator import (
    ClusterNode,
    FleetFederationRouter,
    NoEligibleClusterError,
    build_default_fleet,
)


def test_default_fleet_contains_four_clusters() -> None:
    router = build_default_fleet()
    clusters = router.list_clusters()
    assert len(clusters) == 4
    jurisdictions = {c.jurisdiction for c in clusters}
    assert jurisdictions == {"US", "EU", "ONPREM"}
    assert any(c.is_air_gapped for c in clusters)


def test_eu_sovereign_routes_only_to_eu_never_us() -> None:
    router = build_default_fleet()

    # Even though US clusters are faster and cheaper, EU sovereign must stay in EU.
    decision_latency = router.route_request(sovereign_tier="eu_sovereign", prefer="latency")
    decision_cost = router.route_request(sovereign_tier="eu_sovereign", prefer="cost")

    assert decision_latency["cluster_id"] == "eu-central-gdpr-01"
    assert decision_latency["jurisdiction"] == "EU"
    assert decision_cost["cluster_id"] == "eu-central-gdpr-01"
    assert decision_cost["jurisdiction"] == "EU"


def test_eu_sovereign_fails_closed_when_eu_cluster_unhealthy() -> None:
    router = build_default_fleet()
    router.mark_unhealthy("eu-central-gdpr-01")

    with pytest.raises(NoEligibleClusterError, match="GDPR_FAIL_CLOSED_NO_EU_CLUSTER"):
        router.route_request(sovereign_tier="eu_sovereign", prefer="latency")

    with pytest.raises(NoEligibleClusterError, match="GDPR_FAIL_CLOSED_NO_EU_CLUSTER"):
        router.route_request(sovereign_tier="eu_sovereign", prefer="cost")


def test_air_gapped_routes_only_to_air_gapped_cluster() -> None:
    router = build_default_fleet()
    decision = router.route_request(sovereign_tier="air_gapped", prefer="latency")

    assert decision["cluster_id"] == "onprem-hipaa-01"
    assert decision["is_air_gapped"] is True
    assert decision["jurisdiction"] == "ONPREM"


def test_air_gapped_fails_closed_when_onprem_unhealthy() -> None:
    router = build_default_fleet()
    router.mark_unhealthy("onprem-hipaa-01")

    with pytest.raises(
        NoEligibleClusterError,
        match="SOVEREIGN_FAIL_CLOSED_NO_AIR_GAPPED_CLUSTER",
    ):
        router.route_request(sovereign_tier="air_gapped", prefer="latency")


def test_global_prefer_latency_vs_cost() -> None:
    router = build_default_fleet()

    by_latency = router.route_request(sovereign_tier="global", prefer="latency")
    by_cost = router.route_request(sovereign_tier="global", prefer="cost")

    assert by_latency["cluster_id"] == "us-west-afd-01"
    assert by_cost["cluster_id"] == "us-east-etched-01"
    assert by_latency["latency_ms"] < by_cost["latency_ms"]
    assert by_cost["cost_per_1m_usd"] < by_latency["cost_per_1m_usd"]


def test_global_failover_when_primary_us_cluster_goes_down() -> None:
    router = build_default_fleet()

    initial = router.route_request(sovereign_tier="global", prefer="latency")
    assert initial["cluster_id"] == "us-west-afd-01"

    # Primary US-West goes down -> clean failover to next-lowest latency (US-East Etched).
    router.mark_unhealthy("us-west-afd-01")
    failover = router.route_request(sovereign_tier="global", prefer="latency")
    assert failover["cluster_id"] == "us-east-etched-01"

    # Recovery restores primary routing.
    router.mark_healthy("us-west-afd-01")
    recovered = router.route_request(sovereign_tier="global", prefer="latency")
    assert recovered["cluster_id"] == "us-west-afd-01"


def test_tie_breaking_uses_lower_utilization_pct() -> None:
    router = FleetFederationRouter(
        clusters=[
            ClusterNode(
                cluster_id="us-high-util",
                region="us-west-2",
                jurisdiction="US",
                is_air_gapped=False,
                silicon_mix="B200",
                latency_ms=20.0,
                cost_per_1m_usd=0.15,
                utilization_pct=82.0,
            ),
            ClusterNode(
                cluster_id="us-low-util",
                region="us-east-2",
                jurisdiction="US",
                is_air_gapped=False,
                silicon_mix="B200",
                latency_ms=20.0,
                cost_per_1m_usd=0.15,
                utilization_pct=21.0,
            ),
        ]
    )

    assert router.route_request(sovereign_tier="global", prefer="latency")["cluster_id"] == "us-low-util"
    assert router.route_request(sovereign_tier="global", prefer="cost")["cluster_id"] == "us-low-util"


def test_global_fails_closed_when_all_clusters_unhealthy() -> None:
    router = build_default_fleet()
    for cluster in router.list_clusters():
        router.mark_unhealthy(cluster.cluster_id)

    with pytest.raises(NoEligibleClusterError, match="NO_HEALTHY_CLUSTERS_AVAILABLE"):
        router.route_request(sovereign_tier="global", prefer="latency")


def test_invalid_tier_or_preference_raises_value_error() -> None:
    router = build_default_fleet()

    with pytest.raises(ValueError, match="Unsupported sovereign_tier"):
        router.route_request(sovereign_tier="mars_sovereign")

    with pytest.raises(ValueError, match="Unsupported routing preference"):
        router.route_request(sovereign_tier="global", prefer="vibes")


def test_unknown_cluster_health_update_raises_key_error() -> None:
    router = build_default_fleet()
    with pytest.raises(KeyError, match="Unknown cluster_id"):
        router.mark_unhealthy("nonexistent-cluster")
