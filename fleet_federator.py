"""Zero-dependency multi-region & geo-sovereign cluster router (Python 3.12 stdlib)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

Jurisdiction = Literal["US", "EU", "ONPREM"]
SovereignTier = Literal["global", "eu_sovereign", "air_gapped"]
RoutingPreference = Literal["latency", "cost"]


class NoEligibleClusterError(RuntimeError):
    """Raised when no healthy cluster satisfies the requested sovereignty policy."""


@dataclass
class ClusterNode:
    """Represents a single inference cluster in the federated fleet."""

    cluster_id: str
    region: str
    jurisdiction: Jurisdiction
    is_air_gapped: bool
    silicon_mix: str
    healthy: bool = True
    latency_ms: float = 25.0
    cost_per_1m_usd: float = 0.19
    utilization_pct: float = 40.0


class FleetFederationRouter:
    """Routes inference requests across multi-region clusters with strict fail-closed sovereignty."""

    def __init__(self, clusters: list[ClusterNode] | None = None) -> None:
        self._clusters: dict[str, ClusterNode] = {}
        if clusters:
            for cluster in clusters:
                self.register_cluster(cluster)

    def register_cluster(self, cluster: ClusterNode) -> None:
        """Register or replace a cluster node by cluster_id."""
        self._clusters[cluster.cluster_id] = cluster

    def get_cluster(self, cluster_id: str) -> ClusterNode:
        """Return a registered cluster by ID or raise KeyError."""
        if cluster_id not in self._clusters:
            raise KeyError(f"Unknown cluster_id: {cluster_id!r}")
        return self._clusters[cluster_id]

    def list_clusters(self) -> list[ClusterNode]:
        """Return all registered clusters."""
        return list(self._clusters.values())

    def set_health(self, cluster_id: str, healthy: bool) -> None:
        """Set the health status of a registered cluster."""
        cluster = self.get_cluster(cluster_id)
        cluster.healthy = healthy

    def mark_healthy(self, cluster_id: str) -> None:
        """Mark a registered cluster as healthy."""
        self.set_health(cluster_id, True)

    def mark_unhealthy(self, cluster_id: str) -> None:
        """Mark a registered cluster as unhealthy."""
        self.set_health(cluster_id, False)

    def route_request(
        self,
        sovereign_tier: str = "global",
        prefer: str = "latency",
    ) -> dict[str, Any]:
        """Select the optimal healthy cluster satisfying the sovereign tier and preference.

        Fail-closed guarantees:
        - ``air_gapped`` only considers healthy clusters with ``is_air_gapped=True``.
        - ``eu_sovereign`` only considers healthy clusters with ``jurisdiction == "EU"``.
        - ``global`` considers all healthy clusters and ranks by ``latency_ms`` or
          ``cost_per_1m_usd``, breaking ties by lower ``utilization_pct``.
        """
        if prefer not in ("latency", "cost"):
            raise ValueError(f"Unsupported routing preference: {prefer!r}")

        if sovereign_tier == "air_gapped":
            candidates = [
                c for c in self._clusters.values() if c.healthy and c.is_air_gapped
            ]
            if not candidates:
                raise NoEligibleClusterError(
                    "SOVEREIGN_FAIL_CLOSED_NO_AIR_GAPPED_CLUSTER"
                )
        elif sovereign_tier == "eu_sovereign":
            candidates = [
                c
                for c in self._clusters.values()
                if c.healthy and c.jurisdiction == "EU"
            ]
            if not candidates:
                raise NoEligibleClusterError("GDPR_FAIL_CLOSED_NO_EU_CLUSTER")
        elif sovereign_tier == "global":
            candidates = [c for c in self._clusters.values() if c.healthy]
            if not candidates:
                raise NoEligibleClusterError("NO_HEALTHY_CLUSTERS_AVAILABLE")
        else:
            raise ValueError(f"Unsupported sovereign_tier: {sovereign_tier!r}")

        if prefer == "latency":
            selected = min(
                candidates,
                key=lambda c: (
                    c.latency_ms,
                    c.utilization_pct,
                    c.cost_per_1m_usd,
                    c.cluster_id,
                ),
            )
        else:
            selected = min(
                candidates,
                key=lambda c: (
                    c.cost_per_1m_usd,
                    c.utilization_pct,
                    c.latency_ms,
                    c.cluster_id,
                ),
            )

        return {
            "cluster_id": selected.cluster_id,
            "region": selected.region,
            "jurisdiction": selected.jurisdiction,
            "is_air_gapped": selected.is_air_gapped,
            "silicon_mix": selected.silicon_mix,
            "sovereign_tier": sovereign_tier,
            "prefer": prefer,
            "latency_ms": selected.latency_ms,
            "cost_per_1m_usd": selected.cost_per_1m_usd,
            "utilization_pct": selected.utilization_pct,
            "eligible_cluster_count": len(candidates),
        }


def build_default_fleet() -> FleetFederationRouter:
    """Build a FleetFederationRouter pre-populated with 4 realistic global clusters."""
    return FleetFederationRouter(
        clusters=[
            ClusterNode(
                cluster_id="us-west-afd-01",
                region="us-west-2",
                jurisdiction="US",
                is_air_gapped=False,
                silicon_mix="B200-Prefill + Rubin-CPX-Decode (AFD)",
                healthy=True,
                latency_ms=18.0,
                cost_per_1m_usd=0.22,
                utilization_pct=42.0,
            ),
            ClusterNode(
                cluster_id="us-east-etched-01",
                region="us-east-1",
                jurisdiction="US",
                is_air_gapped=False,
                silicon_mix="Etched-Sohu-ASIC",
                healthy=True,
                latency_ms=26.0,
                cost_per_1m_usd=0.11,
                utilization_pct=35.0,
            ),
            ClusterNode(
                cluster_id="eu-central-gdpr-01",
                region="eu-central-1",
                jurisdiction="EU",
                is_air_gapped=False,
                silicon_mix="H200-Prefill + B200-Decode (AFD)",
                healthy=True,
                latency_ms=34.0,
                cost_per_1m_usd=0.24,
                utilization_pct=38.0,
            ),
            ClusterNode(
                cluster_id="onprem-hipaa-01",
                region="onprem-hipaa-01",
                jurisdiction="ONPREM",
                is_air_gapped=True,
                silicon_mix="DGX-B200-AirGapped",
                healthy=True,
                latency_ms=45.0,
                cost_per_1m_usd=0.35,
                utilization_pct=28.0,
            ),
        ]
    )
