# Inference North Star (`inference-north-star`) — `v11.0.0`

**Autonomous Heterogeneous AI Inference Fabric** — uniting Attention-FFN Disaggregation (AFD), AI-Synthesized Roofline Kernels, Sovereign Multi-Region & Prefix-Affinity Routing, GPU-SPV Private Credit Underwriting, Rack Thermal/Power Physics, Autonomous SLO Self-Healing, Mooncake/LMCache KV-Tier Planning, OpenAI-Compatible SSE Streaming & Offline `/v1/batches`, HMAC-Signed Incident Webhooks, Prometheus `/metrics`, and a 23-Tool Native MCP JSON-RPC 2.0 Server.

> **Epistemic Honesty Boundary:** `gateway_http_measured_locally: true`, `measured_on_silicon: false`. HTTP concurrency, SSE TTFT/ITL framing, RBAC/rate-limit enforcement, SHA-256 audit chains, SQLite WAL persistence, and Prometheus reconciliation are measured live on localhost; underlying silicon FLOPs, SPV amortization, offline batch cost discounts, and Sense-to-Silicon `R3_SPICE_GATE` runs remain pre-silicon / analytical proofs requiring specialist sign-offs prior to physical rack deployment.

---

## 3 Live Web UIs (`python server.py` on `:8765`)

| Route | Interface | Capabilities |
| :--- | :--- | :--- |
| `GET /` | **4-Step Executive Explorer** | Interactive Attention-FFN Disaggregation explainer, stress-test console (`Plain words ↔ Technical codes`, Dark Mode, Print), Step 4 Customer Shadow Audit & Silicon Bring-Up Gate |
| `GET /ops.html` | **Live Operations Cockpit** | Real-time SRE & operator control plane for tenant budgets, Thompson-Sampling bandit posteriors, upstream circuit-breaker health, audit-chain verification, and specialist sign-offs |
| `GET /api-docs.html` | **Interactive OpenAPI 3.1 Playground** | Live browser explorer wired to `GET /openapi.json` (33+ documented paths) for executing requests against the control plane, OpenAI gateway, and MCP server |

---

## Connected Sibling Repositories

| Layer | Connected Repository | Live Integration |
| :--- | :--- | :--- |
| **KV-Cache & Roofline Math** | `inferlens-bench` (`inferlens_bench.kv_model`) | Live MLA/GQA KV budgets, PagedAttention waste, and Monolithic 8× H100 vs. AFD roofline ceilings |
| **Sovereign Spillover Control** | `llm-router-xray` (`router_core.cluster_spillover`) | Live HBM/TTFT spillover for `global` traffic + hard `NEVER_SPILL_OFF_PREM` lock for `air_gapped` |
| **Pre-Silicon Hardware Ledger** | `ai-hardware-analysis` (*Sense-to-Silicon*) | Reads real `master_10k_ledger.json` (**52 packs / 18,201 signed runs**, `R3_SPICE_GATE`) |
| **Federation Contract** | `deep-tech-meta-hub` (`:8300`) | Exposes `GET /api/federation` (`ADVISORY_SHADOW_ONLY`, `measured_verified: false`) & `GET /openapi.json` |

---

## Zero-Dependency Client SDKs

- **Python SDK (`north_star_sdk.py`)**: Pure Python 3.12 stdlib `NorthStarClient` driving `/v1/chat/completions` (JSON & SSE), `/api/health`, `/api/telemetry`, `/metrics`, kernel compilation, autonomous replays, SPV/rack/canary/chaos engines, and MCP JSON-RPC.
- **Node.js ESM SDK (`sdk/north_star_client.mjs`)**: Zero-dependency Node.js 18+ ESM `NorthStarClient` built on global `fetch` with case-insensitive header access for the OpenAI gateway and control plane.

```python
from north_star_sdk import NorthStarClient

client = NorthStarClient("http://127.0.0.1:8765")
resp, headers = client.chat([{"role": "user", "content": "Hello"}], model="auto")
```

```javascript
import { NorthStarClient } from "./sdk/north_star_client.mjs";

const client = new NorthStarClient("http://127.0.0.1:8765");
const { body, headers } = await client.chat([{ role: "user", content: "Hello" }], { model: "auto" });
```

---

## Security, Compliance & Production Hardening (`v11.0.0`)

- **Opt-In Bearer RBAC & Token-Bucket Rate Limiting (`security_middleware.py`)**: Per-tenant Bearer API key authentication (`NORTH_STAR_API_KEYS`) and token-bucket throttling (`NORTH_STAR_RATE_LIMIT_RPS`, `NORTH_STAR_RATE_LIMIT_BURST`) with `HTTP 401`/`429` + `Retry-After` and strict security headers.
- **SHA-256 Hash-Chained Audit Trail**: Every HTTP response is logged into a tamper-evident SHA-256 hash chain verifiable live via `GET /api/audit-verify`.
- **SQLite WAL Persistence (`state_store.py`)**: Durable write-ahead-logged storage for multi-tenant FinOps telemetry, bandit state, and specialist bring-up sign-offs (`/api/signoffs`).
- **10-Control SOC2 / HIPAA / GDPR / NIST Compliance Auditor (`compliance_auditor.py`)**: Automated control verification and evidence pack export via `GET /api/compliance-audit`.
- **Live SSE TTFT/ITL Benchmark Runner (`live_bench_runner.py`)**: Measures real localhost streaming Time-to-First-Token (TTFT), Inter-Token Latency (ITL), and throughput against `/v1/chat/completions`.
- **Offline Batch Inference Queue (`/v1/batches`, `batch_queue.py`)**: OpenAI-compatible offline batch queue applying high-throughput compute-bound serving plans (`batch_size >= 32`), 50% off-peak batch discounts, and hard `air_gapped` on-prem sovereignty locks.
- **HMAC-SHA256 Signed Incident Webhooks (`incident_notifier.py`)**: Constant-time `X-NorthStar-Signature` (`sha256=<hex>`) webhook dispatcher with automatic retries, JSONL dead-letter logging, and hard sovereignty enforcement blocking `air_gapped` incidents from leaving private/local URLs (`SovereignWebhookViolationError`).
- **Multi-Upstream Circuit-Breaker Failover (`upstream_connector.py`)**: Live health checks and automatic failover across on-prem vLLM and AFD upstreams (`GET /api/upstreams`).

---

## Enterprise Deployments (`deploy/`)

| Artifact | Path | What It Provides |
| :--- | :--- | :--- |
| **Docker Compose** | `deploy/docker-compose.yml` | Local multi-service container stack with persistent volumes and health checks |
| **Enterprise Helm Chart** | `deploy/helm/inference-north-star/` | Production Kubernetes chart with Deployment, Service, HorizontalPodAutoscaler (`hpa.yaml`), and Air-Gapped `NetworkPolicy` (`networkpolicy.yaml`) |
| **Air-Gapped Terraform IaC** | `deploy/terraform/` | Private VPC, KMS encryption keys, and strict zero-`0.0.0.0/0` egress security groups (`main.tf`, `variables.tf`, `outputs.tf`) |
| **Observability Stack** | `deploy/monitoring/` | Pre-built Grafana dashboard (`grafana-dashboard.json`) and Prometheus alerting rules (`prometheus-alerts.yaml`) |
| **Generated Deploy Pack** | `POST /api/deploy-pack` | Emits & validates `deploy/Dockerfile`, `deploy/k8s-deployment.yaml`, `deploy/prometheus-scrape.yaml`, and `deploy/fabric-policy.json` |

---

## Live API & Protocol Surface (`:8765` · 33+ OpenAPI Paths · 23 MCP Tools)

| Category | Endpoints |
| :--- | :--- |
| **Web UIs & Specs** | `GET /`, `GET /ops.html`, `GET /api-docs.html`, `GET /openapi.json`, `GET /api/federation`, `GET /metrics` |
| **Health, Security & Hardware** | `GET /api/health`, `GET /api/audit-verify`, `GET /api/compliance-audit`, `GET /api/hardware-probe`, `GET /api/upstreams`, `GET/POST /api/signoffs` |
| **OpenAI Gateway & Batch** | `POST /v1/chat/completions` (`model: "auto"`, `stream: true` SSE, `HTTP 429` budget cap), Offline `/v1/batches` (`batch_queue.py`) |
| **Routing, KV & Precision** | `POST /api/simulate`, `POST /api/compile`, `POST /api/fleet-route`, `POST /api/prefix-route`, `POST /api/kv-tier`, `POST /api/precision-plan` |
| **Reliability, Ops & Bench** | `POST /api/canary`, `POST /api/chaos`, `POST /api/slo-heal`, `POST /api/load-bench`, `POST /api/eval-harness`, `POST /api/shadow-audit`, `POST /api/bringup-gate` |
| **FinOps, Physics & GTM** | `GET /api/presets`, `GET /api/telemetry`, `POST /api/replay`, `POST /api/spv`, `POST /api/rack`, `POST /api/pilot-kit`, `POST /api/deploy-pack` |
| **Native MCP Server** | `POST /mcp` (JSON-RPC 2.0 HTTP) & `python mcp_server.py` (stdio) exposing **23 live tools** |

---

## Quickstart

```powershell
# 1. One-command master verification (seals all engines, invariants & live HTTP load bench)
python north_star_cli.py verify-all

# 2. Run the 6-Act Live Demo Showcase
python demo_showcase.py

# 3. Run the full pytest suite
python -m pytest -v

# 4. Launch all 3 Web UIs, OpenAI SSE gateway, Prometheus /metrics, and 23-tool MCP server
python server.py
```

See [CHANGELOG.md](CHANGELOG.md) for the complete release history from `v1.0.0` through `v11.0.0`.
