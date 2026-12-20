# Changelog

All notable releases of **Inference North Star (`inference-north-star`)** from `v1.0.0` through `v11.0.0`.

> **Epistemic Honesty Boundary:** Across all releases, `gateway_http_measured_locally: true` and `measured_on_silicon: false`. Localhost HTTP, SSE streaming, security middleware, persistence, and Prometheus metrics are measured live; pre-silicon FLOPs, SPV economics, and Sense-to-Silicon `R3_SPICE_GATE` runs remain analytical proofs pending physical silicon sign-off.

---

## [v11.0.0] — Offline Batch Queue, HMAC-Signed Incident Webhooks & Documentation Sync
- **OpenAI-Compatible Offline Batch Queue (`/v1/batches`, `batch_queue.py`)**: Zero-dependency batch submission and execution engine applying high-throughput compute-bound serving plans (`batch_size >= 32`), 50% off-peak batch discounts, explicit epistemic boundaries, and hard `air_gapped` on-prem sovereignty locks.
- **HMAC-SHA256 Signed Incident Webhooks (`incident_notifier.py`)**: Constant-time `X-NorthStar-Signature` (`sha256=<hex>`) webhook dispatcher with retry backoff, JSONL dead-letter logging, and hard sovereignty enforcement (`SovereignWebhookViolationError`) preventing `air_gapped` incidents from leaking to non-private URLs.
- **Unified `v11.0.0` Documentation & Sync Tests**: Updated `README.md`, added `CHANGELOG.md` covering `v1.0.0`–`v11.0.0`, and added `tests/test_docs_sync.py` to enforce documentation parity across all UIs, SDKs, and enterprise deployment artifacts.

## [v10.0.0] — Sovereign Launch Edition
- **Prefix-Affinity KV Router (`prefix_cache_router.py`, `POST /api/prefix-route`)**: Stateful SHA-256 prefix-affinity routing preserving 90% warm prompt-cache discounts while honoring sovereign tier locks.
- **Air-Gapped Terraform IaC (`deploy/terraform/`)**: Private VPC, KMS encryption, and zero-`0.0.0.0/0` egress security configurations (`main.tf`, `variables.tf`, `outputs.tf`).
- **Observability Pack (`deploy/monitoring/`)**: Pre-built Grafana dashboard (`grafana-dashboard.json`) and Prometheus alerting rules (`prometheus-alerts.yaml`).
- **Protocol Expansion**: Expanded to **23 MCP tools** and **33 OpenAPI 3.1 paths** (`281/281` tests passing).

## [v9.0.0] — Live SSE Benchmark Runner, Enterprise Helm Chart & Interactive API Playground
- **Live SSE TTFT/ITL Benchmark Runner (`live_bench_runner.py`)**: Real-time streaming benchmark harness measuring Time-to-First-Token (TTFT) and Inter-Token Latency (ITL) over localhost SSE.
- **Enterprise Helm Chart (`deploy/helm/inference-north-star/`)**: Production Kubernetes chart with HorizontalPodAutoscaler (`hpa.yaml`) and strict Air-Gapped `NetworkPolicy` (`networkpolicy.yaml`).
- **Interactive OpenAPI 3.1 Playground (`/api-docs.html`)**: Browser-based API explorer wired directly to `GET /openapi.json` (`261/261` tests passing).

## [v8.0.0] — Pilot-Ready Hardening & Container Stack
- **Live Server Auth & Rate Limiting**: Wired opt-in Bearer RBAC (`APIKeyAuth`) and per-tenant token-bucket rate limiting (`TokenBucketRateLimiter`) directly into `server.py`.
- **Multi-Upstream Circuit-Breaker Failover**: Live upstream health monitoring and automatic SSE failover across on-prem vLLM and AFD endpoints (`GET /api/upstreams`).
- **Docker Compose & CI**: Added `deploy/docker-compose.yml` and full CI verification (`244/244` tests passing).

## [v7.0.0] — Real Hardware Probe & 10-Control Compliance Evidence Pack
- **Host Hardware Discovery Probe (`hardware_probe.py`, `GET /api/hardware-probe`)**: Live local GPU/CPU/memory inspection.
- **10-Control Compliance Auditor (`compliance_auditor.py`, `GET /api/compliance-audit`)**: Automated SOC2, HIPAA, GDPR, and NIST control verification and evidence pack generation.
- **OpenAPI & MCP Expansion**: Synced 31 OpenAPI 3.1 paths and 22 MCP tools (`236/236` tests passing).

## [v6.0.0] — Autonomous SLO Self-Healer, KV-Tier Planner & 6-Act Live Demo
- **Autonomous SLO Self-Healer (`slo_healer.py`, `POST /api/slo-heal`)**: Automated diagnosis and remediation for latency/SLO incidents.
- **Mooncake/LMCache KV-Tier Planner (`kv_tier_planner.py`, `POST /api/kv-tier`)**: Multi-tier KV-cache placement across HBM, CPU DRAM, and NVMe.
- **6-Act Live Demo Showcase (`demo_showcase.py`)**: End-to-end scripted executive and technical walkthrough with 20 MCP tools (`223/223` tests passing).

## [v5.0.0] — Customer Pilot Kit, Adaptive Precision Planner & Live Ops Cockpit
- **Customer Pilot Kit & LOI Generator (`pilot_kit_generator.py`, `POST /api/pilot-kit`)**: Generates tailored customer pilot deployment kits and ROI dossiers.
- **NVFP4/MXFP4 + EAGLE-3 Adaptive Serving Planner (`precision_spec_planner.py`, `POST /api/precision-plan`)**: Optimizes serving precision and speculative decoding against target TPOT and accuracy budgets.
- **Live Operations Cockpit (`/ops.html`)**: Dedicated real-time SRE/operator dashboard and 18 MCP tools (`159/159` tests passing).

## [v4.0.0] — Multi-Region Sovereign Fleet, Partner Eval Harness & Node.js ESM SDK
- **Multi-Region Geo-Sovereign Fleet Router (`fleet_federator.py`, `POST /api/fleet-route`)**: Latency- and sovereignty-aware routing across regional clusters.
- **12-Task Partner Eval Harness (`eval_harness.py`, `POST /api/eval-harness`)**: Model quality and numerical drift evaluation suite.
- **Zero-Dependency Node.js ESM SDK (`sdk/north_star_client.mjs`)**: Native `fetch`-based JS/ESM client alongside 16 MCP tools (`132/132` tests passing).

## [v3.0.0] — Customer-Pilot Readiness
- **Live vLLM Upstream Forwarding**: Real upstream HTTP/SSE proxying with on-prem sovereignty checks.
- **SQLite WAL Telemetry Persistence (`state_store.py`)**: Durable storage for FinOps ledger, bandit posteriors, and specialist sign-offs (`/api/signoffs`).
- **Step 4 Shadow Audit & Bring-Up Gate UI**: Added customer shadow-traffic audit (`POST /api/shadow-audit`) and silicon bring-up gate (`POST /api/bringup-gate`) controls to the web console (`112/112` tests passing).

## [v2.0.0] — Production Security Hardening
- **Security Middleware (`security_middleware.py`)**: Introduced opt-in Bearer RBAC, token-bucket rate limiting, security response headers, and tamper-evident SHA-256 hash-chained HTTP audit logs (`GET /api/audit-verify`).
- **Persistent State & Upstream Circuit Breaker**: Added SQLite WAL state store and live upstream circuit-breaker abstractions (`104/104` tests passing).

## [v1.0.0] — Initial Autonomous Heterogeneous Inference Fabric
- **Core Engines**: Attention-FFN Disaggregation (AFD) compiler (`afd_compiler.py`), cross-repo bridge (`bridge_engine.py`), 24-tick autonomous replay (`autonomous_loop.py`), GPU-SPV Private Credit underwriter (`spv_underwriter.py`), Rack Thermal/Power physics auditor (`rack_physics.py`), Canary rollout engine (`canary_engine.py`), Chaos failover drills (`chaos_failover.py`), Deploy pack generator (`deploy_manifest.py`), and Concurrent HTTP load benchmark (`load_benchmark.py`).
- **Protocols & Tooling**: 4-Step Executive Explorer (`/`), OpenAI-compatible SSE gateway (`/v1/chat/completions`), Prometheus `/metrics`, OpenAPI 3.1 & Meta-Hub federation contract, 14-tool Native MCP server (`mcp_server.py`), Python SDK (`north_star_sdk.py`), CLI (`north_star_cli.py`), and Eastlink Capital executive brief / pitch deck exporters (`50/50` tests passing).
