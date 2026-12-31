# Volume 5B: Self-Tuning Multi-Chip Routers, Privacy Locks & Circuit-Breaker Failover

**Series:** Sense-to-Silicon Research Monographs — Volume 5 (Chipmaker Buyouts & The Neutral Multi-Chip Control Layer)  
**Scope:** Autonomous inference control planes, online bandit routing, fail-closed data sovereignty, and sub-second hardware fault recovery (2024–2026)  
**Focus:** Inferact/vLLM autonomous tuning, combinatorial fleet complexity, Thompson-Sampling cost/latency routing, `pii_guard.py` + `air_gapped` locks, and 280 ms circuit-breaker failover

---

## In 15 Seconds (Zero Tech Background)

Human engineers can no longer manually tune batch sizes, memory splits, and routing rules across ten AI models and four competing chip brands whose workload patterns change every second. Modern neutral control planes replace static spreadsheets with self-tuning mathematical routers that shift requests to the fastest, cheapest verified chip in real time while locking regulated personal data strictly inside private servers.

---

## 1. What Problem Is Being Solved

Once an enterprise adopts a vendor-neutral multi-chip fleet (Volume 5A), it immediately collides with an operational wall: **manual inference tuning collapses at scale**. In early 2026, **Inferact** raised a **\$150 million seed round at an \$800 million valuation** around the **vLLM Autonomous Inference System** precisely because hand-tuning serving flags across rapidly evolving models and silicon has become unmanageable for human engineering teams.

### The Combinatorial Configuration Explosion

Consider a typical mid-to-large enterprise running **10+ production AI models** across **4+ distinct chip brands** (for example, NVIDIA H100/B200, AMD MI325X/MI355X, d-Matrix Corsair SRAM cards, and Etched Sohu ASICs). Every incoming request sits inside a six-dimensional configuration space:

| Control Dimension | Typical Production Choices | Dynamic Variability |
| --- | --- | --- |
| **Model Roster** | 10+ models (8B, 32B, 70B, 120B, MoE reasoning, vision-language) | New open-weight checkpoints release every 4–8 weeks |
| **Silicon Pools** | 4+ chip families (HBM GPUs, AFD SRAM cards, transformer ASICs, cloud APIs) | Spot pricing, thermal throttling, and node health shift continuously |
| **Batch Size & Queueing** | Continuous batch sizes from 1 to 256 concurrent requests | Varies 10× between morning peak, batch nights, and bursty agent loops |
| **Parallelism Topology** | Tensor (TP), Layer-Stage (PP), Expert (EP), Prefill/Decode or Attention/FFN split | Optimal split changes with prompt length (500 tokens vs. 128k tokens) |
| **Numerical Precision** | BF16, FP8, INT4, MXFP4 + FP8 KV-cache quantization | Accuracy-sensitive coding/legal prompts require stricter precision than chat |
| **Residency & Privacy Tier** | `global` (cloud spillover permitted) vs. `air_gapped` (strict on-premises lock) | Determined dynamically per prompt payload before routing |

Multiplying these axes yields **over 100,000 live operating states**. Static YAML configuration files written by engineers during quarterly load tests decay within days, leaving 35%–60% of cluster capacity stranded or violating p99 latency targets during burst load.

### Three Core Mechanisms of a Neutral Self-Tuning Control Plane

To operate mixed fleets autonomously without leaking data or dropping sessions, production control planes (exemplified by **Inference North Star**) enforce three deterministic runtime loops:

1. **Thompson-Sampling Live Cost/Latency Routing (`telemetry_bandit.py`):**
   - Each verified silicon pool is modeled as an arm in an online **Thompson-Sampling contextual bandit** maintaining Beta posterior parameters ($\alpha, \beta$) alongside exponentially weighted moving averages (EWMA) for live **tokens/second** and **USD per 1M tokens**.
   - On every `"model": "auto"` request, the router samples from each pool's posterior reward distribution, naturally directing the majority of load to the highest-reward verified silicon pool while continuously probing alternate pools to detect price drops, queue relief, or new hardware speedups.
   - Hard per-tenant FinOps dollar caps (`TenantBudgetExceededError`) halt runaway agent loops before monthly cloud or cluster budgets are breached.
2. **Fail-Closed Pre-Socket Privacy Locks (`pii_guard.py` + `air_gapped`):**
   - Before any routing decision executes or any external TCP/TLS socket opens, a zero-dependency deterministic scanner inspects the prompt payload for regulated entities: **Social Security Numbers (SSN)**, **Luhn-validated credit card numbers**, **clinical Medical Record Numbers (MRN)**, **email addresses**, **international/NANP phone numbers**, and **cloud API keys** (`sk-`, `AKIA`).
   - Detecting any regulated entity automatically escalates the request's sovereignty tier to **`air_gapped`**, stripping all public cloud endpoints from the candidate pool. If an on-premises network partition occurs, `air_gapped` requests **fail closed with HTTP 503** rather than ever spilling regulated data off-premises.
3. **Circuit-Breaker 280 ms Fault Failover (`chaos_failover.py`):**
   - Mixed-silicon racks experience real hardware faults: single SRAM card drops, HBM ECC memory errors, and PCIe interconnect partitions.
   - When 1 of 24 Corsair SRAM decode cards drops (`sram_card_drop`), the control plane trips the card's circuit breaker and re-shards Mixture-of-Experts weights across the **23 surviving cards in 280 ms MTTR**, preserving 95.8% throughput and **zero `air_gapped` leaks**.
   - When 1 of 2 H100 Attention GPUs suffers an ECC fault (`h100_ecc_fault`), HBM KV capacity halves; within **490 ms MTTR**, global non-sensitive load spills over to cloud endpoints while `air_gapped` sessions remain strictly pinned to the surviving on-premises H100.

### Worked Runtime Trace: One Enterprise Request Through the Neutral Control Layer

Trace a single `/v1/chat/completions` request carrying `"model": "auto"` and a customer support prompt containing an unflagged clinical Medical Record Number (`MRN-8492014`):

1. **Step 1 — Pre-Socket Privacy Inspection (<0.4 ms on local CPU):**
   - `pii_guard.py` executes compiled regular expressions and Luhn checksum validation before any DNS lookup or TCP/TLS socket opens.
   - It flags `ENTITY_MRN`, records a SHA-256 audit hash (never logging raw PHI), and escalates `sovereignty_tier` from `global` to `air_gapped`.
   - All external public cloud arms are stripped from the eligible routing set immediately.
2. **Step 2 — FinOps Cap Enforcement (<0.1 ms in memory):**
   - `telemetry_bandit.py` verifies `tenant.total_cost_usd < tenant.budget_cap_usd`. If exceeded, it raises `TenantBudgetExceededError` (HTTP 402/429) immediately without burning GPU cycles.
3. **Step 3 — Thompson-Sampling Silicon Selection (<0.2 ms):**
   - Among remaining on-premises verified arms (for example, `afd-2xh100-24corsair` vs. `amd-mi355x-local` vs. `h200-local`), each arm draws a sample $\theta_i \sim \text{Beta}(\alpha_i, \beta_i)$ weighted by EWMA throughput (`ewma_tok_s`) and marginal cost (`ewma_cost_per_1m`).
   - The arm with the highest sampled utility receives the request. Upon completion, if measured p99 TTFT and decode speed satisfy the SLA, $\alpha_i$ increments proportionally to normalized reward; otherwise $\beta_i$ increments, shifting subsequent requests away from degraded silicon.
4. **Step 4 — Hardware Fault Circuit-Breaker Behavior (`chaos_failover.py`):**

| Injected Hardware Fault | Immediate Physical Impact | Automated Circuit-Breaker Action | Measured MTTR | Global Request Outcome | `air_gapped` Request Outcome | Regulated Leaks |
| --- | --- | --- | --- | --- | --- | --- |
| **`sram_card_drop`** | 1 of 24 Corsair SRAM cards drops offline | Re-shard MoE experts across 23 surviving cards | **280 ms** | Served locally (95.8% speed) | Served locally (95.8% speed) | **0** |
| **`h100_ecc_fault`** | 1 of 2 H100 Attention GPUs faults; HBM KV utilization hits 96.5% | Trip faulted GPU; activate cloud spillover for clean load only | **490 ms** | Spills over to cloud endpoints | Pinned strictly to surviving local H100 | **0** |
| **`interconnect_partition`** | PCIe link isolates local mixed-silicon rack | Open rack circuit breaker; emit SHA-256 incident receipt | **<300 ms** | Fails over cleanly to cloud | **Fails closed (HTTP 503)** | **0** |

### Pre-Socket PII/PHI Entity Detection Matrix (`pii_guard.py`)

| Regulated Entity Class | Detection Mechanism (Zero External Dependencies) | Compliance Scope | Automatic Action |
| --- | --- | --- | --- |
| **`SSN`** | Strict `###-##-####` pattern with boundary guards | US PII / GLBA / State Breach Laws | Escalate to `air_gapped`; optional SHA-256 redaction |
| **`CREDIT_CARD`** | 13–19 digit candidate match + deterministic **Luhn checksum** | PCI-DSS Cardholder Data | Escalate to `air_gapped`; block all external sockets |
| **`MRN`** | Case-insensitive clinical `MRN` prefix + 6–10 digit identifier | HIPAA Protected Health Info (PHI) | Escalate to `air_gapped`; pin to local private racks |
| **`EMAIL`** | RFC-aligned local-part and domain-label regex | GDPR Personal Data | Escalate to `air_gapped` under regulated tenant policy |
| **`PHONE`** | US/NANP and international `+<country>` phone patterns | GDPR / CCPA Contact PII | Escalate to `air_gapped` under regulated tenant policy |
| **`API_KEY`** | High-entropy secret prefixes (`sk-...`, `AKIA...`) | Enterprise Secret Hygiene | Escalate to `air_gapped`; prevent credential leakage |

### Bounded Bandit Reward Formula & Safety Invariants

To prevent unconstrained exploration from violating production SLAs, the Thompson-Sampling router computes a normalized per-request reward $r \in [0, 1]$ combining throughput efficiency and unit cost:

$$r_i = w_{\text{speed}} \cdot \min\!\left(1,\; \frac{\text{tok/s}_i}{\text{SLA}_{\text{tok/s}}}\right) + w_{\text{cost}} \cdot \max\!\left(0,\; 1 - \frac{\text{cost}_i}{\text{cost}_{\max}}\right)$$

Subject to three non-negotiable runtime invariants:
1. **Qualification Gate:** Unverified silicon pools or quantization profiles are excluded from sampling until passing deterministic accuracy and latency gates.
2. **Sovereignty Filter Before Sampling:** Any request escalated to `air_gapped` filters the arm set strictly to private on-premises pools *before* drawing $\theta_i \sim \text{Beta}(\alpha_i, \beta_i)$.
3. **Hard Budget Ceiling:** Per-tenant dollar caps (`TenantBudgetExceededError`) evaluate atomically before dispatch so autonomous retries cannot overrun monthly FinOps limits.

---

## 2. Why It Is Physically & Economically Hard (Deep 5 Whys)

### Why 1: Why do static routing rules and human-tuned server flags fail across mixed-chip fleets?
Because AI serving bottlenecks shift continuously with input prompt length, output length, and KV-cache occupancy. A static rule sending all 70B requests to one GPU pool works at batch size 8 with 2k-token prompts, but collapses into 800 ms time-to-first-token (TTFT) stalls the moment ten users submit 32k-token documents that saturate HBM bandwidth and trigger KV-cache eviction.

### Why 2: Why can't a standard round-robin load balancer or static price table route across competing chip brands?
Because physical inference cost is **stateful**, not stateless. Two identical chips have radically different marginal costs depending on whether the system prompt's KV cache is already warm in local HBM (prefix-cache hit) and whether the current batch is below or above the chip's arithmetic balance point. Routing purely by list price per hour ignores live queue depth, prefix locality, and thermal throttling, often raising both latency and total spend.

### Why 3: Why does unconstrained online learning (naive bandit routing) risk breaking enterprise SLAs?
Standard reinforcement learning and multi-armed bandits explore suboptimal arms to reduce uncertainty. In enterprise AI serving, blindly sending 10% of production requests to an overloaded cluster or an unverified FP4 quantization profile causes immediate p99 latency violations or silent accuracy regressions. Production bandits must operate strictly inside **qualification-gated, SLA-bounded safety envelopes** with automatic rollback triggers.

### Why 4: Why do "best-effort" cloud privacy agreements fail GDPR, HIPAA, and banking audits?
Regulated enterprises cannot rely on engineers remembering to tag every microservice call as confidential, nor can they tolerate "fail-open" fallback policies that reroute bursts to public cloud APIs when local GPUs fill up. Under GDPR Article 44 and HIPAA Security Rules, a single unencrypted clinical MRN or customer SSN transmitted across an unauthorized external socket constitutes a reportable data breach. Privacy enforcement must therefore be **deterministic, content-aware, and fail-closed before socket creation**.

### Why 5: Why is sub-second failover across mixed AI silicon harder than traditional web-server failover?
Stateless web servers hold kilobytes of request state and can reroute in under 10 milliseconds. AI inference nodes hold **tens to hundreds of gigabytes of model weights and active KV caches** partitioned across HBM and SRAM. Recovering from a dropped SRAM card or GPU ECC fault within 280–490 ms requires pre-staged standby shards, continuous health telemetry, instant circuit-breaker isolation, and policy-aware spillover logic that separates `global` from `air_gapped` sessions without dropping active streams.

---

## 3. State of the Art (2024–2026 Research & Industry)

| System / Project | Primary Innovation (2024–2026) | Hardware Scope | Autonomous Tuning & Privacy Posture |
| --- | --- | --- | --- |
| **Inferact (vLLM Autonomous Inference System)** | \$150M seed (\$800M valuation); automates batching, parallelism, and kernel selection inside vLLM | Multi-GPU (NVIDIA, AMD, accelerators via vLLM plugins) | Strong engine-level self-tuning; pairs with fleet-level privacy & FinOps routers |
| **SGLang (LMSYS)** | RadixAttention automatic KV-cache prefix tree reuse and cache-aware request routing | Multi-GPU clusters | Maximizes prefix-cache hit rates; requires upper control plane for cross-vendor FinOps |
| **NVIDIA Dynamo** | Disaggregated Prefill/Decode planner with KV-aware routing and dynamic GPU worker scaling | NVIDIA Hopper / Blackwell / Rubin | Deep NVIDIA NVLink telemetry; structurally bound to NVIDIA silicon |
| **LiteLLM / RouteLLM / Martian** | Unified OpenAI-compatible proxy and prompt-difficulty routing between cheap/frontier models | Hosted cloud APIs & self-hosted endpoints | Cuts API spend 30%–60% via model tiering; limited physical hardware fault awareness |
| **OpenRouter** | Multi-provider inference marketplace routing across dozens of cloud hosts by live price/uptime | External hosted APIs | Transparent live provider comparison; cannot manage private air-gapped on-prem silicon |
| **Portkey (Palo Alto Networks)** | Enterprise AI gateway with fallback chains, semantic caching, and compliance guardrails | Multi-API & enterprise endpoints | Strong enterprise governance; now aligned with Palo Alto Networks security suite |
| **Inference North Star** | Neutral multi-chip control plane combining Thompson-Sampling bandit, `pii_guard.py`, and chaos failover | Mixed fleets (NVIDIA, AMD, d-Matrix, Etched, cloud) | Live cost/latency optimization, fail-closed `air_gapped` lock, 280 ms SRAM card failover |

---

## 4. Competing Approaches & Exact Trade-Offs Table

| Routing & Control Strategy | Core Mechanism | Measured Benefit | Operational Limit or Risk | Best Production Fit |
| --- | --- | --- | --- | --- |
| **Static Human Config (YAML + Round Robin)** | Fixed batch size, manual model-to-chip pinning | Simple initial setup; predictable static topology | 35%–60% stranded capacity; p99 latency spikes during prompt bursts | Small single-model labs with steady load |
| **Prompt-Difficulty Model Routing (RouteLLM / Martian)** | Classifier routes easy prompts to small models, hard prompts to large models | 30%–60% API cost reduction at comparable quality | Classifier misrouting can hurt edge-case accuracy; hardware-blind | SaaS products calling external hosted model APIs |
| **Prefix-Aware Engine Routing (SGLang / Dynamo)** | Hashes prompt prefixes to route users to nodes holding warm KV cache | 2×–5× lower time-to-first-token on long shared system prompts | Scoped to homogeneous engine clusters; vendor-bound in Dynamo | High-concurrency agent loops with long shared context |
| **Thompson-Sampling Multi-Chip Bandit** | Online Beta/EWMA posterior sampling across verified mixed-silicon pools | Automatically shifts load to cheapest SLA-compliant chip brand in real time | Requires strict SLA guardrails and warm-start priors to avoid cold exploration | Multi-vendor enterprise fleets optimizing cost/token |
| **Fail-Closed Pre-Socket Privacy + Circuit Breaker** | Deterministic PII/PHI scan escalating to `air_gapped` + 280 ms fault isolation | Zero off-prem regulated leaks; 95.8% throughput retained on SRAM card drop | Returns HTTP 503 during total local partition rather than leaking to cloud | Healthcare, finance, defense, and EU GDPR production AI |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Joint Prefix-Locality + Multi-Chip Bandit Optimization:** Combining KV-cache prefix affinity (which favors sticking to the *same* node) with Thompson-Sampling cost/latency exploration (which favors testing *alternate* cheaper chip pools) remains an active mathematical control problem—especially when migrating a 32k-token session across heterogeneous silicon requires transferring or recomputing KV state.
2. **Sub-Millisecond Semantic Privacy Verification Without False Positives:** Deterministic regex and checksum scanners (`pii_guard.py`) achieve microsecond latency and zero external dependencies, but cannot catch unstructured sensitive narratives (such as unformatted merger negotiations or clinical prose without an MRN). Running ultra-compact local 100M-parameter NER classifiers inline under a 3 ms latency budget is the next frontier.
3. **Cross-Vendor Confidential Attestation & Spot Marketplaces:** By 2027–2031, autonomous neutral routers will verify cryptographic hardware attestation quotes from remote spot clusters before dispatching encrypted workloads—enabling regulated enterprises to burst onto verified third-party NVIDIA, AMD, or ASIC capacity without sacrificing sovereignty.
4. **Formal Verification of Autonomous Control Loops:** As self-tuning systems (Inferact/vLLM, autonomous bandits) gain authority to adjust quantization, parallelism, and routing live, formal safety invariants—proving mathematically that an autonomous loop can never breach a tenant dollar cap, leak an `air_gapped` payload, or trigger cascading failover oscillation—will become mandatory audit artifacts.

---

## 6. Reference Glossary (Plain English)

- **Thompson Sampling (Contextual Bandit):** A mathematical decision algorithm that tracks each chip pool's measured speed and cost as a probability distribution, automatically sending most requests to the best-performing pool while reserving a small fraction to test whether another pool has become faster or cheaper.
- **EWMA (Exponentially Weighted Moving Average):** A running average that weights recent milliseconds of latency and token speed far more heavily than older measurements, allowing routers to react immediately to hardware slowdowns.
- **Fail-Closed Privacy Lock (`air_gapped`):** A strict security rule guaranteeing that if private on-premises servers are unreachable, regulated requests stop and return an error (HTTP 503) rather than ever falling back to a public cloud API.
- **Circuit Breaker:** An automated fault-isolation switch that detects a failing chip or card within milliseconds and stops sending new requests to it while remaining hardware absorbs the load.
- **MTTR (Mean Time To Recovery):** The average elapsed time (for example, 280 milliseconds for an SRAM card drop) between a hardware failure occurring and automated rerouting restoring normal service.

---

## 7. Practical Takeaways for Infrastructure & Finance Teams

1. **Replace Static Quarterly Tuning With Continuous Telemetry-Driven Routing:**
   - Deploy live per-pool tracking of tokens/second, p99 TTFT, and USD per 1M tokens, paired with hard per-tenant budget caps so autonomous agents cannot trigger surprise bills.
2. **Enforce Privacy Deterministically Before the Network Layer:**
   - Run pre-socket PII/PHI scanning (SSN, Luhn credit cards, MRNs, API keys) inside the local gateway so `air_gapped` escalation happens automatically regardless of application developer discipline.
3. **Run Scheduled Hardware Chaos Drills With Signed Audit Receipts:**
   - Continuously test single-card drops, GPU ECC faults, and interconnect partitions in staging and production to verify both sub-second MTTR (280–490 ms) and zero off-premises leaks under failure.
4. **Gate Online Bandit Exploration Behind Automated Qualification Suites:**
   - Require every new chip pool or quantized model checkpoint (FP8/MXFP4) to pass deterministic accuracy and p99 latency checks before entering the Thompson-Sampling candidate set.
5. **Expose Standardized FinOps & Reliability Telemetry to Finance and SRE Teams:**
   - Export per-tenant token spend, air-gapped escalation counts, bandit arm reward ratios, and failover MTTR via Prometheus (`/metrics`) so engineering and finance operate from one shared ledger.

---

## 8. Primary Sources & Citations

- **Inferact Seed Funding & vLLM Autonomous Inference System Disclosures (2026):** \$150M seed round at \$800M valuation automating serving configuration across heterogeneous models and hardware.
- **Ong et al., "RouteLLM: Learning to Route LLMs with Preference Data" (LMSYS / UC Berkeley, 2024):** Empirical cost/quality trade-offs for dynamic prompt routing across strong and weak models.
- **Zheng et al., "SGLang: Efficient Execution of Structured Language Model Programs" (NeurIPS 2024):** RadixAttention prefix-cache reuse and cache-aware routing.
- **NVIDIA Dynamo Technical Architecture (2025–2026):** Disaggregated serving planner and KV-cache-aware routing for NVIDIA clusters.
- **Inference North Star Source Modules (`telemetry_bandit.py`, `pii_guard.py`, `chaos_failover.py`, 2026):** Reference implementations of online Beta/EWMA Thompson-Sampling silicon routing, zero-dependency pre-socket PII/PHI `air_gapped` escalation, and deterministic 280 ms SRAM card / 490 ms H100 ECC failover drills.
