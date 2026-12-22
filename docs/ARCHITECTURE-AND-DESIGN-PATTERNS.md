# Architecture & Design Patterns (Plain-English Technical Reference)

This document explains how `inference-north-star` processes a request from start to finish, why its seven core software patterns are structured the way they are, what engineering trade-offs were chosen, and how every major failure mode recovers automatically.

> **Verification Boundary:** `gateway_http_measured_locally: true`, `measured_on_silicon: false`. Every HTTP control, privacy lock, circuit breaker, rate limiter, and SHA-256 audit log described below runs and is tested locally in Python. Hardware speed and cabinet power outputs remain analytical models until physical hardware passes all 5 lab gates in `silicon_bringup_gate.py`.

---

## 1. End-to-End Request Lifecycle (6 Steps)

When an application sends a question to `POST /v1/chat/completions`, the request passes through six deterministic stages before the caller receives a signed response:

1. **Entry, Access Check & Rate Cap (`server.py` / `asgi_app.py` -> `security_middleware.py`, `oidc_auth.py`):**
   The HTTP listener accepts the connection. If authentication is enabled (`NORTH_STAR_REQUIRE_AUTH=true`), `security_middleware.py` checks the caller's Bearer API key or `oidc_auth.py` verifies the signed HS256 JWT session. Next, the rate limiter checks whether the caller has exceeded their per-second request budget (`NORTH_STAR_RATE_LIMIT_RPS` and burst limit); if exceeded, the server immediately returns `HTTP 429` with a `Retry-After` header before spending compute.
2. **Privacy Scan & Residency Lock (`pii_guard.py`):**
   Before any routing decision is made, `pii_guard.py` scans the prompt text locally for personal or medical identifiers (Social Security numbers, email addresses, phone numbers, credit-card patterns, or patient notes). If sensitive data is detected—or if the tenant is already marked `air_gapped`—the request is locked to private on-site execution (`NEVER_SPILL_OFF_PREM`).
3. **Prefix Reuse & Multi-Arm Chip Selection (`prefix_cache_router.py`, `telemetry_bandit.py`, `fleet_federator.py`):**
   `prefix_cache_router.py` computes a SHA-256 fingerprint of the prompt's opening context so repeated conversation starts return to a server that already holds those Key-Value (KV) cache entries in memory. When `model: "auto"` is requested, `telemetry_bandit.py` uses Thompson Sampling statistics to choose the chip pool with the strongest recent speed-and-cost score, while `fleet_federator.py` enforces regional and `air_gapped` residency boundaries.
4. **Upstream Forwarding or Local Disaggregated Execution (`gateway_proxy.py`, `upstream_connector.py`):**
   If live external AI servers (such as vLLM, SGLang, or TensorRT-LLM) are configured, `upstream_connector.py` verifies the target address against the privacy lock, checks the target's circuit breaker, and forwards the request. If no external server is configured (or during local dry runs), `gateway_proxy.py` computes the disaggregated routing plan and response locally. Non-urgent workloads submitted to `/v1/batches` are grouped by `batch_queue.py` (`batch_size >= 32`) for a 50% off-peak cost discount.
5. **Streaming Delivery & Crash-Safe Spend Recording (`server.py`, `state_store.py`, `enterprise_store.py`):**
   When `stream: true` is set, the server streams word-pieces (tokens) back immediately using unbuffered Server-Sent Events (SSE); otherwise it returns a single JSON object. In parallel, the storage backend records token counts, latency, and tenant dollar spend inside SQLite Write-Ahead Logging (WAL) or PostgreSQL, enforcing per-tenant spend caps (`HTTP 429` when a tenant's budget is exhausted).
6. **Tamper-Evident Receipt & Live Telemetry (`state_store.py`, `enterprise_store.py`, `GET /metrics`):**
   Every completed request appends a record to the hash-chained audit log by hashing the current event together with the previous entry's SHA-256 digest. Prometheus counters on `GET /metrics` increment immediately, and any auditor can call `GET /api/audit-verify` to prove that no historical record was modified or deleted.

---

## 2. Seven Core Design Patterns Explained in Everyday Words

### Pattern 1: Ports-and-Adapters Storage & Rate Limiting
- **Where it lives:** `enterprise_store.py`, `state_store.py`
- **How it works:** The rest of the application talks only to a narrow interface (`StateBackend` protocol and `SlidingWindowRateLimiter`), never directly to database drivers. By default, `create_enterprise_store()` plugs in zero-dependency `SQLiteBackend` (using crash-safe WAL mode) and a thread-safe in-memory rate limiter. When `NORTH_STAR_POSTGRES_URL` or `NORTH_STAR_REDIS_URL` is set in production, `create_enterprise_store()` swaps in `PostgresBackend` or Redis Lua sliding-window counters without changing a single line of routing or gateway code.
- **Why it matters:** Developers and CI pipelines run all 395+ tests locally with zero external containers, while enterprise multi-node clusters get shared PostgreSQL and Redis state.

### Pattern 2: Circuit Breaker Backup Switches
- **Where it lives:** `upstream_connector.py`
- **How it works:** Each connected AI server has its own independent failure counter and timer. After 3 consecutive failures (`failure_threshold = 3`), the circuit breaker trips **open** for 30 seconds (`cooldown_s = 30.0`), immediately sending new requests to healthy backup servers instead of letting users wait on dead sockets. After 30 seconds, the breaker enters a **half-open** probe state: one test request checks whether the server recovered; success closes the breaker, while failure opens it for another cooldown window.
- **Why it matters:** A single stalled or crashing inference server cannot drag down the rest of the cluster.

### Pattern 3: Fail-Closed Privacy Lock
- **Where it lives:** `pii_guard.py`, `upstream_connector.py`, `incident_notifier.py`, `fleet_federator.py`
- **How it works:** Before opening any network socket for an `air_gapped` request or outage webhook, the code parses the destination host and verifies it is strictly localhost (`127.0.0.1`, `::1`) or an RFC1918 private network (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`). Any public hostname or external IP raises `SovereignRouteViolationError` or `SovereignWebhookViolationError` immediately—stopping the call before a single byte leaves the machine.
- **Why it matters:** Regulated healthcare, financial, and defense data cannot leak to public cloud endpoints even if an operator enters a misconfigured URL.

### Pattern 4: Staged `5% -> 25% -> 100%` Rollout with Auto-Undo
- **Where it lives:** `canary_engine.py`, `afd_compiler.py`
- **How it works:** New low-level chip math programs (kernels) first pass an offline FP32-vs-FP8 numerical check in `afd_compiler.py`. In production rollout simulation, `canary_engine.py` shifts only 5% of requests to the candidate program, inspects accuracy drift and tail latency, promotes to 25% if healthy, and only reaches 100% after both stages pass. If any stage breaches tolerance, the engine aborts promotion and reverts to the last verified baseline automatically.
- **Why it matters:** Bad chip code is caught on a small slice of requests instead of breaking all users at once.

### Pattern 5: Tamper-Evident Hash Chain
- **Where it lives:** `state_store.py`, `enterprise_store.py`, `GET /api/audit-verify`
- **How it works:** The first audit entry starts from a fixed 64-zero genesis hash (`GENESIS_HASH`). Each new entry computes `SHA-256(previous_hash + canonical_entry_json)` and stores both the entry and its digest. Running `GET /api/audit-verify` replays the entire chain from entry 1 to the latest row; if anyone alters, inserts, or deletes even one character in a historical row, every subsequent hash mismatches.
- **Why it matters:** Gives security and compliance teams cryptographic proof that access, routing, and spend logs were not altered after the fact.

### Pattern 6: Multi-Arm Cost & Speed Router
- **Where it lives:** `telemetry_bandit.py`
- **How it works:** Each available chip pool (such as monolithic H100 vs. split H100 + SRAM cards) is treated as an independent option with tracked success/reward statistics. On each `model: "auto"` call, Thompson Sampling draws a random sample from each pool's current distribution and picks the winner. Pools that consistently deliver lower latency and lower cost per million tokens get chosen most often, while occasional exploration detects when another pool speeds up.
- **Why it matters:** Replaces brittle, hand-edited static routing tables with self-adjusting selection that responds to live workload changes.

### Pattern 7: Epistemic Truth Gate
- **Where it lives:** `silicon_bringup_gate.py`, `federation_contract.py`
- **How it works:** Every API descriptor and verification report carries an explicit `measured_on_silicon` boolean. By default it is locked to `false` (`BLOCKED_PRE_SILICON`). It can only flip to `true` when `evaluate_silicon_bringup_gate()` receives all 5 physical lab proofs together: (1) a non-empty physical board serial ID and ISO timestamp, (2) positive measured decode speed (`measured_tok_s > 0`), (3) measured numerical cosine similarity `>= 0.995`, (4) measured power `> 0` and `<= 20,000` watts, and (5) all 4 independent specialist sign-offs.
- **Why it matters:** Prevents analytical models or local software tests from ever being misrepresented as measured physical chip benchmarks.

---

## 3. Key Engineering Trade-Offs

| Decision | Option Chosen | Alternative Rejected | Plain-English Reason |
| :--- | :--- | :--- | :--- |
| **Core Runtime Dependencies** | Python 3.12 standard modules only for core server, crypto, SQLite, and SDK | Heavy web framework + ORM + async broker required at install | Anyone can clone the repo and run `python server.py` and `pytest -q` in seconds with zero dependency conflicts, while optional ASGI/Postgres/Redis drivers plug in cleanly for scale. |
| **Default Local State Storage** | SQLite with Write-Ahead Logging (WAL) | Plain JSON flat files or mandatory external PostgreSQL | WAL survives sudden process crashes and supports concurrent reads without requiring operators to install a database server first. |
| **Privacy Enforcement Point** | Hard pre-socket IP/CIDR check inside `upstream_connector.py` and `incident_notifier.py` | Policy warning logs or UI-only toggles | A warning log still leaks private data; failing closed before opening a network socket makes accidental data egress structurally impossible. |
| **OpenAPI Specification** | Single Python source (`federation_contract.py`) verified by `test_openapi_sync.py` | Hand-edited static YAML file | Hand-edited specs drift out of sync with live routes; generating `/openapi.json` from code and testing every route guarantees the playground and docs stay accurate. |
| **Root Module Layout** | Flat root `.py` modules with a documented 6-area map (`AGENTS.md`, `docs/REPO-MAP.md`) | Deep nested package refactor moving 40+ files | Preserves 100% backward compatibility for all 395+ tests, CLI scripts, and external imports while giving humans and AI agents instant clarity. |
| **Hardware Claim Labeling** | Explicit two-flag split (`gateway_http_measured_locally: true`, `measured_on_silicon: false`) | Single combined "verified" badge | Keeps local software proof completely honest and prevents confusing HTTP server benchmarks with physical chip lab tests. |

---

## 4. Failure Modes & Exact Recovery Behavior

| Failure Mode | Detection Signal | Automatic Recovery Action | Operator Verification |
| :--- | :--- | :--- | :--- |
| **Upstream AI server hangs or returns 5xx** | 3 consecutive request errors or timeouts in `upstream_connector.py` | Circuit breaker opens for 30s (`CircuitOpenError`); router shifts calls to healthy backup targets and probes half-open after cooldown. | `GET /api/upstreams` shows target breaker state (`open`, `half_open`, `closed`) and EWMA latency. |
| **Private (`air_gapped`) prompt targets public URL** | `pii_guard.py` PII match or `air_gapped` tenant + non-RFC1918 host | Raises `SovereignRouteViolationError` or `SovereignWebhookViolationError` before any socket opens; blocks egress and logs audit event. | `GET /api/compliance-audit` confirms sovereignty control passes; `GET /api/audit-verify` logs the blocked attempt. |
| **Candidate chip kernel drifts in accuracy or latency** | `canary_engine.py` stage check exceeds cosine-similarity or tail-latency threshold | Halts `5% -> 25% -> 100%` promotion immediately and reverts 100% of calls to the last verified baseline kernel. | `POST /api/canary` response includes `rolled_back: true` and exact stage failure reason. |
| **Tenant exceeds spend cap or request-rate limit** | `security_middleware.py` token bucket or `state_store.py` budget check | Rejects excess calls with `HTTP 429` and `Retry-After` header without dispatching upstream GPU compute. | `GET /api/telemetry` and `GET /metrics` show tenant spend and `429` counter increments. |
| **Historical audit log row modified on disk** | SHA-256 chain mismatch during `verify_audit_chain()` | Flags exact tampered row index and reports `valid: false` instead of silently trusting corrupted history. | `GET /api/audit-verify` returns `{"valid": false, ...}` identifying the first broken link. |
| **Incomplete physical hardware lab claim** | Missing serial, low cosine similarity (`< 0.995`), power `> 20 kW`, or `< 4` specialist sign-offs | `silicon_bringup_gate.py` returns `BLOCKED_PRE_SILICON` and keeps `measured_on_silicon: false`. | `POST /api/bringup-gate` lists each of the 5 gate booleans so engineers see exactly what is missing. |
| **Single-process HTTP server saturates CPU** | High local request queuing or P99 latency rise on `server.py` | Deploy behind `uvicorn asgi_app:app --workers 4`, `deploy/nginx-tls.conf`, and PostgreSQL/Redis via `enterprise_store.py`. | `POST /api/load-bench` and `GET /metrics` confirm multi-worker throughput and stable P99 latency. |
