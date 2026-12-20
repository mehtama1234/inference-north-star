"""Pytest suite for precision_spec_planner."""

from __future__ import annotations

import pytest

from precision_spec_planner import (
    PRECISION_PROFILES,
    SPECULATION_BATCH_CUTOFF,
    SPECULATION_PROFILES,
    compute_weight_footprint_gb,
    evaluate_plan,
    expected_accepted_tokens,
    optimize_serving_plan,
)


class TestPrecisionProfilesAndFootprint:
    def test_precision_catalog_specs(self) -> None:
        assert PRECISION_PROFILES["bf16"].bytes_per_param == pytest.approx(2.0)
        assert PRECISION_PROFILES["bf16"].accuracy_delta_pct == pytest.approx(0.0)

        assert PRECISION_PROFILES["fp8"].bytes_per_param == pytest.approx(1.0)
        assert PRECISION_PROFILES["fp8"].accuracy_delta_pct == pytest.approx(0.15)

        assert PRECISION_PROFILES["nvfp4"].bytes_per_param == pytest.approx(0.5625)
        assert PRECISION_PROFILES["nvfp4"].accuracy_delta_pct == pytest.approx(0.45)
        assert "Blackwell" in PRECISION_PROFILES["nvfp4"].hardware_targets

        assert PRECISION_PROFILES["mxfp4"].bytes_per_param == pytest.approx(0.53125)
        assert PRECISION_PROFILES["mxfp4"].accuracy_delta_pct == pytest.approx(0.65)
        assert "Blackwell" in PRECISION_PROFILES["mxfp4"].hardware_targets
        assert "MI355X" in PRECISION_PROFILES["mxfp4"].hardware_targets

    def test_nvfp4_shrinks_120b_footprint_vs_bf16_and_fp8(self) -> None:
        bf16_gb = compute_weight_footprint_gb(120.0, "bf16")
        fp8_gb = compute_weight_footprint_gb(120.0, "fp8")
        nvfp4_gb = compute_weight_footprint_gb(120.0, "nvfp4")
        mxfp4_gb = compute_weight_footprint_gb(120.0, "mxfp4")

        assert bf16_gb == pytest.approx(240.0)
        assert fp8_gb == pytest.approx(120.0)
        assert nvfp4_gb == pytest.approx(67.5)
        assert mxfp4_gb == pytest.approx(63.75)

        assert mxfp4_gb < nvfp4_gb < fp8_gb < bf16_gb

        bf16_eval = evaluate_plan(precision="bf16", speculation="none", model_params_b=120.0)
        nvfp4_eval = evaluate_plan(precision="nvfp4", speculation="none", model_params_b=120.0)
        assert nvfp4_eval["weight_memory_gb"] < bf16_eval["weight_memory_gb"]
        assert nvfp4_eval["num_gpus"] < bf16_eval["num_gpus"]


class TestSpeculativeDecodingAndCutoff:
    def test_expected_accepted_tokens_formula(self) -> None:
        eagle3 = SPECULATION_PROFILES["eagle3"]
        mtp = SPECULATION_PROFILES["mtp"]

        assert eagle3.alpha == pytest.approx(0.72)
        assert eagle3.draft_depth_k == 4
        assert mtp.alpha == pytest.approx(0.68)
        assert mtp.draft_depth_k == 3

        expected_eagle3 = (1.0 - 0.72**5) / (1.0 - 0.72)
        expected_mtp = (1.0 - 0.68**4) / (1.0 - 0.68)

        assert expected_accepted_tokens(eagle3.alpha, eagle3.draft_depth_k) == pytest.approx(
            expected_eagle3
        )
        assert expected_accepted_tokens(mtp.alpha, mtp.draft_depth_k) == pytest.approx(
            expected_mtp
        )
        assert expected_accepted_tokens(0.0, 0) == pytest.approx(1.0)

    def test_eagle3_speeds_up_batch_size_1_interactive_decode(self) -> None:
        baseline = evaluate_plan(
            precision="nvfp4",
            speculation="none",
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=15.0,
        )
        eagle3 = evaluate_plan(
            precision="nvfp4",
            speculation="eagle3",
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=15.0,
        )

        assert baseline["speculation_active"] is False
        assert eagle3["speculation_active"] is True
        assert eagle3["reason"] == "MEMORY_BOUND_SPECULATION_ACTIVE"
        assert eagle3["effective_tpot_ms"] < baseline["effective_tpot_ms"]
        assert eagle3["speculation_speedup"] > 2.0
        assert eagle3["cost_per_1m_tokens_usd"] < baseline["cost_per_1m_tokens_usd"]

        result = optimize_serving_plan(
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=15.0,
            max_accuracy_delta_pct=1.0,
        )
        rec = result["recommended_plan"]
        assert rec is not None
        assert rec["speculation_active"] is True
        assert rec["effective_speculation"] == "eagle3"
        assert rec["meets_tpot"] is True
        assert rec["meets_accuracy"] is True

    def test_batch_size_32_triggers_compute_bound_batch_cutoff(self) -> None:
        assert SPECULATION_BATCH_CUTOFF == 24

        # Just below cutoff: speculation remains active.
        below = evaluate_plan(
            precision="nvfp4",
            speculation="eagle3",
            model_params_b=120.0,
            batch_size=23,
        )
        assert below["speculation_active"] is True

        # At exact cutoff (24) and above (32): speculation is disabled.
        at_cutoff = evaluate_plan(
            precision="nvfp4",
            speculation="eagle3",
            model_params_b=120.0,
            batch_size=24,
        )
        assert at_cutoff["speculation_active"] is False
        assert at_cutoff["reason"] == "COMPUTE_BOUND_BATCH_CUTOFF"

        result = optimize_serving_plan(
            model_params_b=120.0,
            batch_size=32,
            target_tpot_ms=25.0,
            max_accuracy_delta_pct=1.0,
        )
        rec = result["recommended_plan"]
        assert rec is not None
        assert rec["speculation_active"] is False
        assert rec["effective_speculation"] == "none"
        assert rec["reason"] == "COMPUTE_BOUND_BATCH_CUTOFF"

        for cand in result["all_candidates"]:
            assert cand["speculation_active"] is False
            assert cand["reason"] == "COMPUTE_BOUND_BATCH_CUTOFF"


class TestAccuracyConstraintsAndRanking:
    def test_strict_accuracy_delta_0_2_excludes_4bit_formats(self) -> None:
        result = optimize_serving_plan(
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=15.0,
            max_accuracy_delta_pct=0.2,
        )
        rec = result["recommended_plan"]
        assert rec is not None
        assert rec["precision"] in {"fp8", "bf16"}
        assert rec["precision"] == "fp8"
        assert rec["accuracy_delta_pct"] <= 0.2

        four_bit_candidates = [
            c for c in result["all_candidates"] if c["precision"] in {"nvfp4", "mxfp4"}
        ]
        assert len(four_bit_candidates) == 6
        for cand in four_bit_candidates:
            assert cand["meets_accuracy"] is False
            assert cand["feasible"] is False

    def test_zero_accuracy_delta_selects_bf16_only(self) -> None:
        result = optimize_serving_plan(
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=15.0,
            max_accuracy_delta_pct=0.0,
        )
        rec = result["recommended_plan"]
        assert rec is not None
        assert rec["precision"] == "bf16"
        assert rec["accuracy_delta_pct"] == pytest.approx(0.0)

    def test_all_candidates_evaluated_ranked_and_epistemic_boundary_present(self) -> None:
        result = optimize_serving_plan(
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=15.0,
            max_accuracy_delta_pct=1.0,
        )
        assert len(result["all_candidates"]) == len(PRECISION_PROFILES) * len(
            SPECULATION_PROFILES
        )

        boundary = result["epistemic_boundary"]
        assert boundary["checked_in_simulation"] is True
        assert boundary["measured_on_silicon"] is False

        feasible = [c for c in result["all_candidates"] if c["feasible"]]
        costs = [c["cost_per_1m_tokens_usd"] for c in feasible]
        assert costs == sorted(costs)
        assert result["recommended_plan"] == feasible[0]

    def test_infeasible_tpot_returns_none_recommendation(self) -> None:
        result = optimize_serving_plan(
            model_params_b=120.0,
            batch_size=1,
            target_tpot_ms=0.1,
            max_accuracy_delta_pct=1.0,
        )
        assert result["recommended_plan"] is None
        assert all(not c["feasible"] for c in result["all_candidates"])


class TestInputValidation:
    @pytest.mark.parametrize(
        "kwargs",
        [
            {"precision": "int2", "speculation": "none"},
            {"precision": "fp8", "speculation": "medusa"},
            {"precision": "fp8", "speculation": "none", "model_params_b": 0},
            {"precision": "fp8", "speculation": "none", "batch_size": 0},
            {"precision": "fp8", "speculation": "none", "target_tpot_ms": -1.0},
            {"precision": "fp8", "speculation": "none", "max_accuracy_delta_pct": -0.1},
        ],
    )
    def test_invalid_inputs_raise_value_error(self, kwargs: dict) -> None:
        with pytest.raises(ValueError):
            evaluate_plan(**kwargs)
