"""Live integration tests for live_bench_runner against real NorthStarHandler."""

from __future__ import annotations

import json
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

from live_bench_runner import EVIDENCE_DIR, benchmark_live_endpoint, main
from server import NorthStarHandler
from silicon_bringup_gate import evaluate_silicon_bringup_gate


def _start_live_server() -> tuple[ThreadingHTTPServer, str]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, f"http://127.0.0.1:{port}"


def test_benchmark_live_endpoint_against_north_star_server() -> None:
    httpd, base_url = _start_live_server()
    try:
        report = benchmark_live_endpoint(
            base_url=base_url,
            model="gpt-oss-120b",
            num_requests=6,
            concurrency=2,
            sovereign_tier="global",
            write_receipt=True,
        )
    finally:
        httpd.shutdown()
        httpd.server_close()

    assert report["schema"] == "inference_north_star.live_sse_benchmark.v1"
    summary = report["summary"]
    assert summary["total_requests"] == 6
    assert summary["success_count"] == 6
    assert summary["failure_count"] == 0
    assert summary["success_rate_pct"] == 100.0

    # Positive wall-clock TTFT, latency, chunks, and decode tok/s
    assert summary["ttft_p50_ms"] > 0.0
    assert summary["ttft_p95_ms"] >= summary["ttft_p50_ms"]
    assert summary["ttft_p99_ms"] >= summary["ttft_p95_ms"]
    assert summary["latency_p50_ms"] > 0.0
    assert summary["latency_p95_ms"] >= summary["latency_p50_ms"]
    assert summary["latency_p99_ms"] >= summary["latency_p95_ms"]
    assert summary["total_chunks"] > 0
    assert summary["total_estimated_tokens"] > 0
    assert summary["mean_itl_ms_per_chunk"] >= 0.0
    assert summary["measured_decode_tok_s"] > 0.0

    # Every individual request succeeded with SSE chunks & [DONE]
    assert len(report["requests"]) == 6
    for req in report["requests"]:
        assert req["ok"] is True
        assert req["status"] == 200
        assert req["saw_done"] is True
        assert req["ttft_ms"] > 0.0
        assert req["chunk_count"] > 0
        assert req["decode_tok_s"] > 0.0

    # SHA-256 signing & receipt persistence
    sha = report["live_bench_sha256"]
    assert isinstance(sha, str) and len(sha) == 64
    receipt_path = Path(report["receipt_path"])
    assert receipt_path == EVIDENCE_DIR / "live_sse_benchmark.json"
    assert receipt_path.exists()
    persisted = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert persisted["live_bench_sha256"] == sha
    assert persisted["summary"]["success_rate_pct"] == 100.0

    # Honest pre-silicon epistemic contract via silicon_bringup_gate
    draft = report["bringup_attestation_draft"]
    assert draft["board_serial_id"] == ""
    assert draft["specialist_signoffs"] == []
    assert draft["measured_tok_s"] == summary["measured_decode_tok_s"]

    gate_eval = evaluate_silicon_bringup_gate(draft, write_receipt=False)
    assert gate_eval["status"] == "BLOCKED_PRE_SILICON"
    assert gate_eval["measured_on_silicon"] is False
    assert gate_eval["qualified_for_measured_silicon"] is False
    assert gate_eval["gates"]["measured_throughput_positive"] is True
    assert gate_eval["gates"]["physical_board_serial_and_timestamp"] is False
    assert gate_eval["gates"]["all_4_specialist_signoffs_present"] is False


def test_live_bench_runner_cli() -> None:
    httpd, base_url = _start_live_server()
    try:
        rc = main(
            [
                "--url",
                base_url,
                "--model",
                "kimi-k3-mla",
                "--requests",
                "4",
                "--concurrency",
                "2",
                "--no-receipt",
            ]
        )
    finally:
        httpd.shutdown()
        httpd.server_close()

    assert rc == 0
