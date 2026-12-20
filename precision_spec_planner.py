"""SOTA Precision (BF16/FP8/NVFP4/MXFP4) & Adaptive Speculative Decoding Optimizer.

Zero-dependency Python 3.12 stdlib analytical planner that models weight footprint,
roofline decode latency (TPOT), adaptive speculative decoding (EAGLE-3 / MTP) with
a compute-bound batch-size cutoff, and serving cost ($/1M output tokens).

All metrics are derived from analytical simulation and are explicitly tagged with
an epistemic boundary (`checked_in_simulation: True`, `measured_on_silicon: False`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

SPECULATION_BATCH_CUTOFF: int = 24

# Reference Blackwell-class GPU hardware constants (analytical simulation model).
_GPU_HBM_GB: float = 192.0
_GPU_USABLE_HBM_FRACTION: float = 0.85
_GPU_PEAK_HBM_BW_GB_S: float = 8000.0
_GPU_EFFECTIVE_BW_EFFICIENCY: float = 0.75
_GPU_PEAK_BF16_TFLOPS: float = 2250.0
_GPU_EFFECTIVE_COMPUTE_EFFICIENCY: float = 0.60
_GPU_HOURLY_COST_USD: float = 6.50
_TP_BW_SCALING_EFFICIENCY: float = 0.95
_TP_COMM_OVERHEAD_MS: float = 0.60
_KV_BYTES_PER_TOKEN_PER_B_PARAM: float = 0.0025  # ~0.30 MB/token for 120B GQA
_DEFAULT_CONTEXT_LEN_TOKENS: int = 4096


@dataclass(frozen=True, slots=True)
class PrecisionProfile:
    """Memory, accuracy, and throughput characteristics of a weight precision format."""

    name: str
    bytes_per_param: float
    accuracy_delta_pct: float
    hardware_targets: tuple[str, ...]
    compute_tflops_multiplier: float
    dequant_overhead_factor: float
    description: str


@dataclass(frozen=True, slots=True)
class SpeculationProfile:
    """Acceptance rate and draft depth characteristics of a speculative decoding method."""

    name: str
    alpha: float
    draft_depth_k: int
    draft_overhead_ratio: float
    description: str


PRECISION_PROFILES: dict[str, PrecisionProfile] = {
    "bf16": PrecisionProfile(
        name="bf16",
        bytes_per_param=2.0,
        accuracy_delta_pct=0.0,
        hardware_targets=("Hopper", "Blackwell", "MI300X", "MI355X"),
        compute_tflops_multiplier=1.0,
        dequant_overhead_factor=1.0,
        description="BF16 (16-bit Brain Float baseline)",
    ),
    "fp8": PrecisionProfile(
        name="fp8",
        bytes_per_param=1.0,
        accuracy_delta_pct=0.15,
        hardware_targets=("Hopper", "Blackwell", "MI300X", "MI355X"),
        compute_tflops_multiplier=2.0,
        dequant_overhead_factor=1.02,
        description="FP8 (E4M3/E5M2 per-tensor/block quantized)",
    ),
    "nvfp4": PrecisionProfile(
        name="nvfp4",
        bytes_per_param=0.5625,
        accuracy_delta_pct=0.45,
        hardware_targets=("Blackwell",),
        compute_tflops_multiplier=4.0,
        dequant_overhead_factor=1.04,
        description="NVFP4 (Blackwell 4-bit with 16-element FP8 micro-block scaling)",
    ),
    "mxfp4": PrecisionProfile(
        name="mxfp4",
        bytes_per_param=0.53125,
        accuracy_delta_pct=0.65,
        hardware_targets=("Blackwell", "MI355X"),
        compute_tflops_multiplier=4.0,
        dequant_overhead_factor=1.05,
        description="MXFP4 (OCP 4-bit with 32-element E8M0 shared exponent scaling)",
    ),
}

SPECULATION_PROFILES: dict[str, SpeculationProfile] = {
    "none": SpeculationProfile(
        name="none",
        alpha=0.0,
        draft_depth_k=0,
        draft_overhead_ratio=0.0,
        description="Standard autoregressive decoding (no speculation)",
    ),
    "eagle3": SpeculationProfile(
        name="eagle3",
        alpha=0.72,
        draft_depth_k=4,
        draft_overhead_ratio=0.12,
        description="EAGLE-3 multi-layer feature-fusion speculative draft head",
    ),
    "mtp": SpeculationProfile(
        name="mtp",
        alpha=0.68,
        draft_depth_k=3,
        draft_overhead_ratio=0.08,
        description="Multi-Token Prediction (MTP) native speculative heads",
    ),
}


def expected_accepted_tokens(alpha: float, draft_depth_k: int) -> float:
    """Compute expected accepted tokens per verification step.

    Uses the geometric acceptance formula:
        E[tok] = (1 - alpha^(k + 1)) / (1 - alpha)
    When draft_depth_k == 0 (no speculation), returns 1.0.
    """
    if draft_depth_k < 0:
        raise ValueError(f"draft_depth_k must be >= 0, got {draft_depth_k}")
    if not (0.0 <= alpha < 1.0):
        raise ValueError(f"alpha must be in [0.0, 1.0), got {alpha}")
    if draft_depth_k == 0 or alpha == 0.0:
        return 1.0
    return (1.0 - (alpha ** (draft_depth_k + 1))) / (1.0 - alpha)


def compute_weight_footprint_gb(model_params_b: float, precision: str) -> float:
    """Return model weight memory footprint in GB for a given parameter count (billions)."""
    if model_params_b <= 0:
        raise ValueError(f"model_params_b must be > 0, got {model_params_b}")
    if precision not in PRECISION_PROFILES:
        raise ValueError(
            f"Unknown precision {precision!r}. Supported: {tuple(PRECISION_PROFILES)}"
        )
    profile = PRECISION_PROFILES[precision]
    return model_params_b * profile.bytes_per_param


def evaluate_plan(
    *,
    precision: str,
    speculation: str,
    model_params_b: float = 120.0,
    batch_size: int = 1,
    target_tpot_ms: float = 15.0,
    max_accuracy_delta_pct: float = 1.0,
) -> dict[str, Any]:
    """Evaluate a single (precision, speculation) serving configuration."""
    if model_params_b <= 0:
        raise ValueError(f"model_params_b must be > 0, got {model_params_b}")
    if batch_size < 1:
        raise ValueError(f"batch_size must be >= 1, got {batch_size}")
    if target_tpot_ms <= 0:
        raise ValueError(f"target_tpot_ms must be > 0, got {target_tpot_ms}")
    if max_accuracy_delta_pct < 0:
        raise ValueError(
            f"max_accuracy_delta_pct must be >= 0, got {max_accuracy_delta_pct}"
        )
    if precision not in PRECISION_PROFILES:
        raise ValueError(
            f"Unknown precision {precision!r}. Supported: {tuple(PRECISION_PROFILES)}"
        )
    if speculation not in SPECULATION_PROFILES:
        raise ValueError(
            f"Unknown speculation {speculation!r}. Supported: {tuple(SPECULATION_PROFILES)}"
        )

    prec = PRECISION_PROFILES[precision]
    spec = SPECULATION_PROFILES[speculation]

    # 1. Memory footprint & GPU sizing (weights + active batch KV cache).
    weight_memory_gb = compute_weight_footprint_gb(model_params_b, precision)
    kv_cache_gb = (
        batch_size
        * _DEFAULT_CONTEXT_LEN_TOKENS
        * model_params_b
        * _KV_BYTES_PER_TOKEN_PER_B_PARAM
        / 1024.0
    )
    total_memory_gb = weight_memory_gb + kv_cache_gb
    usable_hbm_per_gpu = _GPU_HBM_GB * _GPU_USABLE_HBM_FRACTION
    min_gpus = max(1, math.ceil(total_memory_gb / usable_hbm_per_gpu))
    # Round tensor-parallel GPU counts > 2 up to powers of 2 for realistic TP sharding.
    if min_gpus > 2:
        num_gpus = 1 << (min_gpus - 1).bit_length()
    else:
        num_gpus = min_gpus

    # 2. Roofline single-step decode latency (without speculation).
    per_gpu_bw_gb_s = _GPU_PEAK_HBM_BW_GB_S * _GPU_EFFECTIVE_BW_EFFICIENCY
    tp_scale = 1.0 if num_gpus == 1 else _TP_BW_SCALING_EFFICIENCY
    effective_bw_gb_s = num_gpus * per_gpu_bw_gb_s * tp_scale

    effective_tflops = (
        num_gpus
        * _GPU_PEAK_BF16_TFLOPS
        * _GPU_EFFECTIVE_COMPUTE_EFFICIENCY
        * prec.compute_tflops_multiplier
    )

    mem_bytes_read_gb = weight_memory_gb + kv_cache_gb
    mem_time_ms = (mem_bytes_read_gb / effective_bw_gb_s) * 1000.0 * prec.dequant_overhead_factor
    # Autoregressive decode requires ~2 * params FLOPs per generated token.
    compute_time_ms = (2.0 * batch_size * model_params_b) / effective_tflops
    tp_comm_ms = 0.0 if num_gpus == 1 else _TP_COMM_OVERHEAD_MS
    base_step_ms = max(mem_time_ms, compute_time_ms) + tp_comm_ms

    # 3. Adaptive speculative decoding & compute-bound batch cutoff.
    theoretical_e_tok = expected_accepted_tokens(spec.alpha, spec.draft_depth_k)
    compute_bound_penalty = 1.0 + 0.018 * (batch_size - 1)

    if batch_size >= SPECULATION_BATCH_CUTOFF:
        speculation_active = False
        effective_speculation = "none"
        reason = "COMPUTE_BOUND_BATCH_CUTOFF"
        expected_tokens_per_step = 1.0
        effective_tpot_ms = base_step_ms
        speculation_speedup = 1.0
    elif speculation == "none":
        speculation_active = False
        effective_speculation = "none"
        reason = "SPECULATION_DISABLED"
        expected_tokens_per_step = 1.0
        effective_tpot_ms = base_step_ms
        speculation_speedup = 1.0
    else:
        speculation_active = True
        effective_speculation = speculation
        reason = "MEMORY_BOUND_SPECULATION_ACTIVE"
        expected_tokens_per_step = theoretical_e_tok
        # Verifying (k + 1) tokens in parallel multiplies compute FLOPs by (k + 1)
        # while amortizing the weight HBM read across all verified tokens.
        verify_compute_ms = compute_time_ms * (spec.draft_depth_k + 1)
        verify_step_ms = (
            max(mem_time_ms, verify_compute_ms)
            + tp_comm_ms
            + (spec.draft_overhead_ratio * base_step_ms)
        )
        effective_tpot_ms = (verify_step_ms * compute_bound_penalty) / expected_tokens_per_step
        speculation_speedup = base_step_ms / effective_tpot_ms

    # 4. Throughput and unit economics ($ / 1M output tokens).
    system_throughput_tok_s = batch_size * (1000.0 / effective_tpot_ms)
    cost_per_second_usd = (num_gpus * _GPU_HOURLY_COST_USD) / 3600.0
    cost_per_1m_tokens_usd = (cost_per_second_usd / system_throughput_tok_s) * 1_000_000.0

    # 5. Feasibility checks.
    meets_tpot = effective_tpot_ms <= target_tpot_ms
    meets_accuracy = prec.accuracy_delta_pct <= max_accuracy_delta_pct
    feasible = meets_tpot and meets_accuracy

    return {
        "precision": precision,
        "requested_speculation": speculation,
        "effective_speculation": effective_speculation,
        "speculation_active": speculation_active,
        "reason": reason,
        "hardware_targets": list(prec.hardware_targets),
        "bytes_per_param": prec.bytes_per_param,
        "accuracy_delta_pct": prec.accuracy_delta_pct,
        "weight_memory_gb": round(weight_memory_gb, 3),
        "kv_cache_gb": round(kv_cache_gb, 3),
        "total_memory_gb": round(total_memory_gb, 3),
        "num_gpus": num_gpus,
        "expected_tokens_per_step": round(expected_tokens_per_step, 6),
        "theoretical_expected_tokens": round(theoretical_e_tok, 6),
        "compute_bound_penalty": round(compute_bound_penalty, 4),
        "base_tpot_ms": round(base_step_ms, 4),
        "effective_tpot_ms": round(effective_tpot_ms, 4),
        "speculation_speedup": round(speculation_speedup, 4),
        "system_throughput_tok_s": round(system_throughput_tok_s, 2),
        "cost_per_1m_tokens_usd": round(cost_per_1m_tokens_usd, 4),
        "meets_tpot": meets_tpot,
        "meets_accuracy": meets_accuracy,
        "feasible": feasible,
    }


def optimize_serving_plan(
    *,
    model_params_b: float = 120.0,
    batch_size: int = 1,
    target_tpot_ms: float = 15.0,
    max_accuracy_delta_pct: float = 1.0,
) -> dict[str, Any]:
    """Evaluate all (precision, speculation) pairs and rank feasible plans by $/1M tokens.

    Returns a dictionary containing:
    - `recommended_plan`: lowest-cost feasible plan (or None if no plan is feasible).
    - `all_candidates`: all evaluated pairs sorted by feasibility, cost, and latency.
    - `inputs`: normalized input parameters.
    - `epistemic_boundary`: simulation-only disclosure metadata.
    """
    candidates: list[dict[str, Any]] = []
    for precision in PRECISION_PROFILES:
        for speculation in SPECULATION_PROFILES:
            candidates.append(
                evaluate_plan(
                    precision=precision,
                    speculation=speculation,
                    model_params_b=model_params_b,
                    batch_size=batch_size,
                    target_tpot_ms=target_tpot_ms,
                    max_accuracy_delta_pct=max_accuracy_delta_pct,
                )
            )

    # Sort: feasible first, then lowest $/1M tokens, then lowest TPOT, then prefer
    # requested_speculation == effective_speculation (cleanest match when cutoff triggers),
    # then lowest accuracy delta.
    candidates.sort(
        key=lambda c: (
            not c["feasible"],
            c["cost_per_1m_tokens_usd"],
            c["effective_tpot_ms"],
            c["requested_speculation"] != c["effective_speculation"],
            c["accuracy_delta_pct"],
        )
    )

    feasible_candidates = [c for c in candidates if c["feasible"]]
    recommended_plan = feasible_candidates[0] if feasible_candidates else None

    return {
        "inputs": {
            "model_params_b": model_params_b,
            "batch_size": batch_size,
            "target_tpot_ms": target_tpot_ms,
            "max_accuracy_delta_pct": max_accuracy_delta_pct,
            "speculation_batch_cutoff": SPECULATION_BATCH_CUTOFF,
        },
        "recommended_plan": recommended_plan,
        "all_candidates": candidates,
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "note": (
                "Analytical roofline & unit-economics model calibrated to reference "
                "Blackwell-class hardware; validate TPOT and accuracy on target silicon."
            ),
        },
    }
