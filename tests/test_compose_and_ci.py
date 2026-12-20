"""Tests verifying deploy/docker-compose.yml and .github/workflows/ci.yml."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
COMPOSE_FILE = REPO_ROOT / "deploy" / "docker-compose.yml"
CI_FILE = REPO_ROOT / ".github" / "workflows" / "ci.yml"


def test_docker_compose_defines_gateway_and_prometheus() -> None:
    assert COMPOSE_FILE.exists(), f"Missing {COMPOSE_FILE}"
    text = COMPOSE_FILE.read_text(encoding="utf-8")

    # Gateway service definition
    assert "north-star-gateway:" in text
    assert "context: .." in text
    assert "dockerfile: deploy/Dockerfile" in text
    assert "8765:8765" in text
    assert "NORTH_STAR_HOST" in text
    assert "NORTH_STAR_PORT" in text
    assert "NORTH_STAR_REQUIRE_AUTH" in text
    assert "../evidence:/app/evidence" in text
    assert "/api/health" in text

    # Prometheus service definition
    assert "prometheus:" in text
    assert "prom/prometheus:v2.55.1" in text
    assert "9090:9090" in text
    assert "./prometheus-scrape.yaml:/etc/prometheus/prometheus.yml:ro" in text
    assert "depends_on:" in text


def test_github_actions_ci_runs_pytest_and_node_check() -> None:
    assert CI_FILE.exists(), f"Missing {CI_FILE}"
    text = CI_FILE.read_text(encoding="utf-8")

    assert "node --check app.js" in text
    assert "python -m pytest -v" in text
    # Ensure CI is no longer restricted to only test_ui_laws.py
    assert "pytest -v tests/test_ui_laws.py" not in text
