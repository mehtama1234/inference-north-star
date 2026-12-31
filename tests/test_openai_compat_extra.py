"""Unit tests for OpenAI SDK drop-in compatibility helpers (/v1/models, /v1/embeddings)."""

from __future__ import annotations

import math
from typing import Any

import pytest

from afd_compiler import TARGET_PRESETS
from openai_compat_extra import (
    DEFAULT_DIMENSIONS,
    DEFAULT_EMBEDDING_MODEL,
    MAX_DIMENSIONS,
    MIN_DIMENSIONS,
    handle_embeddings,
    list_openai_models,
)


def _l2_norm(vec: list[float]) -> float:
    return math.sqrt(sum(x * x for x in vec))


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / (_l2_norm(a) * _l2_norm(b))


class TestListOpenAIModels:
    def test_returns_auto_and_all_four_target_presets(self) -> None:
        resp = list_openai_models()
        assert resp["object"] == "list"
        assert isinstance(resp["data"], list)

        ids = [entry["id"] for entry in resp["data"]]
        expected_presets = [
            "gpt-oss-120b",
            "kimi-k3-mla",
            "gpt-oss-20b",
            "guide-32b-chiplet",
        ]
        assert ids[0] == "auto"
        assert set(expected_presets) == set(TARGET_PRESETS.keys())
        for preset_id in expected_presets:
            assert preset_id in ids
        assert len(ids) == 1 + len(TARGET_PRESETS)

    def test_every_model_entry_matches_openai_and_north_star_schema(self) -> None:
        resp = list_openai_models()
        for entry in resp["data"]:
            assert entry["object"] == "model"
            assert isinstance(entry["created"], int)
            assert entry["created"] > 0
            assert entry["owned_by"] == "inference-north-star"
            assert isinstance(entry["north_star_silicon"], dict)

        auto_entry = next(e for e in resp["data"] if e["id"] == "auto")
        assert auto_entry["north_star_silicon"]["router"] == "thompson-sampling"
        assert set(auto_entry["north_star_silicon"]["available_presets"]) == set(
            TARGET_PRESETS.keys()
        )

        for preset_key, preset in TARGET_PRESETS.items():
            entry = next(e for e in resp["data"] if e["id"] == preset_key)
            silicon = entry["north_star_silicon"]
            assert silicon["label"] == preset.label
            assert silicon["attention_pool"] == preset.attention_pool.name
            assert silicon["ffn_pool"] == preset.ffn_pool.name


class TestHandleEmbeddings:
    def test_single_string_input_defaults_and_unit_norm(self) -> None:
        resp = handle_embeddings({"input": "Attention-FFN Disaggregation on Corsair SRAM"})
        assert resp["object"] == "list"
        assert resp["model"] == DEFAULT_EMBEDDING_MODEL
        assert len(resp["data"]) == 1

        item = resp["data"][0]
        assert item["object"] == "embedding"
        assert item["index"] == 0
        vec = item["embedding"]
        assert len(vec) == DEFAULT_DIMENSIONS
        assert abs(_l2_norm(vec) - 1.0) < 1e-6

        usage = resp["usage"]
        assert usage["prompt_tokens"] > 0
        assert usage["total_tokens"] == usage["prompt_tokens"]

    def test_batch_list_input_preserves_order_and_unit_norms(self) -> None:
        inputs = [
            "GPT-OSS-120B MoE routing",
            "Kimi-K3 Gated MLA",
            "Guide-32B multi-chiplet verification",
        ]
        resp = handle_embeddings(
            {"input": inputs, "model": "custom-embed-v2", "dimensions": 128}
        )
        assert resp["object"] == "list"
        assert resp["model"] == "custom-embed-v2"
        assert len(resp["data"]) == len(inputs)

        vecs: list[list[float]] = []
        for idx, item in enumerate(resp["data"]):
            assert item["object"] == "embedding"
            assert item["index"] == idx
            vec = item["embedding"]
            assert len(vec) == 128
            assert abs(_l2_norm(vec) - 1.0) < 1e-6
            vecs.append(vec)

        # Distinct inputs should not collapse to identical embeddings
        assert vecs[0] != vecs[1]
        assert vecs[1] != vecs[2]

    def test_identical_strings_yield_identical_vectors_and_unit_cosine(self) -> None:
        text = "deterministic sha256 embedding check"
        resp1 = handle_embeddings({"input": text, "dimensions": 96})
        resp2 = handle_embeddings({"input": [text, text], "dimensions": 96})

        v1 = resp1["data"][0]["embedding"]
        v2a = resp2["data"][0]["embedding"]
        v2b = resp2["data"][1]["embedding"]

        assert v1 == v2a == v2b
        assert abs(_cosine_similarity(v1, v2a) - 1.0) < 1e-12

    @pytest.mark.parametrize(
        ("requested", "expected"),
        [
            (1, MIN_DIMENSIONS),
            (-10, MIN_DIMENSIONS),
            (8, 8),
            (64, 64),
            (512, 512),
            (2048, MAX_DIMENSIONS),
        ],
    )
    def test_dimensions_clamped_to_supported_range(
        self, requested: int, expected: int
    ) -> None:
        resp = handle_embeddings({"input": "clamp test", "dimensions": requested})
        vec = resp["data"][0]["embedding"]
        assert len(vec) == expected
        assert abs(_l2_norm(vec) - 1.0) < 1e-6

    @pytest.mark.parametrize(
        "bad_payload",
        [
            "not-a-dict",
            {},
            {"input": None},
            {"input": ""},
            {"input": "   "},
            {"input": []},
            {"input": ["valid", ""]},
            {"input": ["valid", "   "]},
            {"input": ["valid", 123]},
            {"input": 42},
            {"input": {"nested": "dict"}},
            {"input": "ok", "dimensions": "64"},
            {"input": "ok", "dimensions": True},
            {"input": "ok", "model": ""},
            {"input": "ok", "model": 123},
        ],
    )
    def test_empty_or_invalid_input_raises_value_error(
        self, bad_payload: Any
    ) -> None:
        with pytest.raises(ValueError):
            handle_embeddings(bad_payload)
