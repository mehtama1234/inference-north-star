"""Tests for the enterprise Kubernetes Helm chart under deploy/helm/inference-north-star/."""

from pathlib import Path
import pytest

CHART_DIR = Path(__file__).resolve().parent.parent / "deploy" / "helm" / "inference-north-star"
TEMPLATES_DIR = CHART_DIR / "templates"

EXPECTED_FILES = [
    CHART_DIR / "Chart.yaml",
    CHART_DIR / "values.yaml",
    TEMPLATES_DIR / "deployment.yaml",
    TEMPLATES_DIR / "service.yaml",
    TEMPLATES_DIR / "hpa.yaml",
    TEMPLATES_DIR / "networkpolicy.yaml",
]


@pytest.mark.parametrize("path", EXPECTED_FILES, ids=lambda p: str(p.relative_to(CHART_DIR)))
def test_helm_chart_files_exist(path: Path) -> None:
    assert path.is_file(), f"Missing expected Helm chart file: {path}"


def test_chart_metadata() -> None:
    content = (CHART_DIR / "Chart.yaml").read_text(encoding="utf-8")
    assert "apiVersion: v2" in content
    assert "name: inference-north-star" in content
    assert "version: 1.0.0" in content
    assert 'appVersion: "9.0.0"' in content


def test_values_defaults() -> None:
    content = (CHART_DIR / "values.yaml").read_text(encoding="utf-8")
    assert "replicaCount: 3" in content
    assert "8765" in content
    assert "requireAuth: true" in content
    assert "rps: 50" in content
    assert "airGappedNetworkPolicy: true" in content
    assert "minReplicas: 3" in content
    assert "maxReplicas: 20" in content
    assert "scrape: true" in content


def test_deployment_security_probes_and_observability() -> None:
    content = (TEMPLATES_DIR / "deployment.yaml").read_text(encoding="utf-8")
    assert "kind: Deployment" in content
    assert "runAsNonRoot: true" in content
    assert "allowPrivilegeEscalation: false" in content
    assert "readOnlyRootFilesystem: true" in content
    assert "livenessProbe:" in content
    assert "readinessProbe:" in content
    assert "/api/health" in content
    assert "NORTH_STAR_REQUIRE_AUTH" in content
    assert "NORTH_STAR_RATE_LIMIT_RPS" in content
    assert "prometheus.io/scrape" in content


def test_service_clusterip_port_mapping() -> None:
    content = (TEMPLATES_DIR / "service.yaml").read_text(encoding="utf-8")
    assert "kind: Service" in content
    assert "ClusterIP" in content
    assert "80" in content
    assert "8765" in content


def test_hpa_autoscaling_v2() -> None:
    content = (TEMPLATES_DIR / "hpa.yaml").read_text(encoding="utf-8")
    assert "apiVersion: autoscaling/v2" in content
    assert "kind: HorizontalPodAutoscaler" in content
    assert "minReplicas" in content
    assert "maxReplicas" in content


def test_network_policy_air_gapped_rfc1918_and_dns() -> None:
    content = (TEMPLATES_DIR / "networkpolicy.yaml").read_text(encoding="utf-8")
    assert "airGappedNetworkPolicy" in content
    assert "kind: NetworkPolicy" in content
    assert "Egress" in content
    for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"):
        assert cidr in content, f"Missing RFC1918 CIDR {cidr} in networkpolicy.yaml"
    assert "port: 53" in content
