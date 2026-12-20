"""Verification tests for the Production SRE Runbook (docs/PRODUCTION-RUNBOOK.md)."""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNBOOK_PATH = REPO_ROOT / "docs" / "PRODUCTION-RUNBOOK.md"


def _read_runbook() -> str:
    assert RUNBOOK_PATH.exists(), f"Missing production runbook at {RUNBOOK_PATH}"
    content = RUNBOOK_PATH.read_text(encoding="utf-8")
    assert len(content.strip()) > 0, "Production runbook must not be empty"
    return content


def test_runbook_exists_and_has_all_four_sections() -> None:
    content = _read_runbook()
    required_sections = [
        "## 1. Deployment Modes",
        "## 2. Security & Key Rotation",
        "## 3. Incident Response Playbooks",
        "## 4. Flipping `measured_on_silicon` to `true`",
    ]
    for heading in required_sections:
        assert heading in content, f"Missing required section heading: {heading}"


def test_runbook_covers_deployment_modes() -> None:
    content = _read_runbook()
    for token in (
        "python server.py",
        "deploy/docker-compose.yml",
        "deploy/helm/inference-north-star/",
        "NetworkPolicy",
        "deploy/terraform/",
    ):
        assert token in content, f"Missing deployment mode reference: {token}"


def test_runbook_covers_security_env_vars_and_audit_verify() -> None:
    content = _read_runbook()
    for token in (
        "NORTH_STAR_REQUIRE_AUTH",
        "NORTH_STAR_API_KEYS",
        "NORTH_STAR_RATE_LIMIT_RPS",
        "KMS",
        "HMAC",
        "GET /api/audit-verify",
    ):
        assert token in content, f"Missing security / key rotation reference: {token}"


def test_runbook_covers_incident_response_playbooks() -> None:
    content = _read_runbook()
    for token in (
        "KernelDriftRollbackAlert",
        "POST /api/slo-heal",
        "accuracy_drift_alert",
        "H100 ECC Fault",
        "POST /api/chaos",
        "Interconnect Partition",
        "503",
        "pii_guard.py",
        "air_gapped",
    ):
        assert token in content, f"Missing incident playbook reference: {token}"


def test_runbook_covers_silicon_bringup_five_gate_procedure() -> None:
    content = _read_runbook()
    for token in (
        "live_bench_runner.py",
        "POST /api/signoffs",
        "silicon_bringup_gate.py",
        "hardware_systems_architect",
        "kernel_numerical_verifier",
        "distributed_inference_lead",
        "investor_or_qa_auditor",
        "QUALIFIED_FOR_MEASURED_SILICON",
    ):
        assert token in content, f"Missing silicon bring-up gate reference: {token}"
