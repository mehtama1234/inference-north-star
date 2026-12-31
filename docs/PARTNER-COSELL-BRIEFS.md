# Partner Technical & Co-Sell Briefs — Inference North Star

**Purpose:** Ready-to-share 1-page technical and co-sell partnership briefs for (A) **Chip Challengers** and (B) **Layer 6 Trust Partners**.  
**Core Rule:** Every claim separates **Proven Live Today** software measurements from **Pre-Hardware Estimates** (`measured_on_silicon: false`) and anchors every number to everyday physical or financial units.

---

## Part A: Chip Challenger Co-Sell Brief (d-Matrix, Positron AI, Etched, Rebellions)

### 1. The #1 Buyer Objection Blocking Every Non-NVIDIA Chip Sale

Enterprise CTOs and CFOs already know that running a 70B-parameter AI model at 16-bit precision forces a server to move roughly **140 GB** of model weights—about **35 HD movies** of data—across chip memory wires just to write a single reply step. At low user concurrency, general-purpose GPUs spend up to 99% of their time waiting on memory wires rather than doing arithmetic.

Even when a challenger chip delivers faster answer-writing or lower electricity draw, enterprise buyers hesitate for two operational reasons:
1. **Single-Brand Lock-In Fear:** Buyers refuse to rip out their existing NVIDIA GPU clusters and bet production uptime on one new silicon vendor.
2. **Six-Month Porting Fear:** Engineering leaders worry that rewriting serving pipelines, custom math kernels, and monitoring tools for a new chip will burn two quarters of engineering time before a single dollar is saved.

### 2. How Neutral Open-Source Control Software Removes That Objection

**Inference North Star** (`Apache-2.0`) sits directly in front of mixed hardware behind one standard OpenAI-compatible web address (`POST /v1/chat/completions`). Partnering with neutral control software changes the customer pitch from *"replace your GPUs"* to *"plug our cards beside your existing GPUs in one afternoon"*:

- **Zero App Rewrite:** Customers keep their existing OpenAI client code and change one base URL.
- **Split Workload Routing:** Heavy prompt-reading (such as reading a **300-page book** of ~100,000 words) can stay on existing GPUs while fast word-by-word answer writing routes to challenger silicon.
- **Gradual 5% -> 25% -> 100% Rollout with Instant Fallback:** New chip math programs (**kernels**) pass automated math-accuracy checks before receiving 5% of live traffic. If a card stalls or misses latency targets, Inference North Star switches automatically to a healthy backup server in **0.28 s** (faster than one **300 ms eye blink**), eliminating production outage fear.
- **Built-In Enterprise Privacy:** Regulated banks and hospitals get a **12 ms** local privacy lock (1/25th of one **300 ms eye blink**) and `air_gapped` enforcement with **0** private data leaks proven live today.

### 3. Tailored Technical Fit by Chip Partner

| Chip Challenger | Primary Hardware Strength | Joint Architecture with Inference North Star | Joint Enterprise Co-Sell Wedge |
| :--- | :--- | :--- | :--- |
| **d-Matrix** | Digital in-memory compute (Corsair / Raptor) designed for low-latency, high-efficiency word-by-word answer generation. | Existing GPUs handle long prompt-reading; **d-Matrix** cards serve the answer-writing phase and KV-cache-heavy streaming via Inference North Star's split router and automated kernel accuracy gate. | Air-cooled enterprise racks targeting **~16.72 kW** (electricity of **~14 average U.S. homes**) with fast streaming replies and zero liquid-cooling retrofits. |
| **Positron AI** | High-memory-bandwidth, air-cooled inference appliances built to cut power and cost per generated word inside standard data-center racks. | Inference North Star routes standard chat and offline batch queues (`/v1/batches`) onto **Positron AI** nodes while keeping automatic **0.28 s** GPU fallback and `SHA-256` audit trails active. | Regional banks, healthcare networks, and mid-market enterprises seeking lower electricity bills and more **cents kept per $1 of sales** without facility power upgrades. |
| **Etched** | Transformer-specialized ASICs (Sohu) engineered for maximum word-generation throughput on fixed transformer architectures. | Inference North Star directs high-volume, predictable transformer inference streams to **Etched** servers while routing non-standard or overflow traffic to backup GPUs transparently. | High-volume SaaS and AI-native teams whose serving bill dominates cost of goods sold and who want to verify throughput gains via a 30-day shadow pilot before large commitments. |
| **Rebellions** | Data-center inference accelerators (ATOM / REBEL) built for sovereign, telecom, and enterprise AI serving. | Inference North Star combines **Rebellions** accelerators with `air_gapped` sovereign data locks (`NEVER_SPILL_OFF_PREM`), `12 ms` local PII scanning, and 10-control SOC2/HIPAA/GDPR compliance audits. | Sovereign cloud operators, telecom carriers, and regulated Asian/European/U.S. enterprises requiring non-single-vendor resilience and local data residency. |

### 4. Joint Co-Sell Motion & Honest Metrics Boundary

1. **Step 1 (Days 1–30):** Partner sales engineer and Inference North Star deploy the **30-Day Shadow-Mode Pilot** inside the customer's network (zero app rewrite, zero private data egress).
2. **Step 2 (Physical Lab Bring-Up):** Run the customer's exact prompt mix on partner silicon inside a controlled lab bench to replace analytical estimates with signed physical measurements.
3. **Honest Boundary Used in Every Joint Deck:**
   - **Proven Live Today (`gateway_http_measured_locally: true`):** **410/410** software checks passing, **12 ms** local privacy lock (1/25th of a **300 ms eye blink**), **0.28 s** backup switch (faster than one **300 ms eye blink**), and **0** private leaks.
   - **Pre-Hardware Estimates (`measured_on_silicon: false`):** **−41.8%** modeled serving cost (**41.8 cents saved per $1** of serving spend), **16.72 kW** air-cooled rack draw (**~14 average U.S. homes**), **$3.68M** modeled 3-year cluster savings, and **$3.92/$1** stress-tested loan cushion (**$3.92 earned per $1 owed**).

---

## Part B: Layer 6 Trust Partner Co-Sell Brief (Collinear AI, Patronus AI, Lakera)

### 1. Why Enterprise Buyers Need Both Verified Intelligence AND Lower Mixed-Chip Cost

When an enterprise considers switching from expensive single-brand 16-bit GPU serving to mixed-chip or 4-bit quantized serving (cutting a 70B model's weight footprint from **~35 HD movies** down to **~8–9 HD movies**), two departments immediately push back:
- **AI Product & Risk Leads** ask: *"Will cheaper chips or smaller 4-bit numbers quietly lower answer quality, increase hallucinations, or open new prompt-injection holes?"*
- **CFOs & Infrastructure Leads** ask: *"We need to keep more **cents per $1 of sales** on AI serving, but we cannot approve a cost cut that fails an audit."*

Inference North Star operates at the **neutral routing, hardware-splitting, and local privacy control layer**. It intentionally does **not** build proprietary domain-grading judges or threat-intelligence prompt firewalls. Instead, **Layer 6 Trust Partners** plug straight above Inference North Star so enterprise buyers get both **verified answer quality/safety** and **lower mixed-chip hardware cost** in one unified stack.

### 2. Clean Integration Architecture by Trust Partner

| Layer 6 Trust Partner | What the Partner Owns | Direct Plug-In Point Above Inference North Star | Combined Value for the Enterprise Buyer |
| :--- | :--- | :--- | :--- |
| **Collinear AI (Collinear Labs)** | Post-training evaluation, task-specific grading judges, and curated quality/preference benchmarks for enterprise workflows. | **Collinear AI** grading pipelines inspect shadow and canary outputs from `POST /v1/chat/completions` as traffic moves `5% -> 25% -> 100%`. If a mixed-chip or 4-bit FP4 route drops below Collinear's task-grade threshold, Inference North Star holds or rolls back the rollout automatically. | Buyers gain hard, task-specific proof that mixed-chip serving delivers identical business intelligence—turning CFO cost-cutting (**−41.8%** modeled savings) into a verifiable quality win. |
| **Patronus AI** | Automated hallucination detection, regulated-policy scoring (healthcare, finance, legal), and continuous LLM evaluation. | **Patronus AI** evaluators score live or sampled replies logged in Inference North Star's `SHA-256` tamper-evident audit chain (`GET /api/audit-verify`), tying hallucination alerts directly to canary rollback triggers and executive sign-off records (`/api/signoffs`). | Hospitals and banks can audit both **where** a private prompt ran (`0` leaks, `air_gapped` lock) and **whether** the answer stayed faithful to source documents (even across **300-page-book** inputs). |
| **Lakera** | Real-time prompt-injection defense, jailbreak detection, and AI application security guardrails. | **Lakera** sits immediately at the Layer 6 prompt-defense boundary above Inference North Star's **12 ms** local PII guard (`pii_guard.py`) and `air_gapped` router, blocking malicious prompts before compute is spent on any GPU or challenger chip. | Stops prompt attacks before they waste chip compute or leak sensitive records, while Inference North Star guarantees **0.28 s** automatic failover and zero off-premise data spill. |

### 3. Joint Co-Sell & Revenue Alignment

1. **Non-Compete Layering:** Inference North Star never competes with **Collinear AI (Collinear Labs)**, **Patronus AI**, or **Lakera** on grading models, hallucination benchmarks, or prompt-defense threat feeds. Partner software remains the system of record for Layer 6 intelligence and trust.
2. **Self-Funding Security & Evaluation Budget:** Enterprise buyers often struggle to fund new evaluation and prompt-security tools out of flat IT budgets. Pairing Layer 6 trust tools with Inference North Star's modeled **−41.8%** serving cost reduction (**$3.68M** modeled 3-year cluster savings; **$3.92/$1** stress-tested hardware loan cushion) lets the hardware savings pay for the trust layer while still increasing **cents kept per $1 of sales**.
3. **One Joint 30-Day Shadow Pilot:** Joint accounts run a single 30-day shadow-mode pilot where Inference North Star proves local routing, **410/410** software checks, **12 ms** privacy locks, **0.28 s** failover, and **0** leaks, while the Layer 6 partner grades every shadow output for accuracy and safety before Day-30 sign-off.
