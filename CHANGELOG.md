# Changelog

All notable releases of **Inference North Star (`inference-north-star`)** from `v1.0.0` through `v18.0.0`.

> **Epistemic Honesty Boundary:** Across all releases, `gateway_http_measured_locally: true` and `measured_on_silicon: false`. Localhost HTTP, Server-Sent Events (SSE) word-by-word streaming, security middleware, local database persistence, and Prometheus metric counters are measured live; pre-silicon chip calculation rates, Special Purpose Vehicle (SPV) loan economics, and Sense-to-Silicon `R3_SPICE_GATE` circuit simulations remain analytical models pending physical chip lab sign-off.

---

## [v18.0.0] — Print-Ready Offline PDFs
- **Offline PDF Publication Suite (`evidence/pdfs/`)**: Exported print-ready, self-contained PDF editions of all five flagship documents so reviewers can read, share, and archive them without running a local web server:
  - `evidence/pdfs/16-Slide-Conference-Keynote.pdf`
  - `evidence/pdfs/First-Principles-AI-Inference-Whitepaper.pdf`
  - `evidence/pdfs/Eastlink-Capital-10-Slide-Pitch-Deck.pdf`
  - `evidence/pdfs/Eastlink-Capital-Executive-One-Pager.pdf`
  - `evidence/pdfs/Enterprise-Security-Compliance-Brief.pdf`
- **Documentation Parity**: Synchronized `README.md` and `CHANGELOG.md` through `v18.0.0` while preserving all `v1.0.0`–`v11.0.0` runtime, SDK, and deployment references.

## [v17.0.0] — Museum-Grade Visual Craft
- **Unified Editorial Design System**: Applied a consistent warm-parchment (`#f3ede2`) and terracotta (`#9a4a22`) color palette, calibrated typography, dark-mode toggle (`[data-theme="dark"]`), and print-clean CSS rules across the interactive course, whitepaper, conference keynote, executive decks, and web console.
- **Zero-Green Visual Standard**: Removed all green accents from stylesheets so status indicators, diagrams, and charts maintain high contrast and clean print legibility.

## [v16.0.0] — Ground-Zero Primers
- **Zero-Background Plain English**: Rewrote course modules, whitepaper chapters, keynote slides, and executive briefs so readers with no prior AI hardware background can follow every claim.
- **Strict Terminology Discipline**: Defined every technical term (such as token, inference, Key-Value cache, Attention-FFN Disaggregation, and Debt Service Coverage Ratio) on first use, with zero analogies, zero marketing clichés, and automated checks enforcing those rules.

## [v15.0.0] — Custom 2.5D Scale Models
- **Isometric 2.5D Hardware & Architecture Diagrams**: Added custom inline SVG 2.5D scale models showing mixed-chip server racks, memory tiers (High Bandwidth Memory, CPU RAM, and solid-state drives), prompt-reading versus answer-writing hardware splits, and private network boundaries across the web screens, course, whitepaper, and slide decks.

## [v14.0.0] — 16-Slide Conference Keynote
- **Interactive 16-Slide Presentation (`course/Conference-Keynote-Slide-Deck.html`)**: Built a self-contained 16-slide browser keynote deck (`data-slide="1"` through `data-slide="16"`) with keyboard navigation, presenter speaker notes, and 8+ inline vector diagrams served live at `/course/Conference-Keynote-Slide-Deck.html`.

## [v13.0.0] — 7-Chapter 5-Whys Whitepaper
- **First-Principles Whitepaper (`course/First-Principles-AI-Inference-Whitepaper.html` & `.md`)**: Authored a 7-chapter technical whitepaper that traces every hardware bottleneck, memory limit, privacy lock, and financing ratio down to physical and financial root causes using structured 5-Whys chains and 6+ custom inline vector diagrams.

## [v12.0.0] — Interactive 6-Module Course
- **Signal-Desk Interactive Course (`course/course.html`)**: Added a 6-module self-paced learning experience served at `/course/course.html`, complete with a live `Plain words` / `Technical codes` terminology switch, dark mode, and 5+ interactive inline diagrams covering how AI models read prompts, store conversation memory, split math across chips, and enforce private data boundaries.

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
