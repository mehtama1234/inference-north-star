"""Mooncake / RadixAttention / LMCache KV-Cache Tiering & Recompute-vs-Fetch Planner.

Zero-dependency Python 3.12 stdlib analytical planner that couples the exact
``inferlens_bench.kv_model`` KV-cache byte model (MLA/GQA/MHA/MQA) with a
three-tier storage hierarchy (HBM, CPU DRAM over PCIe Gen5, NVMe/RDMA) to
evaluate whether fetching an offloaded KV prefix beats recomputing prefill.

All metrics are derived from analytical simulation and are explicitly tagged
with an epistemic boundary (``checked_in_simulation: True``,
``measured_on_silicon: False``).
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

import bridge_engine  # noqa: F401  # Registers inferlens-bench on sys.path
from inferlens_bench.kv_model import DType, ModelSpec, kv_bytes_per_token

# Reference H100 SXM5 prefill roofline constants (analytical simulation model).
_H100_EFFECTIVE_TFLOPS_PER_GPU: float = 600.0  # ~60.7% MFU on 989 TFLOPs BF16 peak
_H100_WEIGHT_BUDGET_GB: float = 56.0  # ~70% of 80 GB HBM reserved for model weights
_DEFAULT_HEAD_DIM: int = 128
_DEFAULT_Q_HEADS: int = 128
_DEFAULT_GQA_KV_HEADS: int = 32  # 4:1 GQA ratio -> MLA achieves ~93.0% KV reduction
_DEFAULT_MLA_KV_LORA_RANK: int = 512
_DEFAULT_MLA_QK_ROPE_DIM: int = 64

_SUPPORTED_ATTENTIONS: tuple[str, ...] = ("mla", "gqa", "mha", "mqa")
_SUPPORTED_KV_DTYPES: tuple[str, ...] = ("fp16", "bf16", "fp8", "int8", "int4")


@dataclass(frozen=True, slots=True)
class KVTierSpec:
    """Bandwidth and latency characteristics of a KV-cache storage tier."""

    name: str
    label: str
    bandwidth_gb_s: float
    base_latency_ms: float
    transport: str


KV_TIERS: dict[str, KVTierSpec] = {
    "hbm": KVTierSpec(
        name="hbm",
        label="Local GPU HBM3 / HBM3e",
        bandwidth_gb_s=3350.0,
        base_latency_ms=0.05,
        transport="On-package HBM3 (RadixAttention hot cache)",
    ),
    "cpu_dram": KVTierSpec(
        name="cpu_dram",
        label="Host CPU DRAM (PCIe Gen5 x16)",
        bandwidth_gb_s=64.0,
        base_latency_ms=0.50,
        transport="PCIe Gen5 x16 DMA (LMCache / Mooncake warm tier)",
    ),
    "nvme_rdma": KVTierSpec(
        name="nvme_rdma",
        label="Disaggregated NVMe / RDMA Pool",
        bandwidth_gb_s=12.0,
        base_latency_ms=2.00,
        transport="NVMe-oF / RDMA remote KV store (Mooncake cold tier)",
    ),
}


def _estimate_num_layers(model_params_b: float) -> int:
    """Estimate transformer layer count from parameter scale (e.g. 7B->28L, 120B->80L)."""
    scaled = int(round(28.0 * ((model_params_b / 7.0) ** 0.37)))
    return max(16, min(128, scaled))


def _estimate_tp_degree(model_params_b: float) -> int:
    """Minimum power-of-two H100 TP degree needed to hold BF16 model weights."""
    weight_gb_bf16 = model_params_b * 2.0
    raw_gpus = max(1, math.ceil(weight_gb_bf16 / _H100_WEIGHT_BUDGET_GB))
    if raw_gpus <= 1:
        return 1
    return 1 << (raw_gpus - 1).bit_length()


def build_model_spec(model_params_b: float, attention: str) -> ModelSpec:
    """Construct an ``inferlens_bench.kv_model.ModelSpec`` for a given scale & attention."""
    if not isinstance(model_params_b, (int, float)) or isinstance(model_params_b, bool):
        raise ValueError(f"model_params_b must be a positive number, got {model_params_b!r}")
    if not math.isfinite(model_params_b) or model_params_b <= 0.0:
        raise ValueError(f"model_params_b must be finite and > 0, got {model_params_b}")
    if not isinstance(attention, str) or attention not in _SUPPORTED_ATTENTIONS:
        raise ValueError(
            f"Unknown attention {attention!r}. Supported: {_SUPPORTED_ATTENTIONS}"
        )

    num_layers = _estimate_num_layers(float(model_params_b))
    num_kv_heads = (
        _DEFAULT_Q_HEADS
        if attention == "mha"
        else 1
        if attention == "mqa"
        else _DEFAULT_GQA_KV_HEADS
    )
    return ModelSpec(
        name=f"Synthetic-{model_params_b:g}B-{attention.upper()}",
        params_billion=float(model_params_b),
        num_layers=num_layers,
        num_q_heads=_DEFAULT_Q_HEADS,
        num_kv_heads=num_kv_heads,
        head_dim=_DEFAULT_HEAD_DIM,
        attention=attention,  # type: ignore[arg-type]
        kv_lora_rank=_DEFAULT_MLA_KV_LORA_RANK,
        qk_rope_head_dim=_DEFAULT_MLA_QK_ROPE_DIM,
    )


def _evaluate_tier_transfer(
    *,
    tier_spec: KVTierSpec,
    cached_kv_gb: float,
    cached_prefix_tokens: int,
    recompute_ms: float,
    suffix_prefill_ms: float,
    full_prefill_ms: float,
) -> dict[str, Any]:
    """Evaluate fetch latency, recompute-vs-fetch verdict, and TTFT speedup for one tier."""
    if cached_prefix_tokens == 0:
        fetch_ms = 0.0
    else:
        fetch_ms = (cached_kv_gb / tier_spec.bandwidth_gb_s) * 1000.0 + tier_spec.base_latency_ms

    verdict = "FETCH_OFFLOADED_KV" if fetch_ms < recompute_ms else "RECOMPUTE_PREFILL"
    if verdict == "FETCH_OFFLOADED_KV":
        effective_ttft_ms = fetch_ms + suffix_prefill_ms
    else:
        effective_ttft_ms = full_prefill_ms

    ttft_speedup_x = (
        full_prefill_ms / effective_ttft_ms if effective_ttft_ms > 0.0 else 1.0
    )

    return {
        "tier": tier_spec.name,
        "bandwidth_gb_s": tier_spec.bandwidth_gb_s,
        "fetch_ms": round(fetch_ms, 4),
        "recompute_ms": round(recompute_ms, 4),
        "verdict": verdict,
        "effective_ttft_ms": round(effective_ttft_ms, 4),
        "ttft_speedup_x": round(ttft_speedup_x, 4),
    }


def plan_kv_tiering(
    *,
    model_params_b: float = 120.0,
    attention: str = "mla",
    context_tokens: int = 32768,
    prefix_hit_rate: float = 0.75,
    tier: str = "cpu_dram",
    kv_dtype: DType = "bf16",
) -> dict[str, Any]:
    """Plan KV-cache tier placement and recompute-vs-fetch tradeoff.

    Args:
        model_params_b: Model parameter count in billions (> 0).
        attention: Attention mechanism (``"mla"``, ``"gqa"``, ``"mha"``, ``"mqa"``).
        context_tokens: Total prompt/context length in tokens (> 0).
        prefix_hit_rate: Fraction of ``context_tokens`` present in KV cache (``[0.0, 1.0]``).
        tier: Storage tier hosting the cached prefix (``"hbm"``, ``"cpu_dram"``, ``"nvme_rdma"``).
        kv_dtype: KV-cache element dtype (default ``"bf16"``).

    Returns:
        Structured dictionary with exact KV footprint, MLA-vs-GQA reduction,
        recompute vs. fetch latencies, verdict, crossover bandwidth, TTFT speedup,
        cross-tier comparison, and epistemic boundary metadata.
    """
    if not isinstance(context_tokens, int) or isinstance(context_tokens, bool) or context_tokens <= 0:
        raise ValueError(f"context_tokens must be a positive integer, got {context_tokens!r}")
    if (
        not isinstance(prefix_hit_rate, (int, float))
        or isinstance(prefix_hit_rate, bool)
        or not math.isfinite(prefix_hit_rate)
        or not (0.0 <= prefix_hit_rate <= 1.0)
    ):
        raise ValueError(f"prefix_hit_rate must be in [0.0, 1.0], got {prefix_hit_rate!r}")
    if not isinstance(tier, str) or tier not in KV_TIERS:
        raise ValueError(f"Unknown tier {tier!r}. Supported: {tuple(KV_TIERS)}")
    if not isinstance(kv_dtype, str) or kv_dtype not in _SUPPORTED_KV_DTYPES:
        raise ValueError(f"Unknown kv_dtype {kv_dtype!r}. Supported: {_SUPPORTED_KV_DTYPES}")

    model_spec = build_model_spec(model_params_b, attention)
    gqa_spec = build_model_spec(model_params_b, "gqa")
    mla_spec = build_model_spec(model_params_b, "mla")

    bytes_per_token = kv_bytes_per_token(model_spec, kv_dtype)
    gqa_bytes_per_token = kv_bytes_per_token(gqa_spec, kv_dtype)
    mla_bytes_per_token = kv_bytes_per_token(mla_spec, kv_dtype)

    kv_footprint_gb = (bytes_per_token * context_tokens) / 1e9
    gqa_kv_footprint_gb = (gqa_bytes_per_token * context_tokens) / 1e9
    mla_kv_footprint_gb = (mla_bytes_per_token * context_tokens) / 1e9

    mla_reduction_vs_gqa_pct = (1.0 - (mla_kv_footprint_gb / gqa_kv_footprint_gb)) * 100.0
    kv_reduction_vs_gqa_pct = (1.0 - (kv_footprint_gb / gqa_kv_footprint_gb)) * 100.0

    cached_prefix_tokens = int(round(context_tokens * float(prefix_hit_rate)))
    uncached_suffix_tokens = context_tokens - cached_prefix_tokens
    cached_kv_gb = (bytes_per_token * cached_prefix_tokens) / 1e9

    tp_degree = _estimate_tp_degree(float(model_params_b))
    effective_tflops = tp_degree * _H100_EFFECTIVE_TFLOPS_PER_GPU
    # Dense transformer prefill FLOPs/token ≈ 2 * N_params
    recompute_ms_per_token = (2.0 * float(model_params_b) * 1e9) / (effective_tflops * 1e12) * 1000.0

    full_prefill_ms = context_tokens * recompute_ms_per_token
    recompute_ms = cached_prefix_tokens * recompute_ms_per_token
    suffix_prefill_ms = uncached_suffix_tokens * recompute_ms_per_token

    # Minimum bandwidth (GB/s) where KV transfer time equals prefill recompute time.
    crossover_bandwidth_gb_s = (bytes_per_token / 1e9) / (recompute_ms_per_token / 1000.0)

    selected_tier = KV_TIERS[tier]
    selected_eval = _evaluate_tier_transfer(
        tier_spec=selected_tier,
        cached_kv_gb=cached_kv_gb,
        cached_prefix_tokens=cached_prefix_tokens,
        recompute_ms=recompute_ms,
        suffix_prefill_ms=suffix_prefill_ms,
        full_prefill_ms=full_prefill_ms,
    )

    tier_comparison = {
        tier_name: _evaluate_tier_transfer(
            tier_spec=tier_spec,
            cached_kv_gb=cached_kv_gb,
            cached_prefix_tokens=cached_prefix_tokens,
            recompute_ms=recompute_ms,
            suffix_prefill_ms=suffix_prefill_ms,
            full_prefill_ms=full_prefill_ms,
        )
        for tier_name, tier_spec in KV_TIERS.items()
    }

    return {
        "model_params_b": float(model_params_b),
        "attention": attention,
        "kv_dtype": kv_dtype,
        "context_tokens": context_tokens,
        "prefix_hit_rate": float(prefix_hit_rate),
        "cached_prefix_tokens": cached_prefix_tokens,
        "uncached_suffix_tokens": uncached_suffix_tokens,
        "tier": tier,
        "tier_spec": asdict(selected_tier),
        "model_spec": asdict(model_spec),
        "tp_degree": tp_degree,
        "effective_prefill_tflops": effective_tflops,
        "kv_bytes_per_token": bytes_per_token,
        "kv_footprint_gb": round(kv_footprint_gb, 4),
        "cached_kv_gb": round(cached_kv_gb, 4),
        "gqa_reference_kv_footprint_gb": round(gqa_kv_footprint_gb, 4),
        "mla_reference_kv_footprint_gb": round(mla_kv_footprint_gb, 4),
        "kv_reduction_vs_gqa_pct": round(kv_reduction_vs_gqa_pct, 2),
        "mla_reduction_vs_gqa_pct": round(mla_reduction_vs_gqa_pct, 2),
        "full_prefill_ms": round(full_prefill_ms, 4),
        "recompute_ms": selected_eval["recompute_ms"],
        "fetch_ms": selected_eval["fetch_ms"],
        "suffix_prefill_ms": round(suffix_prefill_ms, 4),
        "effective_ttft_ms": selected_eval["effective_ttft_ms"],
        "ttft_speedup_x": selected_eval["ttft_speedup_x"],
        "verdict": selected_eval["verdict"],
        "crossover_bandwidth_gb_s": round(crossover_bandwidth_gb_s, 4),
        "tier_comparison": tier_comparison,
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "model_basis": (
                "Analytical Mooncake / RadixAttention / LMCache KV-tiering model "
                "using inferlens_bench.kv_model.kv_bytes_per_token"
            ),
        },
    }
