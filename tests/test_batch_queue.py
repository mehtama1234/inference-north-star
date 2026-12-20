"""Pytest suite for batch_queue (OpenAI-compatible Offline Batch Inference Queue)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest

from batch_queue import (
    GLOBAL_BATCH_QUEUE,
    OFF_PEAK_BATCH_DISCOUNT_RATE,
    SOVEREIGN_LOCK_AIR_GAPPED,
    SOVEREIGN_LOCK_STANDARD,
    BatchQueueManager,
)


def _sample_requests(count: int = 4) -> list[dict]:
    return [
        {
            "custom_id": f"req-{i}",
            "method": "POST",
            "url": "/v1/chat/completions",
            "body": {
                "model": "gpt-oss-120b",
                "messages": [
                    {"role": "system", "content": "You are a concise analyst."},
                    {"role": "user", "content": f"Summarize quarterly report section {i}."},
                ],
                "max_tokens": 256,
            },
        }
        for i in range(count)
    ]


class TestBatchSubmissionAndRetrieval:
    def test_submit_batch_returns_openai_compatible_schema(self) -> None:
        manager = BatchQueueManager()
        requests = _sample_requests(5)

        batch = manager.submit_batch(
            tenant_id="acme-quant",
            model="gpt-oss-120b",
            requests=requests,
            sovereign_tier="global",
        )

        assert batch["id"].startswith("batch_ns_")
        assert batch["object"] == "batch"
        assert batch["status"] == "completed"
        assert batch["tenant_id"] == "acme-quant"
        assert batch["model"] == "gpt-oss-120b"
        assert batch["request_counts"] == {"total": 5, "completed": 5, "failed": 0}
        assert len(batch["batch_sha256"]) == 64
        assert all(c in "0123456789abcdef" for c in batch["batch_sha256"])
        assert batch["epistemic_boundary"] == {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
        }
        assert "north_star_batch_plan" in batch

    def test_get_batch_retrieves_submitted_and_returns_none_for_missing(self) -> None:
        manager = BatchQueueManager()
        created = manager.submit_batch(requests=_sample_requests(3))

        fetched = manager.get_batch(created["id"])
        assert fetched == created
        assert manager.get_batch("batch_ns_nonexistent") is None

        # Mutating returned dict must not corrupt internal queue state.
        assert fetched is not None
        fetched["status"] = "mutated"
        refetched = manager.get_batch(created["id"])
        assert refetched is not None
        assert refetched["status"] == "completed"

    def test_list_batches_returns_all_submitted_in_order(self) -> None:
        manager = BatchQueueManager()
        assert manager.list_batches() == []

        b1 = manager.submit_batch(tenant_id="t1", requests=_sample_requests(2))
        b2 = manager.submit_batch(tenant_id="t2", requests=_sample_requests(3))
        b3 = manager.submit_batch(tenant_id="t3", requests=_sample_requests(1))

        listed = manager.list_batches()
        assert [b["id"] for b in listed] == [b1["id"], b2["id"], b3["id"]]
        assert [b["tenant_id"] for b in listed] == ["t1", "t2", "t3"]

    def test_batch_sha256_is_deterministic_for_identical_submissions(self) -> None:
        manager = BatchQueueManager()
        reqs = _sample_requests(3)

        b1 = manager.submit_batch(tenant_id="t-det", model="gpt-oss-120b", requests=reqs)
        b2 = manager.submit_batch(tenant_id="t-det", model="gpt-oss-120b", requests=reqs)

        assert b1["id"] != b2["id"]
        assert b1["batch_sha256"] == b2["batch_sha256"]


class TestBatchEconomicsAndCutoff:
    def test_fifty_percent_off_peak_batch_discount(self) -> None:
        manager = BatchQueueManager()
        reqs = [
            {"prompt_tokens": 1000, "completion_tokens": 500},
            {"prompt_tokens": 2000, "completion_tokens": 1500},
        ]
        batch = manager.submit_batch(requests=reqs)
        plan = batch["north_star_batch_plan"]

        assert OFF_PEAK_BATCH_DISCOUNT_RATE == pytest.approx(0.50)
        assert plan["batch_discount_pct"] == pytest.approx(50.0)
        assert plan["total_prompt_tokens"] == 3000
        assert plan["total_completion_tokens"] == 2000
        assert plan["total_tokens"] == 5000

        assert plan["interactive_cost_per_1m_tokens_usd"] > 0.0
        assert plan["batch_cost_per_1m_tokens_usd"] == pytest.approx(
            plan["interactive_cost_per_1m_tokens_usd"] * 0.5, rel=1e-5
        )
        assert plan["estimated_batch_cost_usd"] > 0.0
        assert plan["estimated_batch_cost_usd"] == pytest.approx(
            plan["interactive_estimated_cost_usd"] * 0.5, rel=1e-5
        )
        assert plan["savings_usd"] == pytest.approx(
            plan["interactive_estimated_cost_usd"] - plan["estimated_batch_cost_usd"],
            rel=1e-5,
        )

    def test_compute_bound_batch_cutoff_activated_for_small_and_large_batches(self) -> None:
        manager = BatchQueueManager()

        small_batch = manager.submit_batch(requests=_sample_requests(2))
        small_plan = small_batch["north_star_batch_plan"]
        assert small_plan["planned_batch_size"] == 32
        assert small_plan["speculation_active"] is False
        assert small_plan["effective_speculation"] == "none"
        assert small_plan["reason"] == "COMPUTE_BOUND_BATCH_CUTOFF"

        large_batch = manager.submit_batch(requests=_sample_requests(64))
        large_plan = large_batch["north_star_batch_plan"]
        assert large_plan["planned_batch_size"] == 64
        assert large_plan["speculation_active"] is False
        assert large_plan["effective_speculation"] == "none"
        assert large_plan["reason"] == "COMPUTE_BOUND_BATCH_CUTOFF"


class TestSovereignTierLock:
    def test_air_gapped_tier_enforces_on_prem_never_spill_lock(self) -> None:
        manager = BatchQueueManager()
        batch = manager.submit_batch(
            tenant_id="defense-sovereign",
            requests=_sample_requests(4),
            sovereign_tier="air_gapped",
        )

        assert batch["sovereign_tier"] == "air_gapped"
        assert batch["sovereign_lock"] == SOVEREIGN_LOCK_AIR_GAPPED == "ENFORCED_ON_PREM_NEVER_SPILL"
        assert batch["north_star_batch_plan"]["sovereign_lock"] == "ENFORCED_ON_PREM_NEVER_SPILL"

    def test_global_tier_does_not_apply_air_gapped_lock(self) -> None:
        manager = BatchQueueManager()
        batch = manager.submit_batch(
            tenant_id="commercial-global",
            requests=_sample_requests(2),
            sovereign_tier="global",
        )

        assert batch["sovereign_tier"] == "global"
        assert batch["sovereign_lock"] == SOVEREIGN_LOCK_STANDARD
        assert batch["sovereign_lock"] != "ENFORCED_ON_PREM_NEVER_SPILL"


class TestValidationAndConcurrency:
    def test_empty_requests_raises_value_error(self) -> None:
        manager = BatchQueueManager()
        with pytest.raises(ValueError, match="non-empty"):
            manager.submit_batch(requests=[])

    @pytest.mark.parametrize(
        "bad_requests",
        [
            None,
            "not-a-list",
            ["not-a-dict"],
            [{"prompt": "ok"}, 123],
        ],
    )
    def test_malformed_requests_raise_value_error(self, bad_requests: object) -> None:
        manager = BatchQueueManager()
        with pytest.raises(ValueError):
            manager.submit_batch(requests=bad_requests)  # type: ignore[arg-type]

    def test_blank_tenant_or_model_raises_value_error(self) -> None:
        manager = BatchQueueManager()
        with pytest.raises(ValueError):
            manager.submit_batch(tenant_id="   ", requests=_sample_requests(1))
        with pytest.raises(ValueError):
            manager.submit_batch(model="", requests=_sample_requests(1))

    def test_thread_safe_concurrent_submissions(self) -> None:
        manager = BatchQueueManager()

        def _submit(idx: int) -> str:
            b = manager.submit_batch(
                tenant_id=f"tenant-{idx}",
                requests=_sample_requests(2),
            )
            return b["id"]

        with ThreadPoolExecutor(max_workers=8) as pool:
            ids = list(pool.map(_submit, range(24)))

        assert len(set(ids)) == 24
        assert len(manager.list_batches()) == 24

    def test_global_batch_queue_singleton_exported(self) -> None:
        assert isinstance(GLOBAL_BATCH_QUEUE, BatchQueueManager)
