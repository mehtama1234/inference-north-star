"""Pytest suite for kv_tier_planner (Mooncake / RadixAttention / LMCache)."""

from __future__ import annotations

import math

import pytest

from kv_tier_planner import KV_TIERS, build_model_spec, plan_kv_tiering
from inferlens_bench.kv_model import kv_bytes_per_token


class TestKVTierCatalogAndFootprint:
    def test_three_storage_tier_bandwidths(self) -> None:
        assert set(KV_TIERS) == {"hbm", "cpu_dram", "nvme_rdma"}
        assert KV_TIERS["hbm"].bandwidth_gb_s == pytest.approx(3350.0)
        assert KV_TIERS["cpu_dram"].bandwidth_gb_s == pytest.approx(64.0)
        assert KV_TIERS["nvme_rdma"].bandwidth_gb_s == pytest.approx(12.0)

    def test_mla_kv_footprint_is_over_90_pct_smaller_than_gqa(self) -> None:
        mla_plan = plan_kv_tiering(
            model_params_b=120.0,
            attention="mla",
            context_tokens=32768,
            prefix_hit_rate=0.75,
            tier="cpu_dram",
        )
        gqa_plan = plan_kv_tiering(
            model_params_b=120.0,
            attention="gqa",
            context_tokens=32768,
            prefix_hit_rate=0.75,
            tier="cpu_dram",
        )

        # Exact match with inferlens_bench.kv_model.kv_bytes_per_token
        mla_spec = build_model_spec(120.0, "mla")
        gqa_spec = build_model_spec(120.0, "gqa")
        assert mla_plan["kv_bytes_per_token"] == pytest.approx(kv_bytes_per_token(mla_spec, "bf16"))
        assert gqa_plan["kv_bytes_per_token"] == pytest.approx(kv_bytes_per_token(gqa_spec, "bf16"))

        # MLA >90% reduction vs GQA
        assert mla_plan["kv_footprint_gb"] < gqa_plan["kv_footprint_gb"] * 0.10
        assert mla_plan["mla_reduction_vs_gqa_pct"] > 90.0
        assert mla_plan["kv_reduction_vs_gqa_pct"] > 90.0
        assert gqa_plan["kv_reduction_vs_gqa_pct"] == pytest.approx(0.0)

    def test_epistemic_boundary_is_explicit(self) -> None:
        plan = plan_kv_tiering()
        boundary = plan["epistemic_boundary"]
        assert boundary["checked_in_simulation"] is True
        assert boundary["measured_on_silicon"] is False


class TestPrefixHitSpeedupAndHBM:
    def test_high_prefix_hit_rate_delivers_strong_ttft_speedup(self) -> None:
        plan_cpu = plan_kv_tiering(
            model_params_b=120.0,
            attention="mla",
            context_tokens=32768,
            prefix_hit_rate=0.80,
            tier="cpu_dram",
        )
        plan_hbm = plan_kv_tiering(
            model_params_b=120.0,
            attention="mla",
            context_tokens=32768,
            prefix_hit_rate=0.80,
            tier="hbm",
        )
        plan_cold = plan_kv_tiering(
            model_params_b=120.0,
            attention="mla",
            context_tokens=32768,
            prefix_hit_rate=0.0,
            tier="cpu_dram",
        )

        assert plan_cpu["verdict"] == "FETCH_OFFLOADED_KV"
        assert plan_cpu["ttft_speedup_x"] > 3.5
        assert plan_cpu["effective_ttft_ms"] < plan_cpu["full_prefill_ms"]

        assert plan_hbm["verdict"] == "FETCH_OFFLOADED_KV"
        assert plan_hbm["ttft_speedup_x"] > 4.5
        assert plan_hbm["ttft_speedup_x"] > plan_cpu["ttft_speedup_x"]

        assert plan_cold["verdict"] == "RECOMPUTE_PREFILL"
        assert plan_cold["ttft_speedup_x"] == pytest.approx(1.0)

    @pytest.mark.parametrize("model_params_b", [7.0, 32.0, 70.0, 120.0, 405.0])
    @pytest.mark.parametrize("attention", ["mla", "gqa", "mha", "mqa"])
    def test_hbm_fetch_always_beats_recompute(
        self, model_params_b: float, attention: str
    ) -> None:
        plan = plan_kv_tiering(
            model_params_b=model_params_b,
            attention=attention,
            context_tokens=32768,
            prefix_hit_rate=0.75,
            tier="hbm",
        )
        assert plan["fetch_ms"] < plan["recompute_ms"]
        assert plan["verdict"] == "FETCH_OFFLOADED_KV"
        assert plan["ttft_speedup_x"] > 3.0


class TestNVMeRDMACrossoverAnalysis:
    def test_slow_nvme_rdma_triggers_recompute_crossover_for_gqa(self) -> None:
        gqa_nvme = plan_kv_tiering(
            model_params_b=120.0,
            attention="gqa",
            context_tokens=32768,
            prefix_hit_rate=0.75,
            tier="nvme_rdma",
        )
        # GQA KV cache is large enough that 12 GB/s NVMe/RDMA is below the breakeven bandwidth.
        assert gqa_nvme["crossover_bandwidth_gb_s"] > KV_TIERS["nvme_rdma"].bandwidth_gb_s
        assert gqa_nvme["crossover_bandwidth_gb_s"] < KV_TIERS["cpu_dram"].bandwidth_gb_s
        assert gqa_nvme["fetch_ms"] > gqa_nvme["recompute_ms"]
        assert gqa_nvme["verdict"] == "RECOMPUTE_PREFILL"
        assert gqa_nvme["effective_ttft_ms"] == pytest.approx(gqa_nvme["full_prefill_ms"])
        assert gqa_nvme["ttft_speedup_x"] == pytest.approx(1.0)

        # Tier comparison exposes the exact crossover between cpu_dram (FETCH) and nvme_rdma (RECOMPUTE).
        comparison = gqa_nvme["tier_comparison"]
        assert comparison["hbm"]["verdict"] == "FETCH_OFFLOADED_KV"
        assert comparison["cpu_dram"]["verdict"] == "FETCH_OFFLOADED_KV"
        assert comparison["nvme_rdma"]["verdict"] == "RECOMPUTE_PREFILL"

    def test_mla_compression_keeps_nvme_rdma_in_fetch_regime(self) -> None:
        mla_nvme = plan_kv_tiering(
            model_params_b=120.0,
            attention="mla",
            context_tokens=32768,
            prefix_hit_rate=0.75,
            tier="nvme_rdma",
        )
        # MLA shrinks KV by >90%, dropping crossover bandwidth well below 12 GB/s.
        assert mla_nvme["crossover_bandwidth_gb_s"] < KV_TIERS["nvme_rdma"].bandwidth_gb_s
        assert mla_nvme["fetch_ms"] < mla_nvme["recompute_ms"]
        assert mla_nvme["verdict"] == "FETCH_OFFLOADED_KV"
        assert mla_nvme["ttft_speedup_x"] > 2.5


class TestInputValidation:
    @pytest.mark.parametrize(
        "kwargs",
        [
            {"model_params_b": 0.0},
            {"model_params_b": -12.0},
            {"model_params_b": math.nan},
            {"model_params_b": math.inf},
            {"model_params_b": True},
            {"attention": "flash_unknown"},
            {"context_tokens": 0},
            {"context_tokens": -1024},
            {"context_tokens": True},
            {"prefix_hit_rate": -0.01},
            {"prefix_hit_rate": 1.01},
            {"prefix_hit_rate": math.nan},
            {"tier": "s3_glacier"},
            {"kv_dtype": "fp32"},
        ],
    )
    def test_invalid_inputs_raise_value_error(self, kwargs: dict) -> None:
        with pytest.raises(ValueError):
            plan_kv_tiering(**kwargs)
