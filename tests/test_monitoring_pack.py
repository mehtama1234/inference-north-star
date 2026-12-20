"""Verification tests for the Inference North Star Grafana & Prometheus monitoring pack."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from telemetry_bandit import TelemetryAndBanditRuntime

REPO_ROOT = Path(__file__).resolve().parents[1]
MONITORING_DIR = REPO_ROOT / "deploy" / "monitoring"
GRAFANA_DASHBOARD_PATH = MONITORING_DIR / "grafana-dashboard.json"
PROMETHEUS_ALERTS_PATH = MONITORING_DIR / "prometheus-alerts.yaml"

EXPECTED_METRICS = {
    "north_star_requests_total",
    "north_star_tokens_total",
    "north_star_cost_usd_total",
    "north_star_air_gapped_pinned_total",
    "north_star_kernel_rollbacks_total",
    "north_star_bandit_ewma_tok_s",
}

EXPECTED_PANEL_TITLES = {
    "Request Rate",
    "Tokens Processed",
    "Cumulative FinOps COGS USD",
    "Air-Gapped On-Prem Pinned Requests",
    "Automated Kernel Drift Rollbacks",
    "Online Thompson-Sampling Decode tok/s by Preset",
}


def _extract_exported_prometheus_metrics() -> set[str]:
    """Parse metric names emitted by TelemetryAndBanditRuntime.render_prometheus()."""
    runtime = TelemetryAndBanditRuntime()
    exposition = runtime.render_prometheus()
    return set(re.findall(r"^# TYPE (north_star_[a-z0-9_]+) ", exposition, flags=re.MULTILINE))


def test_grafana_dashboard_valid_json_and_wired_to_real_metrics() -> None:
    assert GRAFANA_DASHBOARD_PATH.is_file(), f"Missing {GRAFANA_DASHBOARD_PATH}"
    dashboard = json.loads(GRAFANA_DASHBOARD_PATH.read_text(encoding="utf-8"))

    assert dashboard["schemaVersion"] == 39
    assert dashboard["title"] == "Inference North Star — Heterogeneous AFD & Sovereignty Telemetry"

    panels = dashboard.get("panels")
    assert isinstance(panels, list)
    assert len(panels) == 6

    panel_titles = {panel["title"] for panel in panels}
    assert panel_titles == EXPECTED_PANEL_TITLES

    referenced_metrics: set[str] = set()
    for panel in panels:
        assert "id" in panel and "type" in panel and "gridPos" in panel
        targets = panel.get("targets", [])
        assert targets, f"Panel '{panel['title']}' has no Prometheus targets"
        for target in targets:
            expr = target.get("expr", "")
            assert expr, f"Panel '{panel['title']}' target is missing 'expr'"
            referenced_metrics.update(re.findall(r"\bnorth_star_[a-z0-9_]+\b", expr))

    exported_metrics = _extract_exported_prometheus_metrics()
    assert exported_metrics == EXPECTED_METRICS
    assert referenced_metrics == exported_metrics


def test_prometheus_alerts_yaml_defines_expected_rules() -> None:
    assert PROMETHEUS_ALERTS_PATH.is_file(), f"Missing {PROMETHEUS_ALERTS_PATH}"
    doc = yaml.safe_load(PROMETHEUS_ALERTS_PATH.read_text(encoding="utf-8"))

    assert isinstance(doc, dict)
    groups = doc.get("groups")
    assert isinstance(groups, list) and len(groups) == 1

    group = groups[0]
    assert group["name"] == "inference_north_star_sla_and_safety"
    rules = group.get("rules")
    assert isinstance(rules, list) and len(rules) == 3

    rules_by_name = {rule["alert"]: rule for rule in rules}
    expected_alerts = {
        "KernelDriftRollbackAlert": (
            "increase(north_star_kernel_rollbacks_total[5m]) > 0",
            "critical",
        ),
        "BanditSiliconThroughputDropAlert": (
            "north_star_bandit_ewma_tok_s < 80",
            "warning",
        ),
        "HighInferenceBurnRateAlert": (
            "increase(north_star_cost_usd_total[1h]) > 500",
            "warning",
        ),
    }

    assert set(rules_by_name.keys()) == set(expected_alerts.keys())

    exported_metrics = _extract_exported_prometheus_metrics()
    for alert_name, (expected_expr, expected_severity) in expected_alerts.items():
        rule = rules_by_name[alert_name]
        assert rule["expr"] == expected_expr
        assert rule["labels"]["severity"] == expected_severity
        assert rule["annotations"].get("summary")
        assert rule["annotations"].get("description")

        alert_metrics = set(re.findall(r"\bnorth_star_[a-z0-9_]+\b", rule["expr"]))
        assert alert_metrics, f"Alert {alert_name} does not reference any north_star_* metric"
        assert alert_metrics.issubset(exported_metrics)
