"""Pytest suite for the zero-dependency Partner Accuracy Evaluation Harness."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import eval_harness
from eval_harness import (
    BENCHMARK_DATASET,
    DOMAINS,
    exact_match,
    json_valid,
    run_partner_eval,
    token_f1,
)


def _recompute_sha256(report: dict) -> str:
    payload = {k: v for k, v in report.items() if k not in ("eval_sha256", "receipt_path")}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def test_benchmark_dataset_covers_12_prompts_and_4_domains() -> None:
    assert len(BENCHMARK_DATASET) == 12
    domains_seen = [task["domain"] for task in BENCHMARK_DATASET]
    assert set(domains_seen) == set(DOMAINS)
    for domain in DOMAINS:
        assert domains_seen.count(domain) == 3
    task_ids = [task["task_id"] for task in BENCHMARK_DATASET]
    assert len(set(task_ids)) == 12
    for task in BENCHMARK_DATASET:
        assert task["prompt"].strip()
        assert task["gold"].strip()


def test_scoring_metrics_exact_match() -> None:
    assert exact_match("699", "699") == 1.0
    assert exact_match("  O(log   n) \n", "o(log n)") == 1.0
    assert exact_match("712", "699") == 0.0


def test_scoring_metrics_token_f1() -> None:
    assert token_f1("intramuscular epinephrine", "intramuscular epinephrine") == 1.0
    assert token_f1("epinephrine", "intramuscular epinephrine") == pytest.approx(2 / 3, abs=1e-5)
    assert token_f1("completely unrelated", "intramuscular epinephrine") == 0.0
    assert token_f1("", "") == 1.0
    assert token_f1("", "nonempty") == 0.0


def test_scoring_metrics_json_valid() -> None:
    assert json_valid('{"model": "kimi-k3-mla", "precision": "FP8"}') is True
    assert json_valid('{"model": "kimi-k3-mla", "precision": "FP8"', required_keys=("model",)) is False
    assert json_valid('{"model": "kimi-k3-mla",}') is False
    assert json_valid('{"model": "kimi-k3-mla"}', required_keys=("model", "precision")) is False
    assert json_valid('{"model": "kimi-k3-mla", "precision": "FP8"}', required_keys=("model", "precision")) is True


def test_clean_candidate_passes_production_gate() -> None:
    report = run_partner_eval(preset_key="kimi-k3-mla", inject_drift=False, write_receipt=False)

    assert report["preset_key"] == "kimi-k3-mla"
    assert report["total_tasks"] == 12
    assert report["eval_passed"] is True
    assert report["action"] == "APPROVED_FOR_PRODUCTION"
    assert report["accuracy_delta_pct"] <= 1.0
    assert report["json_schema_pass_rate"] == 100.0
    assert report["gates"]["accuracy_delta_lte_1_pct"] is True
    assert report["gates"]["json_schema_pass_rate_eq_100_pct"] is True

    # Per-domain breakdown present for all 4 domains
    breakdown = report["domain_breakdown"]
    assert set(breakdown.keys()) == {"math", "code", "clinical_sovereign", "json_schema"}
    for domain in DOMAINS:
        assert breakdown[domain]["task_count"] == 3
        assert breakdown[domain]["accuracy_delta_pct"] <= 1.0
    assert breakdown["json_schema"]["json_schema_pass_rate"] == 100.0

    # Epistemic boundary contract
    boundary = report["epistemic_boundary"]
    assert boundary["checked_in_simulation"] is True
    assert boundary["measured_on_silicon"] is False

    # SHA-256 integrity
    assert len(report["eval_sha256"]) == 64
    assert report["eval_sha256"] == _recompute_sha256(report)
    assert "receipt_path" not in report


def test_drifted_candidate_is_rejected_with_regression() -> None:
    report = run_partner_eval(preset_key="kimi-k3-mla", inject_drift=True, write_receipt=False)

    assert report["inject_drift"] is True
    assert report["eval_passed"] is False
    assert report["action"] == "REJECTED_ACCURACY_REGRESSION"
    assert report["accuracy_delta_pct"] > 5.0
    assert report["json_schema_pass_rate"] < 100.0
    assert report["gates"]["accuracy_delta_lte_1_pct"] is False
    assert report["gates"]["json_schema_pass_rate_eq_100_pct"] is False

    # Math and json_schema domains specifically degraded
    breakdown = report["domain_breakdown"]
    assert breakdown["math"]["accuracy_delta_pct"] > 0.0
    assert breakdown["json_schema"]["accuracy_delta_pct"] > 0.0
    assert breakdown["json_schema"]["json_schema_pass_rate"] < 100.0

    # Epistemic boundary still strictly pre-silicon
    assert report["epistemic_boundary"]["checked_in_simulation"] is True
    assert report["epistemic_boundary"]["measured_on_silicon"] is False
    assert report["eval_sha256"] == _recompute_sha256(report)


def test_receipt_persists_cleanly_with_valid_sha256(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(eval_harness, "EVIDENCE_DIR", tmp_path)

    report = run_partner_eval(preset_key="kimi-k3-mla", inject_drift=False, write_receipt=True)
    receipt_path = Path(report["receipt_path"])

    assert receipt_path == tmp_path / "partner_eval_receipt.json"
    assert receipt_path.exists()

    persisted = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert persisted["schema"] == "inference_north_star.partner_eval.v1"
    assert persisted["eval_passed"] is True
    assert persisted["action"] == "APPROVED_FOR_PRODUCTION"
    assert persisted["eval_sha256"] == report["eval_sha256"]
    assert persisted["eval_sha256"] == _recompute_sha256(persisted)


def test_default_evidence_receipt_path_writes_cleanly() -> None:
    report = run_partner_eval(preset_key="kimi-k3-mla", inject_drift=False, write_receipt=True)
    expected = eval_harness.APP_DIR / "evidence" / "partner_eval_receipt.json"

    assert Path(report["receipt_path"]) == expected
    assert expected.exists()
    persisted = json.loads(expected.read_text(encoding="utf-8"))
    assert persisted["eval_sha256"] == report["eval_sha256"]
    assert persisted["eval_sha256"] == _recompute_sha256(persisted)
