# Repository Map (`inference-north-star`)

Every folder and module in this repository is explained below in one plain-English sentence. Root `.py` files stay at the top level so existing imports and all automated tests continue to work without path changes.

---

## Top-Level Folders

| Folder | What It Holds |
| :--- | :--- |
| `.github/` | Automated test workflows that run whenever code changes are pushed. |
| `assets/` | Brand icon (`favicon.svg`) and 2.5D hardware diagrams shown in the web screens and decks. |
| `course/` | Self-paced interactive course, 8-chapter whitepaper, 18-slide conference keynote, and 12-slide system architecture deck. |
| `deploy/` | Container, Kubernetes Helm, Terraform private-cloud, TLS proxy, and Grafana/Prometheus monitoring templates. |
| `docs/` | Enterprise vision plan (`docs/ENTERPRISE-VISION-AND-PLAN.md`), architecture guide, repository map, production runbook, launch kit, and 2026 research landscape. |
| `evidence/` | Signed JSON verification receipts, tamper-evident SQLite state files, investor HTML briefs, and print-ready offline PDFs (`evidence/pdfs/`). |
| `sdk/` | Zero-dependency JavaScript/Node.js 18+ client module (`north_star_client.mjs`) for calling the control server. |
| `tests/` | Automated test suite verifying every calculator, privacy lock, HTTP route, OpenAPI spec, UI rule, and deck. |

---

## Root Configuration, Guides & Web Files

| File | What It Does |
| :--- | :--- |
| `README.md` | Main project overview, plain-English feature list, quickstart commands, and verification boundaries. |
| `AGENTS.md` | Operating guide for AI agents and engineers listing the 6 subsystems, exact commands, and 4 repository laws. |
| `llms.txt` | Machine-readable index linking all docs, web screens, HTTP endpoints, MCP tools, decks, and offline PDFs. |
| `NORTH_STAR_CHARTER.md` | Three-phase technical and business charter defining project goals and boundaries. |
| `CHANGELOG.md` | Complete release log documenting every milestone from `v1.0.0` through `v25.0.0`. |
| `CONTRIBUTING.md` | Rules and checklist for contributing code and keeping tests green. |
| `LICENSE` | Open-source license governing how this software can be used and shared. |
| `pyproject.toml` | Python package definition, entry points, and test configuration. |
| `fly.toml` | Fly.io cloud deployment config with a persistent `/data` disk and `/api/health` checks. |
| `render.yaml` | Render cloud blueprint deploying the Docker web service with persistent storage on port `8765`. |
| `index.html` | Main 4-step executive web guide (`GET /`) with plain-words toggle, live router test, and Suite Hub. |
| `app.js` | Browser logic powering the 4-step guide, roofline sliders, live router demo, and `Ctrl+K` Quick-Jump Palette. |
| `styles.css` | Shared Coffee, Cream, and Champagne visual stylesheet with light mode, dark mode, and print layout. |
| `ops.html` | Live operations console (`GET /ops.html`) showing tenant budgets, routing scores, failover drills, and sign-offs. |
| `api-docs.html` | Interactive browser playground (`GET /api-docs.html`) wired directly to `/openapi.json`. |

---

## Core Python Modules (Grouped by Job)

### 1. Gateway & Routing
| Module | What It Does |
| :--- | :--- |
| `server.py` | Runs the local multi-threaded HTTP server on port `8765` serving all web screens, APIs, `/metrics`, and `/mcp`. |
| `asgi_app.py` | Wraps the control server in an ASGI interface so `uvicorn` can run multiple worker processes. |
| `gateway_proxy.py` | Handles OpenAI-compatible `/v1/chat/completions` calls with automatic chip selection, SSE word streaming, and budget caps. |
| `openai_compat_extra.py` | Implements OpenAI-compatible `/v1/models` listing and `/v1/embeddings` vector generation. |
| `batch_queue.py` | Queues non-urgent `/v1/batches` jobs into groups of 32 or more to apply a 50% off-peak cost discount. |
| `telemetry_bandit.py` | Uses Thompson Sampling statistics to choose the fastest, lowest-cost chip pool while tracking per-tenant spend. |
| `prefix_cache_router.py` | Hashes prompt beginnings with SHA-256 so repeated conversation starts return to servers holding warm memory. |
| `fleet_federator.py` | Selects regional server clusters while respecting public (`global`) versus private (`air_gapped`) residency rules. |
| `upstream_connector.py` | Forwards live requests to external OpenAI-compatible AI servers behind circuit breakers and a private-network lock. |
| `mcp_server.py` | Exposes 25 control-server actions as standard Model Context Protocol (MCP) JSON-RPC 2.0 tools over HTTP or stdio. |
| `north_star_sdk.py` | Provides a zero-dependency Python 3.12 client class (`NorthStarClient`) for calling gateway and control endpoints. |

### 2. Chip Physics & Safety Gates
| Module | What It Does |
| :--- | :--- |
| `bridge_engine.py` | Connects to sibling repositories (`inferlens-bench`, `llm-router-xray`, `ai-hardware-analysis`) to pull live math and ledger counts. |
| `afd_compiler.py` | Splits AI model layers between memory chips and math cards and checks FP32-versus-FP8 numerical accuracy. |
| `kv_tier_planner.py` | Plans how conversation memory (KV cache) is placed across chip HBM, server DRAM, and NVMe disks. |
| `precision_spec_planner.py` | Evaluates smaller number formats (BF16, FP8, FP4, INT4) and speculative decoding to lower compute cost. |
| `rack_physics.py` | Calculates 4-server cabinet electricity use against a 20 kW air-cooled breaker limit and 38 °C room heat stress. |
| `hardware_probe.py` | Inspects the local computer's CPU, memory, and available GPU devices. |
| `canary_engine.py` | Rolls out new chip math programs in `5% -> 25% -> 100%` stages and rolls back automatically on drift or slowdowns. |
| `chaos_failover.py` | Simulates chip failures, memory errors, and network breaks to measure automatic recovery time. |
| `slo_healer.py` | Diagnoses latency or error-rate breaches and proposes automated recovery actions. |
| `eval_harness.py` | Tests model output quality and numerical drift across partner evaluation prompts. |
| `silicon_bringup_gate.py` | Enforces all 5 physical lab checks required before `measured_on_silicon` can ever change from `false` to `true`. |
| `autonomous_loop.py` | Replays 24 hours of mixed AI workloads to compare 8 identical NVIDIA H100 chips against a split mixed-chip server. |
| `shadow_audit.py` | Replays sample customer request logs to estimate cost savings and privacy lock behavior before switching live systems. |

### 3. Enterprise Scale & Security
| Module | What It Does |
| :--- | :--- |
| `security_middleware.py` | Checks optional Bearer API keys and enforces per-second request limits with `HTTP 401`/`429` responses. |
| `oidc_auth.py` | Issues and verifies signed HS256 JWT enterprise login sessions for tenant and role isolation. |
| `pii_guard.py` | Scans prompts locally for personal or medical details and forces sensitive requests onto private on-site servers. |
| `state_store.py` | Persists tenant spending, routing counts, specialist sign-offs, and hash-chained audit logs in SQLite WAL storage. |
| `enterprise_store.py` | Provides pluggable SQLite/PostgreSQL storage backends and a Redis/in-memory sliding-window rate limiter. |
| `compliance_auditor.py` | Runs a 10-control check covering SOC2, HIPAA, GDPR, NIST, and epistemic verification boundaries. |
| `incident_notifier.py` | Sends HMAC-SHA256 signed outage webhooks with retries while blocking `air_gapped` alerts from public URLs. |
| `federation_contract.py` | Builds the authoritative OpenAPI 3.1.0 specification (`/openapi.json`) and Meta-Hub federation contract (`/api/federation`). |

### 4. Evidence, Calculators & CLI Runners
| Module | What It Does |
| :--- | :--- |
| `spv_underwriter.py` | Models a 32-server equipment loan and verifies Debt Service Coverage Ratio (DSCR) even under a 50% price drop. |
| `pilot_kit_generator.py` | Generates a customer pilot deployment checklist and return-on-investment summary. |
| `export_pitch_deck.py` | Exports the Eastlink Capital 10-slide HTML investor presentation into `evidence/`. |
| `export_executive_brief.py` | Exports the Eastlink Capital executive one-pager and enterprise security brief into `evidence/`. |
| `load_benchmark.py` | Runs a multi-client local HTTP load test and reconciles results against Prometheus `/metrics`. |
| `live_bench_runner.py` | Measures live local SSE streaming Time-to-First-Token (TTFT) and Inter-Token Latency (ITL). |
| `demo_showcase.py` | Runs a 6-part terminal demonstration of routing, privacy locks, rollouts, and verification receipts. |
| `north_star_cli.py` | Provides the command-line interface (`verify-all`, `doctor`, `simulate`, `compile`, `replay`). |
| `quickstart.py` | Runs a 60-second zero-GPU onboarding check confirming the local server and core calculators work. |

### 5. Deployment Manifests
| Module / Path | What It Does |
| :--- | :--- |
| `deploy_manifest.py` | Generates and validates Docker, Kubernetes, Prometheus, and routing-policy files inside `deploy/`. |
| `deploy/docker-compose.yml` | Launches the control server and Prometheus together in local containers with health checks. |
| `deploy/nginx-tls.conf` | Terminates TLS 1.3 and HTTP/2 in front of port `8765` with unbuffered SSE streaming. |
| `deploy/helm/inference-north-star/` | Packages Kubernetes deployment, service, horizontal autoscaling, and strict network-isolation templates. |
| `deploy/terraform/` | Defines private-cloud VPC, encryption key, and firewall rules with zero public outbound internet access. |
| `deploy/monitoring/` | Supplies a ready-to-import Grafana dashboard and Prometheus alert rules for latency, errors, and spend. |
