"""Zero-dependency Live OpenAI/vLLM SSE Streaming TTFT & ITL Benchmark Runner.

Fires concurrent real HTTP `POST {base_url}/v1/chat/completions` requests with
`"stream": True`, reads each Server-Sent Events (SSE) stream line-by-line, and
measures real wall-clock:
  - TTFT (ms): Time to First non-empty `data:` content chunk
  - Total latency (ms)
  - Chunk count & estimated completion tokens
  - ITL (ms/chunk): Inter-chunk latency across content chunks
  - Measured decode throughput (tok/s)

Produces P50/P95/P99 latency distributions, a SHA-256 signed receipt at
`evidence/live_sse_benchmark.json`, and an honest `bringup_attestation_draft`
compatible with `silicon_bringup_gate.evaluate_silicon_bringup_gate(...)`
(leaving physical board metadata and specialist sign-offs blank so the gate
remains strictly `BLOCKED_PRE_SILICON` until human engineers stamp hardware data).
"""

from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 3)


def _run_single_sse_request(
    opener: urllib.request.OpenerDirector,
    endpoint_url: str,
    *,
    idx: int,
    model: str,
    sovereign_tier: str,
    api_key: str | None,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    payload = {
        "model": model,
        "stream": True,
        "sovereign_tier": sovereign_tier,
        "max_tokens": 128,
        "messages": [
            {
                "role": "user",
                "content": (
                    f"Live SSE streaming benchmark probe #{idx}: "
                    "report disaggregated attention/FFN status concisely."
                ),
            }
        ],
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        endpoint_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    t0 = time.perf_counter()
    first_chunk_ts: float | None = None
    last_chunk_ts: float | None = None
    content_chunks = 0
    content_parts: list[str] = []
    reported_completion_tokens = 0
    saw_done = False

    try:
        with opener.open(req, timeout=timeout_s) as resp:
            status = int(resp.status)
            for raw_line in resp:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str:
                    continue
                if data_str == "[DONE]":
                    saw_done = True
                    break
                try:
                    evt = json.loads(data_str)
                except json.JSONDecodeError:
                    continue

                content = ""
                choices = evt.get("choices")
                if isinstance(choices, list) and choices:
                    choice0 = choices[0]
                    if isinstance(choice0, dict):
                        delta = choice0.get("delta")
                        if isinstance(delta, dict) and isinstance(delta.get("content"), str):
                            content = delta["content"]
                        elif isinstance(choice0.get("text"), str):
                            content = choice0["text"]

                if content:
                    now = time.perf_counter()
                    if first_chunk_ts is None:
                        first_chunk_ts = now
                    last_chunk_ts = now
                    content_chunks += 1
                    content_parts.append(content)

                usage = evt.get("usage")
                if isinstance(usage, dict) and isinstance(usage.get("completion_tokens"), (int, float)):
                    reported_completion_tokens = int(usage["completion_tokens"])

        t_end = time.perf_counter()
        total_latency_ms = max(0.001, (t_end - t0) * 1000.0)
        ttft_ms = (
            max(0.001, (first_chunk_ts - t0) * 1000.0)
            if first_chunk_ts is not None
            else total_latency_ms
        )

        combined_text = "".join(content_parts).strip()
        word_count = len(combined_text.split()) if combined_text else 0
        estimated_tokens = (
            reported_completion_tokens
            if reported_completion_tokens > 0
            else max(content_chunks, int(round(word_count * 1.33)))
        )

        if content_chunks > 1 and first_chunk_ts is not None and last_chunk_ts is not None:
            decode_span_ms = max(0.001, (last_chunk_ts - first_chunk_ts) * 1000.0)
            itl_ms_per_chunk = decode_span_ms / (content_chunks - 1)
        else:
            itl_ms_per_chunk = max(0.0, total_latency_ms - ttft_ms)

        decode_tok_s = (
            estimated_tokens / max(1e-4, total_latency_ms / 1000.0)
            if estimated_tokens > 0
            else 0.0
        )

        ok = status == 200 and content_chunks > 0
        return {
            "request_index": idx,
            "ok": ok,
            "status": status,
            "saw_done": saw_done,
            "ttft_ms": round(ttft_ms, 3),
            "total_latency_ms": round(total_latency_ms, 3),
            "chunk_count": content_chunks,
            "estimated_tokens": estimated_tokens,
            "itl_ms_per_chunk": round(itl_ms_per_chunk, 3),
            "decode_tok_s": round(decode_tok_s, 2),
            "error": None if ok else "Empty SSE content stream",
        }
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        t_end = time.perf_counter()
        return {
            "request_index": idx,
            "ok": False,
            "status": getattr(exc, "code", 0) or 0,
            "saw_done": False,
            "ttft_ms": 0.0,
            "total_latency_ms": round(max(0.001, (t_end - t0) * 1000.0), 3),
            "chunk_count": 0,
            "estimated_tokens": 0,
            "itl_ms_per_chunk": 0.0,
            "decode_tok_s": 0.0,
            "error": str(exc),
        }


def benchmark_live_endpoint(
    *,
    base_url: str,
    model: str = "gpt-oss-120b",
    num_requests: int = 8,
    concurrency: int = 2,
    sovereign_tier: str = "global",
    api_key: str | None = None,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Run a live concurrent OpenAI/vLLM SSE streaming TTFT & ITL benchmark."""
    clean_base = base_url.strip().rstrip("/")
    if not clean_base:
        raise ValueError("base_url must be a non-empty HTTP(S) URL.")
    endpoint_url = (
        clean_base
        if clean_base.endswith("/v1/chat/completions")
        else f"{clean_base}/v1/chat/completions"
    )

    num_requests = max(1, int(num_requests))
    concurrency = max(1, min(num_requests, int(concurrency)))

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    samples: list[dict[str, Any]] = []

    t_start = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = [
            pool.submit(
                _run_single_sse_request,
                opener,
                endpoint_url,
                idx=i,
                model=model,
                sovereign_tier=sovereign_tier,
                api_key=api_key,
            )
            for i in range(num_requests)
        ]
        for fut in concurrent.futures.as_completed(futs):
            samples.append(fut.result())

    total_elapsed_s = max(1e-4, time.perf_counter() - t_start)
    samples.sort(key=lambda r: r["request_index"])

    succeeded = [s for s in samples if s["ok"]]
    success_count = len(succeeded)
    success_rate_pct = round((success_count / num_requests) * 100.0, 2)

    ttfts = sorted(s["ttft_ms"] for s in succeeded)
    latencies = sorted(s["total_latency_ms"] for s in succeeded)
    itls = [s["itl_ms_per_chunk"] for s in succeeded]

    total_chunks = sum(s["chunk_count"] for s in succeeded)
    total_estimated_tokens = sum(s["estimated_tokens"] for s in succeeded)
    mean_itl_ms = round(sum(itls) / len(itls), 3) if itls else 0.0
    measured_decode_tok_s = (
        round(total_estimated_tokens / total_elapsed_s, 2)
        if total_estimated_tokens > 0
        else 0.0
    )
    mean_request_decode_tok_s = (
        round(sum(s["decode_tok_s"] for s in succeeded) / len(succeeded), 2)
        if succeeded
        else 0.0
    )

    bringup_attestation_draft: dict[str, Any] = {
        "target_silicon": f"live-sse-endpoint:{model}",
        "board_serial_id": "",
        "lab_timestamp_iso": "",
        "measured_tok_s": measured_decode_tok_s,
        "measured_cosine_similarity": 0.0,
        "measured_power_watts": 0.0,
        "specialist_signoffs": [],
        "source_endpoint": endpoint_url,
        "note": (
            "Auto-populated from live SSE wall-clock benchmark. Remains "
            "BLOCKED_PRE_SILICON until a human engineer stamps physical "
            "board_serial_id, lab_timestamp_iso, measured_cosine_similarity, "
            "measured_power_watts, and all 4 specialist_signoffs."
        ),
    }

    result: dict[str, Any] = {
        "schema": "inference_north_star.live_sse_benchmark.v1",
        "generated_unix_ts": int(time.time()),
        "endpoint_url": endpoint_url,
        "config": {
            "base_url": clean_base,
            "model": model,
            "num_requests": num_requests,
            "concurrency": concurrency,
            "sovereign_tier": sovereign_tier,
            "auth_header_supplied": bool(api_key),
        },
        "summary": {
            "total_requests": num_requests,
            "success_count": success_count,
            "failure_count": num_requests - success_count,
            "success_rate_pct": success_rate_pct,
            "total_elapsed_s": round(total_elapsed_s, 4),
            "throughput_req_s": round(success_count / total_elapsed_s, 2),
            "total_chunks": total_chunks,
            "total_estimated_tokens": total_estimated_tokens,
            "ttft_p50_ms": _percentile(ttfts, 50),
            "ttft_p95_ms": _percentile(ttfts, 95),
            "ttft_p99_ms": _percentile(ttfts, 99),
            "latency_p50_ms": _percentile(latencies, 50),
            "latency_p95_ms": _percentile(latencies, 95),
            "latency_p99_ms": _percentile(latencies, 99),
            "mean_itl_ms_per_chunk": mean_itl_ms,
            "measured_decode_tok_s": measured_decode_tok_s,
            "mean_request_decode_tok_s": mean_request_decode_tok_s,
        },
        "bringup_attestation_draft": bringup_attestation_draft,
        "requests": samples,
    }

    canonical = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    result["live_bench_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "live_sse_benchmark.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["receipt_path"] = str(out_path)

    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Live OpenAI/vLLM SSE Streaming TTFT & ITL Benchmark Runner"
    )
    parser.add_argument(
        "--url",
        required=True,
        help="Base URL of the OpenAI-compatible server (e.g. http://127.0.0.1:8765)",
    )
    parser.add_argument("--model", default="gpt-oss-120b", help="Model name to benchmark")
    parser.add_argument("--requests", type=int, default=8, help="Total SSE requests to fire")
    parser.add_argument("--concurrency", type=int, default=2, help="Concurrent worker threads")
    parser.add_argument(
        "--sovereign-tier",
        default="global",
        choices=("global", "air_gapped", "eu_sovereign"),
        help="Sovereign routing tier header/field",
    )
    parser.add_argument("--api-key", default=None, help="Optional Bearer API key")
    parser.add_argument(
        "--no-receipt",
        action="store_true",
        help="Do not write evidence/live_sse_benchmark.json",
    )

    args = parser.parse_args(argv)
    report = benchmark_live_endpoint(
        base_url=args.url,
        model=args.model,
        num_requests=args.requests,
        concurrency=args.concurrency,
        sovereign_tier=args.sovereign_tier,
        api_key=args.api_key,
        write_receipt=not args.no_receipt,
    )
    s = report["summary"]
    print(
        f"Live SSE Benchmark ({report['endpoint_url']} | model={args.model}): "
        f"{s['success_count']}/{s['total_requests']} ({s['success_rate_pct']}%) | "
        f"TTFT P50={s['ttft_p50_ms']}ms P95={s['ttft_p95_ms']}ms P99={s['ttft_p99_ms']}ms | "
        f"Latency P50={s['latency_p50_ms']}ms P95={s['latency_p95_ms']}ms | "
        f"ITL={s['mean_itl_ms_per_chunk']}ms/chunk | "
        f"Decode={s['measured_decode_tok_s']} tok/s | "
        f"SHA256={report['live_bench_sha256'][:16]}..."
    )
    return 0 if s["success_count"] == s["total_requests"] else 1


if __name__ == "__main__":
    sys.exit(main())
