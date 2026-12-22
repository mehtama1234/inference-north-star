# AGENTS.md — AI-Agent & Engineer Operating Guide

## What This Repository Is

`inference-north-star` is an independent local control server that splits AI language-model math across mixed computer chips, checks custom low-level chip math programs before production use, and enforces strict on-site privacy locks for regulated customer data. It exposes an OpenAI-compatible HTTP gateway, an offline batch queue, a live operations console, an interactive API playground, Prometheus metrics, and a 25-tool Model Context Protocol (MCP) server using zero external Python dependencies beyond Python 3.12's standard modules (with optional drivers for ASGI, PostgreSQL, and Redis). Every software HTTP and security control is measured live on your local machine (`gateway_http_measured_locally: true`), while physical chip speed, rack power, and equipment-loan projections remain analytical models (`measured_on_silicon: false`) until real hardware passes all 5 lab qualification gates.

---

## Exact Subsystem Map (6 Logical Areas)

Do **not** move or rename root `.py` modules; all 395+ automated tests import them directly from the repository root.

### 1. Gateway & Routing
- `server.py` — Multi-threaded HTTP server (`:8765`) serving the 3 web screens, REST APIs, OpenAI-compatible gateway, Prometheus `/metrics`, and `/mcp`.
- `asgi_app.py` — Multi-worker ASGI adapter for running the control server under `uvicorn`.
- `gateway_proxy.py` — OpenAI-compatible `/v1/chat/completions` handler supporting `model: "auto"`, word-by-word Server-Sent Events (SSE) streaming, spend caps, and upstream forwarding.
- `openai_compat_extra.py` — OpenAI-compatible `/v1/models` and `/v1/embeddings` endpoints.
- `batch_queue.py` — Offline `/v1/batches` job queue applying a 50% off-peak discount for grouped non-urgent jobs (`batch_size >= 32`).
- `telemetry_bandit.py` — Multi-arm Thompson-Sampling router tracking per-pool latency, cost, and tenant spending budgets.
- `prefix_cache_router.py` — SHA-256 prompt-prefix affinity router that keeps repeated conversation starts on warm servers.
- `fleet_federator.py` — Multi-region routing planner honoring `global` vs. `air_gapped` residency boundaries.
- `upstream_connector.py` — Live HTTP forwarder to external OpenAI-compatible inference servers with per-target circuit breakers and a hard RFC1918/localhost lock for `air_gapped` workloads.
- `mcp_server.py` — Native JSON-RPC 2.0 MCP server (HTTP `/mcp` and stdio) exposing 25 live tools.
- `north_star_sdk.py` — Zero-dependency Python 3.12 client (`NorthStarClient`) for the gateway and control APIs.

### 2. Chip Physics & Safety Gates
- `bridge_engine.py` — Live bridge reading calculations from sibling repositories (`inferlens-bench`, `llm-router-xray`, and `ai-hardware-analysis`).
- `afd_compiler.py` — Attention-FFN Disaggregation (AFD) layer partitioner and FP32-vs-FP8 numerical equivalence checker.
- `kv_tier_planner.py` — Multi-tier conversation-memory (KV cache) placement planner across HBM, CPU DRAM, and NVMe storage.
- `precision_spec_planner.py` — Number-format (BF16/FP8/FP4/INT4) and speculative-decoding planner.
- `rack_physics.py` — 4-server, 20 kW air-cooled cabinet power, breaker, and 38 °C ambient thermal margin calculator.
- `hardware_probe.py` — Local host CPU, GPU, and memory capability detector.
- `canary_engine.py` — Staged `5% -> 25% -> 100%` chip-code rollout engine with automatic rollback on accuracy drift or latency spikes.
- `chaos_failover.py` — Hardware fault-injection drill simulator (SRAM card drop, H100 ECC error, link partition) measuring recovery time.
- `slo_healer.py` — Automated latency/error diagnosis and remediation planner.
- `eval_harness.py` — Partner model output quality and drift verification harness.
- `silicon_bringup_gate.py` — Track-B physical hardware qualification gate enforcing all 5 lab attestations before `measured_on_silicon` can flip to `true`.
- `autonomous_loop.py` — 24-hour mixed-workload replay simulator comparing monolithic 8x H100 servers against split mixed-chip nodes.
- `shadow_audit.py` — Customer historical log replay and projected savings estimator.

### 3. Enterprise Scale & Security
- `security_middleware.py` — Optional Bearer API key authentication (`NORTH_STAR_API_KEYS`) and token-bucket rate limiting (`HTTP 401`/`429` with `Retry-After`).
- `oidc_auth.py` — Enterprise OIDC and HS256 JWT session issuer and verifier (`POST /api/auth/session`).
- `pii_guard.py` — Local zero-dependency scanner and redactor for personal and medical data (SSNs, emails, phone numbers, medical notes) that escalates sensitive prompts to `air_gapped`.
- `state_store.py` — Crash-safe SQLite write-ahead logging (WAL) store for tenant spend, routing stats, specialist sign-offs, and SHA-256 hash-chained audit logs.
- `enterprise_store.py` — Pluggable `StateBackend` protocol (`SQLiteBackend`, `PostgresBackend`) and `SlidingWindowRateLimiter` (Redis or in-memory fallback).
- `compliance_auditor.py` — 10-control SOC2, HIPAA, GDPR, and NIST compliance checker (`GET /api/compliance-audit`).
- `incident_notifier.py` — `HMAC-SHA256` signed outage webhook dispatcher with retries, dead-letter logging, and a hard block (`SovereignWebhookViolationError`) on `air_gapped` external URLs.
- `federation_contract.py` — Single source of truth for the OpenAPI 3.1.0 specification (`GET /openapi.json`) and Meta-Hub federation descriptor (`GET /api/federation`).

### 4. Evidence & Deck Generators
- `spv_underwriter.py` — 32-node equipment Special Purpose Vehicle (SPV) loan and `-50%` price-stress Debt Service Coverage Ratio (DSCR) calculator.
- `pilot_kit_generator.py` — Customer pilot deployment package and return-on-investment dossier generator.
- `export_pitch_deck.py` — Generator for the Eastlink Capital 10-slide HTML pitch deck.
- `export_executive_brief.py` — Generator for the Eastlink Capital executive one-pager and security brief.
- `load_benchmark.py` — Concurrent local HTTP load test and Prometheus counter reconciler.
- `live_bench_runner.py` — Live SSE streaming benchmark measuring Time-to-First-Token (TTFT) and Inter-Token Latency (ITL).
- `demo_showcase.py` — 6-part live terminal walkthrough of the control server.
- `north_star_cli.py` — Command-line runner (`verify-all`, `doctor`, `simulate`, `compile`, `replay`).
- `quickstart.py` — 60-second zero-GPU onboarding and dry-run verifier.

### 5. Front-End & Course
- `index.html`, `app.js`, `styles.css` — 4-Step Executive Explorer (`GET /`) with Plain-words/Technical-codes toggle, live 3-second router demo, roofline sliders, Unified Suite Hub, and `Ctrl+K` Quick-Jump Palette.
- `ops.html` — Live Operations Console (`GET /ops.html`) with tenant spend, bandit stats, failover drills, SSO switcher, and sign-offs.
- `api-docs.html` — Interactive OpenAPI 3.1.0 API Playground (`GET /api-docs.html`).
- `course/` — Self-paced 6-module interactive course (`course.html`), 8-chapter 5-Whys whitepaper (`First-Principles-AI-Inference-Whitepaper.html` / `.md`), 18-slide conference keynote (`Conference-Keynote-Slide-Deck.html`), and 12-slide system architecture deck (`System-Architecture-and-Design-Deck.html`).
- `docs/` — Enterprise vision and 3-stage expansion plan (`docs/ENTERPRISE-VISION-AND-PLAN.md`), plain-English module map (`docs/REPO-MAP.md`), architecture and design patterns (`docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md`), production runbook (`docs/PRODUCTION-RUNBOOK.md`), launch kit (`docs/LAUNCH-AND-OUTREACH-KIT.md`), and 2026 research landscape (`docs/SOTA-Research-and-Startups-Landscape-2026.md`).
- `assets/` — Brand favicon (`favicon.svg`) and bespoke 2.5D architectural hardware plates.
- `sdk/north_star_client.mjs` — Zero-dependency Node.js 18+ client (`NorthStarClient`).

### 6. Deploy & IaC
- `deploy_manifest.py` — Programmatic generator and validator for container, Kubernetes, Prometheus, and policy manifests.
- `deploy/` — `Dockerfile`, `docker-compose.yml`, `k8s-deployment.yaml`, `nginx-tls.conf`, `prometheus-scrape.yaml`, `helm/inference-north-star/`, `terraform/`, and `monitoring/` (Grafana + Prometheus alerts).
- `fly.toml`, `render.yaml` — One-click hosted cloud deployment blueprints with persistent `/data` SQLite volumes.
- `pyproject.toml`, `.github/` — Package metadata and continuous-integration workflows.

---

## Exact Commands

Run all commands from the repository root:

```bash
# Run the full automated test suite
pytest -q

# Start the local HTTP server (web UI, OpenAI gateway, /metrics, /mcp on port 8765)
python server.py

# Start the multi-worker production ASGI server
uvicorn asgi_app:app --workers 4

# Run the full built-in verification check across all engines and local HTTP benchmarks
python north_star_cli.py verify-all

# Run the 60-second dry-run walkthrough without external GPUs
python quickstart.py --dry-run
```

---

## Non-Negotiable Repo Laws

1. **Sense-to-Silicon Visual Palette with ZERO Green:** Every HTML page, CSS stylesheet, and inline `<svg>` must use the warm Coffee, Cream, and Champagne palette (`#f3ede2` paper, `#fbf7f0` card, `#e5dccb` sand, `#18130f` ink, `#9a4a22` rust accent, `#b5894d` ochre). **Never** use the word `green` or green hex values (`#00ff00`, `#0f0`, `#10b981`, `#22c55e`, `#16a34a`, `#2e7d32`, `#4caf50`) in CSS rules or SVGs. Enforced by `tests/test_ui_laws.py`, `tests/test_course_and_keynote.py`, `tests/test_launch_polish.py`, and `tests/test_architecture_and_agent_ready.py`.
2. **Zero Analogies, Zero Clichés, Zero Unexplained Jargon:** User-facing prose, decks, and docs must explain technical concepts directly in plain English and define every technical term on first use. Never use physical metaphors or hype words. Enforced by automated regex checks across `course/` and `docs/`.
3. **Epistemic Honesty (`measured_on_silicon: false`):** Never claim physical non-NVIDIA hardware performance is measured until real silicon passes all 5 gates in `silicon_bringup_gate.py` (physical board serial + timestamp, positive measured throughput, cosine similarity >= 0.995, power <= 20 kW, and all 4 independent specialist sign-offs). Always distinguish `gateway_http_measured_locally: true` from `measured_on_silicon: false`.
4. **OpenAPI Route Synchronization:** Every new HTTP route added to `server.py` **must** be registered in `federation_contract.py` (`build_openapi_spec`) so `tests/test_openapi_sync.py` stays 100% green.
