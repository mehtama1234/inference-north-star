# Inference North Star (`inference-north-star`) — `v25.0.0`

**Independent Control Software for Mixed-Chip AI** — a single control server that splits AI math across different types of computer chips, checks low-level chip math programs before customers use them, keeps private data inside a company's own servers, models server-rack electricity and loan economics, and provides live operations dashboards.

### What Is Measured Live vs. What Is Modeled

> **Verification Status:** `gateway_http_measured_locally: true`, `measured_on_silicon: false`

- **`gateway_http_measured_locally: true`:** Everything about the web server itself is measured live on your local computer—handling many simultaneous requests, word-by-word streaming delays, user access keys, per-second request caps, tamper-evident activity logs, crash-safe local database storage, and live metric counters.
- **`measured_on_silicon: false`:** Hardware calculation speeds, server-rack loan math, off-peak batch discounts, and pre-manufacturing electrical circuit simulations (`R3_SPICE_GATE`) are analytical models based on published hardware specifications. Physical lab sign-offs on real non-NVIDIA chips are required before deploying physical racks.

---

## Plain-English Guide to What This Software Does

When an AI model answers a question, it reads text and writes replies one word-piece at a time (each word-piece is called a **token**, roughly three-quarters of an English word; running a trained model to answer questions is called **inference**; answering many users over a network is called **serving**).

`inference-north-star` coordinates six practical jobs in one local server:

1. **Splitting AI Math Across Mixed Chips:** Separates reading the user's prompt (heavy arithmetic) from writing the answer word by word (heavy memory reading), and separates conversation-memory lookups (the **Key-Value cache**, or **KV cache**) from model-weight multiplications (**Attention-FFN Disaggregation**, or **AFD**). It also plans smaller number formats (such as 4-bit **FP4**) and shared memory tiers (Mooncake / LMCache) to reduce hardware cost and electricity use.
2. **Checking Low-Level Chip Code Safely:** Verifies custom chip math programs (**kernels**) against known-good accuracy checks and shifts live requests gradually (`5% → 25% → 100%`), rolling back automatically if errors or slowdowns appear.
3. **Keeping Private Data Inside Private Buildings:** Routes public (`global`) requests across available servers while enforcing a hard lock (`NEVER_SPILL_OFF_PREM`) so regulated (`air_gapped`) customer data and outage alerts never leave private local networks.
4. **Streaming & Offline Batch Serving:** Provides an OpenAI-compatible web endpoint (`POST /v1/chat/completions`) for live word-by-word streaming (using Server-Sent Events, or **SSE**) plus an offline queue (`/v1/batches`, `batch_queue.py`) that groups non-urgent requests into large sets (**batching**, `batch_size >= 32`) for a 50% off-peak cost discount.
5. **Security, Tamper-Evident Logs, and Compliance:**
   - **Access Keys & Request Caps (`security_middleware.py`):** Optional per-customer Bearer API keys (`NORTH_STAR_API_KEYS`) and per-second rate limits (`NORTH_STAR_RATE_LIMIT_RPS`, `NORTH_STAR_RATE_LIMIT_BURST`) returning standard `HTTP 401`/`429` responses with `Retry-After` headers.
   - **Tamper-Evident Audit Chain:** Every server response is linked to the previous one using a `SHA-256` cryptographic fingerprint; `GET /api/audit-verify` proves no historical record was altered.
   - **Crash-Safe Local Storage (`state_store.py`):** Stores customer spending, routing statistics, and engineer sign-offs (`/api/signoffs`) in a local SQLite database using write-ahead logging (WAL).
   - **10-Control Compliance Check (`compliance_auditor.py`):** Verifies 10 standard security and privacy controls for SOC2, HIPAA, GDPR, and NIST via `GET /api/compliance-audit`.
   - **Signed Alert Webhooks (`incident_notifier.py`):** Sends cryptographically signed outage alerts (`HMAC-SHA256` via `X-NorthStar-Signature`) with automatic retries, dead-letter logs, and a hard block (`SovereignWebhookViolationError`) preventing private `air_gapped` alerts from reaching public internet URLs.
   - **Automatic Failover (`upstream_connector.py`):** Monitors connected AI servers (`GET /api/upstreams`) and switches automatically to healthy backups if a server fails.
6. **Hardware Power & Financing Calculators:** Models 20-kilowatt air-cooled mixed-chip racks, upfront hardware purchase savings (**Capital Expenditure**, or **CapEx**), and loan safety ratios (**Debt Service Coverage Ratio**, or **DSCR**) for dedicated hardware-owning legal entities (**Special Purpose Vehicles**, or **SPVs**).

---

## Three Live Web Screens (`python server.py` on port `8765`)

| Web Address | Screen Name | What You Can Do There |
| :--- | :--- | :--- |
| `GET /` | **4-Step Executive Explorer** | Interactive plain-language guide to splitting AI math across mixed chips, cost and stress-test controls (`Plain words ↔ Technical codes`, Dark Mode, Print), and Step 4 Customer Shadow Audit & Physical Chip Lab Gate. |
| `GET /ops.html` | **Live Operations Console** | Real-time operator screen for tracking customer spending caps, adaptive routing statistics (Thompson-Sampling bandit scores), backup server health, tamper-evident log verification, and engineer sign-offs. |
| `GET /api-docs.html` | **Interactive API Playground** | Browser form connected to `GET /openapi.json` (33+ documented endpoints) to test requests directly against the control server, OpenAI-compatible gateway, and automated tool server. |

---

## Decks, Course, Whitepaper & Offline PDFs

All educational materials, slide decks, and executive briefs are written in zero-background plain English (every technical term is defined on first use) with custom 2.5D scale diagrams, dark mode, and print-ready offline PDFs (`v12.0.0`–`v18.0.0`):

| Deliverable | File Link | What It Covers |
| :--- | :--- | :--- |
| **Interactive 6-Module Course** | [course/course.html](course/course.html) | Self-paced interactive course explaining tokens, conversation memory, mixed-chip math splitting, and private data locks with a `Plain words ↔ Technical codes` switch. |
| **18-Slide Conference Keynote** | [course/Conference-Keynote-Slide-Deck.html](course/Conference-Keynote-Slide-Deck.html) | Full 18-slide browser presentation with speaker notes and custom 2.5D hardware and financing diagrams. |
| **12-Slide System Architecture Deck** | [course/System-Architecture-and-Design-Deck.html](course/System-Architecture-and-Design-Deck.html) | 12-slide plain-English visual guide to the 6-step request lifecycle, 7 core design patterns, trade-offs, and failure recovery. |
| **8-Chapter 5-Whys Whitepaper** | [course/First-Principles-AI-Inference-Whitepaper.html](course/First-Principles-AI-Inference-Whitepaper.html) | First-principles technical paper tracing AI serving costs, chip memory limits, and private-rack economics down to root causes across 8 chapters. |
| **Eastlink Capital 10-Slide Pitch Deck** | [evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html](evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html) | Investor presentation covering market structure, mixed-chip cost math, privacy locks, and deployment roadmap. |
| **Eastlink Capital Executive One-Pager** | [evidence/Eastlink-Capital-Executive-One-Pager.html](evidence/Eastlink-Capital-Executive-One-Pager.html) | Single-page executive summary of architecture, verified local software tests, modeled hardware economics, and next lab gates. |
| **Print-Ready Offline PDFs** | [evidence/pdfs/](evidence/pdfs/) | Self-contained offline PDF exports of the 18-Slide Keynote, 8-Chapter Whitepaper, 12-Slide System Architecture Deck, Eastlink Pitch Deck, Eastlink One-Pager, and Enterprise Security & Compliance Brief. |

---

## Connected Companion Repositories

| Function | Connected Repository | What It Supplies Live |
| :--- | :--- | :--- |
| **Memory & Speed Ceiling Math** | `inferlens-bench` (`inferlens_bench.kv_model`) | Calculates conversation-memory (KV cache) sizes, memory waste, and theoretical speed limits (**roofline**) comparing an 8-chip NVIDIA H100 server against a split mixed-chip setup. |
| **Privacy & Spillover Control** | `llm-router-xray` (`router_core.cluster_spillover`) | Decides when public (`global`) requests can spill over to another server during heavy load, while enforcing a hard `NEVER_SPILL_OFF_PREM` lock for private (`air_gapped`) workloads. |
| **Pre-Silicon Hardware Ledger** | `ai-hardware-analysis` (*Sense-to-Silicon*) | Reads `master_10k_ledger.json` (**52 test packs / 18,201 signed runs**, `R3_SPICE_GATE` pre-manufacturing circuit checks). |
| **Cross-Project Registry** | `deep-tech-meta-hub` (`:8300`) | Publishes `GET /api/federation` (`ADVISORY_SHADOW_ONLY`, `measured_verified: false`) and `GET /openapi.json`. |

---

## 60-Second Community Quickstart & One-Click Cloud Deploy

Install the package locally, run a dry-run check, or launch the control server in containers and hosted clouds on port `8765`:

```bash
# 1. Install in editable mode
pip install -e .

# 2. Run the 60-second dry-run walkthrough (no external GPUs required)
python quickstart.py --dry-run

# 3. Start the full local stack (control server + Prometheus) with Docker Compose
docker compose -f deploy/docker-compose.yml up

# 4. Run multi-worker production ASGI locally
uvicorn asgi_app:app --workers 4
```

- **Fly.io (`fly.toml`):** Run `fly launch` from the repository root to build `deploy/Dockerfile`, attach a persistent `/data` disk for SQLite state (`NORTH_STAR_STATE_DB=/data/north_star_state.sqlite`), and enable `/api/health` checks on port `8765`.
- **Render Blueprint (`render.yaml`):** Connect this repository in the Render Dashboard (**New -> Blueprint**) to deploy the Docker web service with a persistent `/data` disk, `/api/health` checks, and `PORT=8765` (set `NORTH_STAR_REQUIRE_AUTH=true` with `NORTH_STAR_API_KEYS` for private enterprise deployments).
- **Production TLS Reverse Proxy (`deploy/nginx-tls.conf`):** Terminates TLS 1.3 + HTTP/2 in front of port `8765` with strict security headers, `/api/health` probing, and unbuffered SSE streaming (`proxy_buffering off`).

---

## Quick Start & Files

### 1. Run Locally

```powershell
# 1. Run the full built-in verification check (all calculators, rules, and local HTTP speed test)
python north_star_cli.py verify-all

# 2. Run the 6-part live terminal walkthrough
python demo_showcase.py

# 3. Run the automated test suite
python -m pytest -v

# 4. Start all 3 web screens, the OpenAI-compatible gateway, Prometheus /metrics, and the 23-tool MCP server
python server.py
```

### 2. Zero-Dependency Client Libraries

- **Python Client (`north_star_sdk.py`):** Uses only built-in Python 3.12 modules (`NorthStarClient`) to call `/v1/chat/completions` (standard JSON and live streaming), `/api/health`, `/api/telemetry`, `/metrics`, kernel checks, SPV/rack/rollout/chaos simulations, and the tool server.
- **Node.js Client (`sdk/north_star_client.mjs`):** Uses only built-in Node.js 18+ `fetch` (`NorthStarClient`) with case-insensitive header lookup for the OpenAI gateway and control endpoints.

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

### 3. Enterprise Deployment & Monitoring Files (`deploy/`)

| Deployment Package | File Path | What It Contains (Plain English) |
| :--- | :--- | :--- |
| **Local Containers** | `deploy/docker-compose.yml` | Runs the full multi-service stack locally in isolated containers with saved disk storage and health checks. |
| **Kubernetes Chart** | `deploy/helm/inference-north-star/` | Production server cluster templates including automatic scaling (`hpa.yaml`) and strict network isolation (`networkpolicy.yaml`) for private deployments. |
| **Private Cloud Templates** | `deploy/terraform/` | Infrastructure-as-code templates (`main.tf`, `variables.tf`, `outputs.tf`) creating a private network, encryption keys, and firewall rules with zero public outbound internet access (`0.0.0.0/0` blocked). |
| **Monitoring & Alerts** | `deploy/monitoring/` | Ready-to-import Grafana dashboard (`grafana-dashboard.json`) and Prometheus alert rules (`prometheus-alerts.yaml`) for tracking wait times, error rates, and budgets. |
| **Generated Deploy Pack** | `POST /api/deploy-pack` | Generates and validates deployment files (`deploy/Dockerfile`, `deploy/k8s-deployment.yaml`, `deploy/prometheus-scrape.yaml`, and routing policy JSON). |

### 4. Web Endpoints & Tool Surface (`:8765` · 33+ OpenAPI Paths · 23 MCP Tools)

| Group | Endpoints |
| :--- | :--- |
| **Web Screens & Specs** | `GET /`, `GET /ops.html`, `GET /api-docs.html`, `GET /openapi.json`, `GET /api/federation`, `GET /metrics` |
| **Health, Security & Hardware** | `GET /api/health`, `GET /api/audit-verify`, `GET /api/compliance-audit`, `GET /api/hardware-probe`, `GET /api/upstreams`, `GET/POST /api/signoffs` |
| **OpenAI Gateway & Batch Queue** | `POST /v1/chat/completions` (`model: "auto"`, `stream: true` SSE, `HTTP 429` budget cap), Offline `/v1/batches` (`batch_queue.py`) |
| **Routing, Memory & Precision** | `POST /api/simulate`, `POST /api/compile`, `POST /api/fleet-route`, `POST /api/prefix-route`, `POST /api/kv-tier`, `POST /api/precision-plan` |
| **Testing, Speed & Rollout** | `POST /api/canary`, `POST /api/chaos`, `POST /api/slo-heal`, `POST /api/load-bench` (`live_bench_runner.py` measuring local Time-to-First-Token TTFT and Inter-Token Latency ITL), `POST /api/eval-harness`, `POST /api/shadow-audit`, `POST /api/bringup-gate` |
| **Finance, Power & Packaging** | `GET /api/presets`, `GET /api/telemetry`, `POST /api/replay`, `POST /api/spv`, `POST /api/rack`, `POST /api/pilot-kit`, `POST /api/deploy-pack` |
| **Automated Tool Server (MCP)** | `POST /mcp` (JSON-RPC 2.0 over HTTP) & `python mcp_server.py` (standard input/output) exposing **23 live tools** |

---

See [docs/ENTERPRISE-VISION-AND-PLAN.md](docs/ENTERPRISE-VISION-AND-PLAN.md) for the executive and technical enterprise vision and 3-stage expansion plan, [AGENTS.md](AGENTS.md) for the AI-agent and engineer operating guide, [llms.txt](llms.txt) for the machine-readable repository index, [docs/REPO-MAP.md](docs/REPO-MAP.md) for the plain-English module map, [docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md](docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md) for the technical architecture and design-pattern deep dive, [CHANGELOG.md](CHANGELOG.md) for the complete release history from `v1.0.0` through `v11.0.0` (core control server, offline batch queue, and signed webhooks), `v12.0.0` through `v18.0.0` (course, whitepaper, keynote, custom 2.5D scale models, and offline PDFs), and `v19.0.0` through `v25.0.0` (enterprise scale, SSO, agent-ready repo organization, and enterprise vision), [NORTH_STAR_CHARTER.md](NORTH_STAR_CHARTER.md) for the 3-phase business and technical charter, and [docs/SOTA-Research-and-Startups-Landscape-2026.md](docs/SOTA-Research-and-Startups-Landscape-2026.md) for the full 2026 research and startup landscape.
