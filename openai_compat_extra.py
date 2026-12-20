"""Zero-dependency Python 3.12 stdlib OpenAI SDK Drop-In Compatibility helpers.

Provides OpenAI-compatible payload builders for:
  - GET /v1/models      via `list_openai_models()`
  - POST /v1/embeddings via `handle_embeddings(payload)`
"""

from __future__ import annotations

import hashlib
import math
import time
from typing import Any

from afd_compiler import TARGET_PRESETS

OWNED_BY = "inference-north-star"
DEFAULT_EMBEDDING_MODEL = "north-star-embed-v1"
DEFAULT_DIMENSIONS = 64
MIN_DIMENSIONS = 8
MAX_DIMENSIONS = 512


def list_openai_models() -> dict[str, Any]:
    """Return an OpenAI-schema `/v1/models` response.

    Includes `"auto"` (the Thompson-Sampling silicon router) followed by every
    preset defined in `afd_compiler.TARGET_PRESETS`.
    """
    created_ts = int(time.time())
    data: list[dict[str, Any]] = [
        {
            "id": "auto",
            "object": "model",
            "created": created_ts,
            "owned_by": OWNED_BY,
            "north_star_silicon": {
                "router": "thompson-sampling",
                "description": (
                    "Thompson-Sampling silicon router selecting optimal AFD "
                    "hardware preset per request"
                ),
                "available_presets": list(TARGET_PRESETS.keys()),
            },
        }
    ]

    for preset in TARGET_PRESETS.values():
        data.append(
            {
                "id": preset.key,
                "object": "model",
                "created": created_ts,
                "owned_by": OWNED_BY,
                "north_star_silicon": {
                    "label": preset.label,
                    "model_name": preset.model.name,
                    "params_billion": preset.model.params_billion,
                    "attention": preset.model.attention,
                    "attention_pool": preset.attention_pool.name,
                    "ffn_pool": preset.ffn_pool.name,
                    "interconnect_gb_s": preset.interconnect_gb_s,
                    "hidden_dim": preset.hidden_dim,
                    "active_experts": preset.active_experts,
                    "total_experts": preset.total_experts,
                    "target_roofline_pct": preset.target_roofline_pct,
                    "synthesis_hours": preset.synthesis_hours,
                },
            }
        )

    return {
        "object": "list",
        "data": data,
    }


def _estimate_tokens(text: str) -> int:
    """Estimate token count for a non-empty text string."""
    words = len(text.split())
    char_est = math.ceil(len(text) / 4)
    return max(1, words, char_est)


def _embed_text(text: str, dimensions: int) -> list[float]:
    """Deterministically expand `text` via SHA-256 into a unit-L2 vector."""
    text_bytes = text.encode("utf-8")
    raw_values: list[float] = []
    block_idx = 0

    while len(raw_values) < dimensions:
        digest = hashlib.sha256(
            f"north-star-embed-v1:{block_idx}:".encode("utf-8") + text_bytes
        ).digest()
        # Extract 8 unsigned 32-bit chunks per 32-byte SHA-256 digest
        for offset in range(0, 32, 4):
            if len(raw_values) >= dimensions:
                break
            chunk = int.from_bytes(digest[offset : offset + 4], "big", signed=False)
            # Map [0, 2^32 - 1] linearly to [-1.0, 1.0]
            raw_values.append((chunk / 2147483647.5) - 1.0)
        block_idx += 1

    norm = math.sqrt(sum(v * v for v in raw_values))
    if norm == 0.0:
        raw_values[0] = 1.0
        norm = 1.0

    return [v / norm for v in raw_values]


def handle_embeddings(payload: dict[str, Any]) -> dict[str, Any]:
    """Return an OpenAI-schema `/v1/embeddings` response.

    Args:
        payload: Request body containing:
            - `input`: non-empty `str` or non-empty `list[str]` of non-empty strings.
            - `model`: optional model ID (default `"north-star-embed-v1"`).
            - `dimensions`: optional integer vector length (default `64`, clamped `8..512`).

    Raises:
        ValueError: If `payload`, `input`, `model`, or `dimensions` is missing or invalid.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dict")

    raw_input = payload.get("input")
    if raw_input is None:
        raise ValueError("'input' is required")

    if isinstance(raw_input, str):
        if not raw_input.strip():
            raise ValueError("'input' must be a non-empty string")
        texts = [raw_input]
    elif isinstance(raw_input, list):
        if len(raw_input) == 0:
            raise ValueError("'input' list must not be empty")
        texts = []
        for idx, item in enumerate(raw_input):
            if not isinstance(item, str) or not item.strip():
                raise ValueError(f"'input[{idx}]' must be a non-empty string")
            texts.append(item)
    else:
        raise ValueError("'input' must be a string or list of strings")

    raw_model = payload.get("model")
    if raw_model is None:
        model = DEFAULT_EMBEDDING_MODEL
    elif isinstance(raw_model, str) and raw_model.strip():
        model = raw_model
    else:
        raise ValueError("'model' must be a non-empty string")

    raw_dims = payload.get("dimensions", DEFAULT_DIMENSIONS)
    if raw_dims is None:
        dims = DEFAULT_DIMENSIONS
    elif isinstance(raw_dims, bool) or not isinstance(raw_dims, int):
        raise ValueError("'dimensions' must be an integer")
    else:
        dims = max(MIN_DIMENSIONS, min(MAX_DIMENSIONS, raw_dims))

    data = [
        {
            "object": "embedding",
            "index": idx,
            "embedding": _embed_text(text, dims),
        }
        for idx, text in enumerate(texts)
    ]

    prompt_tokens = sum(_estimate_tokens(text) for text in texts)

    return {
        "object": "list",
        "data": data,
        "model": model,
        "usage": {
            "prompt_tokens": prompt_tokens,
            "total_tokens": prompt_tokens,
        },
    }
