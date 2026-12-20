# Inference North Star (`inference-north-star`)

**Autonomous Heterogeneous AI Inference Fabric** — uniting Attention-FFN Disaggregation (d-Matrix), 28-hour AI-Synthesized Roofline Kernels (OpenAI + Etched), Autonomous Sovereign vLLM Routing (Inferact), GPU-SPV Private Credit Underwriting, Rack Thermal/Power Physics, Canary Rollouts, Chaos Failover, OpenAI SSE Streaming, Prometheus `/metrics`, and a 12-Tool Native MCP JSON-RPC 2.0 Server.

> **Epistemic Honesty Boundary:** `gateway_http_measured_locally: true`, `measured_on_silicon: false`. HTTP concurrency, SSE framing, and Prometheus reconciliation are measured live on localhost; underlying silicon FLOPs, SPV amortization, and Sense-to-Silicon `R3_SPICE_GATE` runs remain pre-silicon / analytical proofs requiring 4 specialist sign-offs prior to physical rack deployment.

---

## Connected Sibling Repositories

| Layer | Connected Repository | Live Integration |
| :--- | :--- | :--- |
| **KV-Cache & Roofline Math** | `inferlens-bench` (`inferlens_bench.kv_model`) | Live MLA/GQA KV budgets, PagedAttention waste, and Monolithic 8× H100 vs. AFD roofline ceilings |
| **Sovereign Spillover Control** | `llm-router-xray` (`router_core.cluster_spillover`) | Live HBM/TTFT spillover for `global` traffic + hard `NEVER_SPILL_OFF_PREM` lock for `air_gapped` |
| **Pre-Silicon Hardware Ledger** | `ai-hardware-analysis` (*Sense-to-Silicon*) | Reads real `master_10k_ledger.json` (**52 packs / 18,201 signed runs**, `R3_SPICE_GATE`) |
| **Federation Contract** | `deep-tech-meta-hub` (`:8300`) | Exposes `GET /api/federation` (`ADVISORY_SHADOW_ONLY`, `measured_verified: false`) & `GET /openapi.json` |

---

## Live Endpoints (`python server.py` on `:8765` · 17 Paths · 12 MCP Tools)

| Method & Path | Purpose |
| :--- | :--- |
| `GET /` | 4-Step Interactive Visual Explainer & Stress-Test Console (`Plain words ↔ Technical codes`, Dark Mode, Print) |
| `GET /api/health` | Live cross-repo connectivity & Sense-to-Silicon ledger summary |
| `GET /api/presets` | Lists all 4 mixed-silicon presets (`gpt-oss-120b`, `kimi-k3-mla`, `gpt-oss-20b`, `s2s-32b-chiplet`) |
| `GET /api/telemetry` | Live multi-tenant FinOps ledger & Online Thompson-Sampling silicon bandit posteriors |
| `GET /api/federation` | Deep-Tech Meta-Hub (`:8300`) federation descriptor |
| `GET /openapi.json` | Full OpenAPI 3.1.0 specification |
| `GET /metrics` | Prometheus exposition format metrics (`north_star_requests_total`, `north_star_bandit_ewma_tok_s`, etc.) |
| `POST /api/simulate` | Live AFD vs. 8× H100 roofline & spillover simulation with failure modes (`kv`, `bus`, `drift`) |
| `POST /api/compile` | AFD layer partitioner + real FP32-vs-FP8 numerical verification + SHA-256 receipt |
| `POST /api/replay` | 24-tick autonomous traffic replay & Eastlink CapEx underwriting + SHA-256 diligence dossier |
| `POST /api/spv` | 32-node Senior Secured GPU-SPV Private Credit underwriting + -50% API price stress test |
| `POST /api/rack` | 4-node rack power (16.72 kW air-cooled vs. 28.8 kW liquid), PUE OPEX, Tokens/Watt & 38°C stress |
| `POST /api/canary` | Staged `5% → 25% → 100%` shadow/canary kernel promotion (auto-aborts at `5%` on drift) |
| `POST /api/chaos` | Hardware fault drills (`sram_card_drop`, `h100_ecc_fault`, `interconnect_partition`) with 0 air-gapped leaks |
| `POST /api/deploy-pack` | Generates & validates `deploy/` (`Dockerfile`, `k8s-deployment.yaml`, `prometheus-scrape.yaml`, `fabric-policy.json`) |
| `POST /api/load-bench` | Runs live concurrent multi-threaded HTTP load benchmark & Prometheus counter reconciliation |
| `POST /v1/chat/completions` | OpenAI-compatible disaggregated gateway (`model: "auto"`, `stream: true` SSE, `HTTP 429` budget cap) |
| `POST /mcp` | Native MCP JSON-RPC 2.0 server exposing **12 live tools** (also supports `python mcp_server.py` stdio) |

---

## Quickstart

```powershell
# 1. One-command master verification (seals all engines, 7+ invariants & live HTTP load bench)
python north_star_cli.py verify-all

# 2. Generate printable Eastlink Capital Executive One-Pager
python export_executive_brief.py

# 3. Run full end-to-end test suite (44 tests)
python -m pytest -v

# 4. Launch live console, OpenAI SSE gateway, Prometheus /metrics, and 12-tool MCP server
python server.py
```
