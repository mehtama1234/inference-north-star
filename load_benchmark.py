"""Live Concurrent Multi-Tenant Gateway Load-Test & SLA Benchmark Harness.

Milestone 14:
  Spins up a real local ThreadingHTTPServer running `NorthStarHandler` and fires
  concurrent multi-threaded HTTP requests across a realistic mix of:
    - `model: "auto"` (Online Thompson-Sampling silicon bandit)
    - `stream: true` (OpenAI SSE chunked streaming)
    - `sovereign_tier: "air_gapped"` (regulated traffic under 128K load)

  Measures real wall-clock P50/P95/P99 HTTP gateway latency (ms), throughput (req/s),
  100% HTTP 200 reliability, zero air-gapped sovereignty leaks, and exact reconciliation
  against live Prometheus `GET /metrics` counters.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import json
import threading
import time
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import Any

from telemetry_bandit import GLOBAL_TELEMETRY

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def _percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = min(len(sorted_vals) - 1, max(0, int(round((pct / 100.0) * (len(sorted_vals) - 1)))))
    return round(sorted_vals[idx], 2)


def run_concurrent_load_benchmark(
    *,
    total_requests: int = 32,
    concurrent_workers: int = 8,
    write_receipt: bool = True,
) -> dict[str, Any]:
    """Execute a real concurrent HTTP load test against NorthStarHandler."""
    from server import NorthStarHandler

    total_requests = max(4, min(200, int(total_requests)))
    concurrent_workers = max(1, min(32, int(concurrent_workers)))

    GLOBAL_TELEMETRY.reset()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), NorthStarHandler)
    port = httpd.server_address[1]
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    latencies_ms: list[float] = []
    status_200_count = 0
    air_gapped_sent = 0
    air_gapped_leaks = 0
    sse_verified_count = 0
    auto_bandit_count = 0

    def _fire_one(i: int) -> dict[str, Any]:
        is_air = (i % 3 == 0)
        is_sse = (i % 4 == 1)
        is_auto = (i % 2 == 0)
        payload = {
            "model": "auto" if is_auto else "kimi-k3-mla",
            "tenant_id": f"load-tenant-{i % 4}",
            "sovereign_tier": "air_gapped" if is_air else "global",
            "stream": is_sse,
            "simulated_context_k": 128 if is_air else 4,
            "simulated_batch_size": 16 if is_air else 4,
            "messages": [{"role": "user", "content": f"Load benchmark request #{i}"}],
        }
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        with opener.open(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            dt_ms = (time.perf_counter() - t0) * 1000.0
            lock_hdr = resp.headers.get("X-NorthStar-Sovereign-Lock", "")
            arm_hdr = resp.headers.get("X-NorthStar-Bandit-Arm", "")
            return {
                "status": resp.status,
                "latency_ms": dt_ms,
                "is_air": is_air,
                "air_leak": is_air and (lock_hdr != "ENFORCED_ON_PREM_NEVER_SPILL"),
                "is_sse": is_sse,
                "sse_ok": (not is_sse) or ("data: [DONE]" in raw),
                "is_auto": is_auto and arm_hdr.endswith(":auto"),
            }

    t_start = time.perf_counter()
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=concurrent_workers) as pool:
            futs = [pool.submit(_fire_one, i) for i in range(total_requests)]
            for f in concurrent.futures.as_completed(futs):
                r = f.result()
                latencies_ms.append(r["latency_ms"])
                if r["status"] == 200:
                    status_200_count += 1
                if r["is_air"]:
                    air_gapped_sent += 1
                if r["air_leak"]:
                    air_gapped_leaks += 1
                if r["is_sse"] and r["sse_ok"]:
                    sse_verified_count += 1
                if r["is_auto"]:
                    auto_bandit_count += 1

        total_elapsed_s = max(0.001, time.perf_counter() - t_start)

        # Reconcile against live Prometheus GET /metrics
        with opener.open(f"http://127.0.0.1:{port}/metrics", timeout=5) as mresp:
            prom_text = mresp.read().decode("utf-8")
    finally:
        httpd.shutdown()
        httpd.server_close()

    latencies_ms.sort()
    prom_reconciled = (
        f"north_star_requests_total {total_requests}" in prom_text
        and f"north_star_air_gapped_pinned_total {air_gapped_sent}" in prom_text
    )

    result: dict[str, Any] = {
        "schema": "inference_north_star.gateway_load_benchmark.v1",
        "generated_unix_ts": int(time.time()),
        "config": {
            "total_requests": total_requests,
            "concurrent_workers": concurrent_workers,
        },
        "measured_http_gateway": {
            "success_200_count": status_200_count,
            "success_rate_pct": round((status_200_count / total_requests) * 100.0, 2),
            "total_elapsed_s": round(total_elapsed_s, 3),
            "throughput_req_s": round(total_requests / total_elapsed_s, 2),
            "p50_latency_ms": _percentile(latencies_ms, 50),
            "p95_latency_ms": _percentile(latencies_ms, 95),
            "p99_latency_ms": _percentile(latencies_ms, 99),
            "auto_bandit_routed": auto_bandit_count,
            "sse_streams_verified": sse_verified_count,
            "air_gapped_sent": air_gapped_sent,
            "air_gapped_leaks": air_gapped_leaks,
            "prometheus_counters_reconciled": prom_reconciled,
        },
        "epistemic_boundary": {
            "gateway_http_measured_locally": True,
            "silicon_kernels_measured_on_hardware": False,
            "note": "HTTP concurrency, latency, SSE framing, and Prometheus reconciliation are measured live on localhost; underlying silicon FLOPs remain pre-silicon analytical/simulation estimates.",
        },
    }

    canonical = json.dumps(result, sort_keys=True, separators=(",", ":")).encode("utf-8")
    result["benchmark_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_receipt:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        out_path = EVIDENCE_DIR / "gateway_load_benchmark.json"
        out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
        result["receipt_path"] = str(out_path)

    return result


if __name__ == "__main__":
    res = run_concurrent_load_benchmark(total_requests=32, concurrent_workers=8)
    m = res["measured_http_gateway"]
    print(
        f"Live Load Bench ({res['config']['total_requests']} reqs @ {res['config']['concurrent_workers']} workers) | "
        f"200 OK: {m['success_rate_pct']}% | {m['throughput_req_s']} req/s | "
        f"P50/P95/P99: {m['p50_latency_ms']}/{m['p95_latency_ms']}/{m['p99_latency_ms']} ms | "
        f"Air-Gapped Leaks: {m['air_gapped_leaks']} | Prom Reconciled: {m['prometheus_counters_reconciled']} | "
        f"SHA256: {res['benchmark_sha256'][:16]}..."
    )
