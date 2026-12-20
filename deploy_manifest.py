"""Production Policy-as-Code & Kubernetes/Docker/Prometheus Deployment Pack Generator.

Milestone 13:
  Generates production-ready deployment manifests derived from verified North Star contracts:
    - deploy/fabric-policy.json      (Sovereignty, Canary 5/25/100, Numerical Cosine, 20kW Rack Policy)
    - deploy/Dockerfile              (Zero-dependency Python 3.12 non-root container)
    - deploy/k8s-deployment.yaml     (Deployment + Service + /api/health probes + /metrics annotations)
    - deploy/prometheus-scrape.yaml  (Prometheus scrape job for GET /metrics)

  Includes a deterministic Policy-as-Code Validator (`validate_deploy_pack`) ensuring
  zero drift on sovereignty, canary safety, numerical tolerance, and epistemic honesty.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from canary_engine import run_canary_rollout
from rack_physics import audit_rack_physics

APP_DIR = Path(__file__).resolve().parent
DEPLOY_DIR = APP_DIR / "deploy"


def generate_deploy_pack(
    *,
    namespace: str = "inference-north-star",
    replicas: int = 3,
    port: int = 8765,
    write_disk: bool = True,
) -> dict[str, Any]:
    """Generate and validate all production deployment artifacts."""
    replicas = max(1, min(64, int(replicas)))
    canary = run_canary_rollout(preset_key="kimi-k3-mla", inject_drift=False, write_receipt=False)
    rack = audit_rack_physics(nodes_per_rack=4, rack_breaker_kw=20.0, write_receipt=False)

    policy: dict[str, Any] = {
        "schema": "inference_north_star.fabric_policy.v1",
        "generated_unix_ts": int(time.time()),
        "namespace": namespace,
        "replicas": replicas,
        "sovereignty": {
            "air_gapped_spillover_allowed": False,
            "air_gapped_invariant": "ENFORCED_ON_PREM_NEVER_SPILL",
        },
        "kernel_verification": {
            "numerical_cosine_min": 0.995,
            "max_abs_error_lte": 0.015,
            "canary_rollout_stages_pct": [5, 25, 100],
            "auto_abort_on_drift": True,
            "verified_canary_sha256": canary["canary_sha256"],
        },
        "rack_envelope": {
            "max_rack_breaker_kw": 20.0,
            "expected_afd_rack_kw": rack["nominal"]["heterogeneous_afd"]["rack_it_power_kw"],
            "cooling_regime": rack["nominal"]["heterogeneous_afd"]["cooling_regime"],
            "verified_rack_sha256": rack["audit_sha256"],
        },
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
        },
    }

    dockerfile = f"""FROM python:3.12-slim
WORKDIR /app
RUN useradd -m -u 10001 northstar
COPY . /app
USER northstar
EXPOSE {port}
ENV NORTH_STAR_HOST=0.0.0.0
ENV NORTH_STAR_PORT={port}
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:{port}/api/health')"
CMD ["python", "server.py"]
"""

    k8s_yaml = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: inference-north-star-gateway
  namespace: {namespace}
  labels:
    app: inference-north-star
    epistemic-mode: pre-silicon-simulation
spec:
  replicas: {replicas}
  selector:
    matchLabels:
      app: inference-north-star
  template:
    metadata:
      labels:
        app: inference-north-star
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "{port}"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: gateway
          image: inference-north-star:1.0.0
          ports:
            - containerPort: {port}
          env:
            - name: NORTH_STAR_HOST
              value: "0.0.0.0"
            - name: NORTH_STAR_PORT
              value: "{port}"
          readinessProbe:
            httpGet:
              path: /api/health
              port: {port}
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /api/health
              port: {port}
            initialDelaySeconds: 15
            periodSeconds: 20
---
apiVersion: v1
kind: Service
metadata:
  name: inference-north-star-svc
  namespace: {namespace}
spec:
  selector:
    app: inference-north-star
  ports:
    - protocol: TCP
      port: 80
      targetPort: {port}
"""

    prom_yaml = f"""scrape_configs:
  - job_name: "inference-north-star-gateway"
    metrics_path: "/metrics"
    scrape_interval: 15s
    static_configs:
      - targets: ["inference-north-star-svc.{namespace}.svc.cluster.local:80"]
"""

    files = {
        "fabric-policy.json": json.dumps(policy, indent=2),
        "Dockerfile": dockerfile,
        "k8s-deployment.yaml": k8s_yaml,
        "prometheus-scrape.yaml": prom_yaml,
    }

    if write_disk:
        DEPLOY_DIR.mkdir(parents=True, exist_ok=True)
        for fname, content in files.items():
            (DEPLOY_DIR / fname).write_text(content, encoding="utf-8")

    validation = validate_deploy_pack(policy, dockerfile, k8s_yaml, prom_yaml)

    canonical = json.dumps(
        {"policy": policy, "validation": validation},
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    pack_sha256 = hashlib.sha256(canonical).hexdigest()

    return {
        "schema": "inference_north_star.deploy_pack.v1",
        "deploy_dir": str(DEPLOY_DIR),
        "files_generated": list(files.keys()),
        "policy": policy,
        "validation": validation,
        "deploy_pack_sha256": pack_sha256,
    }


def validate_deploy_pack(
    policy: dict[str, Any],
    dockerfile: str,
    k8s_yaml: str,
    prom_yaml: str,
) -> dict[str, Any]:
    """Enforce zero-drift production policy-as-code guardrails."""
    checks = {
        "air_gapped_spillover_forbidden": policy["sovereignty"]["air_gapped_spillover_allowed"] is False,
        "canary_stages_5_25_100": policy["kernel_verification"]["canary_rollout_stages_pct"] == [5, 25, 100],
        "numerical_cosine_gte_0995": policy["kernel_verification"]["numerical_cosine_min"] >= 0.995,
        "rack_within_20kw_air_cooled": policy["rack_envelope"]["expected_afd_rack_kw"] <= 20.0,
        "non_root_docker_user": "USER northstar" in dockerfile,
        "k8s_health_and_prom_annotations": ("/api/health" in k8s_yaml and 'prometheus.io/path: "/metrics"' in k8s_yaml),
        "prometheus_scrape_configured": 'metrics_path: "/metrics"' in prom_yaml,
        "epistemic_honesty_preserved": policy["epistemic_boundary"]["measured_on_silicon"] is False,
    }
    return {"passed": all(checks.values()), "checks": checks}


if __name__ == "__main__":
    pack = generate_deploy_pack(write_disk=True)
    print(
        f"Generated Deploy Pack ({len(pack['files_generated'])} files) -> {pack['deploy_dir']} | "
        f"Policy Validation: {'PASS' if pack['validation']['passed'] else 'FAIL'} | "
        f"SHA256: {pack['deploy_pack_sha256'][:16]}..."
    )
