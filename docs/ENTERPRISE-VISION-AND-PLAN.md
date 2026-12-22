# Enterprise Vision & Technical Expansion Plan (`inference-north-star`)

> **Verification Boundary:** `gateway_http_measured_locally: true`, `measured_on_silicon: false`.
> Local HTTP routing, word-by-word Server-Sent Events (SSE) streaming, OpenID Connect (OIDC) / JSON Web Token (JWT) authentication, tamper-evident SHA-256 audit logging, SQLite write-ahead logging (WAL) state storage, and Prometheus metric counters are measured live on local hardware. Pre-silicon mixed-chip throughput, 16.72 kW rack thermal calculations, and Special Purpose Vehicle (SPV) loan models remain analytical projections until real hardware passes all five physical lab gates.

---

## 1. The Problem & Physical Reality

Running a trained AI language model to answer user questions (**inference**) over a network for many simultaneous users (**serving**) is constrained by four physical and commercial realities:

1. **The Copper Memory-Wire Bottleneck (295:1 Ratio):** On a standard NVIDIA H100 chip, the arithmetic circuits can perform roughly **295 math steps for every 1 byte** that travels across the copper wires from stacked side memory (High Bandwidth Memory, or **HBM**). Reading a user's prompt all at once (**prefill**) uses those math circuits heavily. Writing the reply one word-piece (**token**) at a time (**decode**) requires reading the entire set of stored model numbers (**model weights**) across the memory wires for every single word written.
2. **Over 99% Idle Math Circuits:** During single-user word-by-word writing, the chip performs roughly 1 math step per byte moved—leaving **over 99% of its arithmetic circuits sitting idle** while waiting on memory wires. Paying \$40,000 per chip for idle arithmetic circuits inflates direct serving cost (**Cost of Goods Sold**, or **COGS**).
3. **120 kW Liquid-Cooled Cabinet Heat:** Packing high-wattage general-purpose AI chips into dense cabinets pushes power draw to **120 kilowatts (120 kW)** per cabinet—roughly the continuous electrical load of 80 to 100 average homes compressed into one steel enclosure. Most existing enterprise colocation rooms are wired for **20 kW air-cooled** breakers and require multi-million-dollar liquid-cooling retrofits to host 120 kW cabinets.
4. **Chipmaker Software Buyouts:** Between 2024 and 2026, major chipmakers acquired nearly every independent AI compiler, scheduler, and serving runtime:
   - **NVIDIA** acquired or struck major deals with **CentML**, **Deci**, **OctoAI**, **Run:ai**, **Lepton AI**, **Groq (\$20B)**, and **Hugging Face (~\$12.9B)**.
   - **Qualcomm** acquired **Modular (\$3.9B)**.
   - **AMD** acquired **Taalas (~\$2.9B)**.

Once a chipmaker owns a software stack, its commercial incentive is to sell more of its own silicon. Enterprises and challenger chipmakers need neutral control software with no financial bias toward any single hardware vendor.

---

## 2. Three-Stage Enterprise Expansion Plan

| Stage | Timeline | Core Product | Target Physical & Financial Benchmarks |
| :--- | :--- | :--- | :--- |
| **Stage 1: Neutral Multi-Chip Control Software + 28-Hour Safety Gate** | Months 1–12 | OpenAI-compatible control server (`POST /v1/chat/completions`, `/v1/batches`, `/mcp`) that splits prompt reading from word-by-word writing across mixed chips (**Attention-FFN Disaggregation**, or **AFD**) and validates AI-generated low-level chip math programs (**kernels**). | **>=25% COGS reduction** via mixed-chip routing and off-peak batching; **0** private-data leaks; automated chip-code generation in **~28 hours** reaching **~97%** of the chip's physical speed limit, guarded by offline numerical checks (`cosine_similarity >= 0.995`) and staged **`5% -> 25% -> 100%`** live rollouts (`canary_engine.py`). |
| **Stage 2: Air-Cooled 16.72 kW Financed Mixed-Chip Racks** | Months 12–24 | Managed 4-server cabinets pairing high-arithmetic prompt-reading chips with fast on-chip memory (SRAM) word-writing cards (per server: 2× H100 PCIe at 350 W + 24× Corsair SRAM cards at 120 W + 600 W host = **4,180 W/server**, or **16.72 kW per 4-server cabinet**), financed via a dedicated hardware-owning legal entity (**Special Purpose Vehicle**, or **SPV**). | Fits standard **20 kW air-cooled** colocation breakers (versus **28.80 kW** for four 8× H100 servers, avoiding liquid-cooling retrofits); **\$3.68M** upfront equipment purchase savings (**CapEx**) per 32-server SPV; **3.92× vs. 1.26× Debt Service Coverage Ratio (DSCR)** under a `-50%` price drop; **4.64×** more output tokens per watt (**Tok/W**). |
| **Stage 3: Co-Designed Multi-Tile Hardware (`Sense-to-Silicon`)** | Months 24–36+ | Modular multi-tile silicon assemblies (**chiplets**) co-designed directly from live production request traces, memory-tier hit rates, and numerical precision distributions gathered across Stage 1 and Stage 2 customer deployments. | Eliminates speculative chip-design guesses by sizing on-chip memory, inter-tile links, and low-bit math units to verified enterprise workloads. |

### Why Stage 1 Precedes Hardware
Stage 1 requires zero custom silicon capital, plugs directly into existing OpenAI and vLLM client code, and proves cost reduction on live customer shadow logs (`shadow_audit.py`) before any customer commits to Stage 2 racks.

---

## 3. 2027–2031 Technical Horizon

Four physical hardware shifts between 2027 and 2031 directly address the wire, memory, precision, and power bottlenecks above:

1. **Glass Light Links Between Cabinets (Co-Packaged Optics):** Copper cables lose voltage and generate heat over short distances. Replacing copper links with light pulses over glass fibers moves far more bytes per watt across an entire server room, allowing prompt-reading chips and word-writing chips to sit in separate cabinets without wire delay or cable heat.
2. **3D Memory Stacked Directly on Math Circuits:** Bonding memory silicon directly on top of arithmetic circuits shrinks physical wire length from millimeters to millionths of a meter (microns), lowering electrical capacitance and data-movement energy ($E = \frac{1}{2}CV^2$) directly at the chip package.
3. **1-to-2-Bit Native AI Models:** Training models from the start with 1.58-bit three-value weights (`{-1, 0, +1}`) or 2-bit weights replaces large decimal multiplier circuits with compact adders, reducing memory-wire bytes by **8× to 10×** compared to 16-bit weights.
4. **Distributed 20 kW Air-Cooled Clusters vs. 3-to-7-Year Utility Grid Waits:** New high-voltage electrical substations and transmission lines require **3 to 7 years** to permit and construct. Mixed-chip racks engineered to draw **16.72 kW** inside standard **20 kW air-cooled** facilities deploy years faster than 120 kW liquid-cooled buildings waiting in utility queues.

As rival chipmakers converge on similar words-per-dollar and words-per-watt under these shifts, durable software margins concentrate in hardware-neutral multi-chip control, independent numerical verification, and sealed on-site enterprise appliances.

---

## 4. Enterprise Security, Compliance & Governance Posture

Regulated buyers in healthcare, financial services, and defense require verifiable controls built directly into the runtime and deployment templates:

| Control Area | Implemented Mechanism | Code / Artifact Reference |
| :--- | :--- | :--- |
| **Identity & Session Isolation** | Enterprise OpenID Connect (OIDC) and HS256 JSON Web Token (JWT) session issuance and verification (`POST /api/auth/session`), optional per-tenant Bearer API keys (`NORTH_STAR_API_KEYS`), and sliding-window per-tenant rate limiting (`HTTP 401`/`429` with `Retry-After`). | `oidc_auth.py`, `security_middleware.py`, `enterprise_store.py` |
| **Private On-Site Lock (`air_gapped`)** | Fail-closed routing (`NEVER_SPILL_OFF_PREM`) blocking non-RFC1918/non-localhost upstream URLs, local personal/medical data detection that escalates sensitive prompts to `air_gapped`, and a hard webhook block (`SovereignWebhookViolationError`) preventing private outage alerts from leaving local networks. | `upstream_connector.py`, `pii_guard.py`, `incident_notifier.py` |
| **Tamper-Evident Audit Log & Compliance** | Every HTTP action is chained with a `SHA-256` cryptographic hash stored in crash-safe SQLite WAL (or PostgreSQL) and verified via `GET /api/audit-verify`. Automated 10-control SOC2, HIPAA, GDPR, and NIST checks run via `GET /api/compliance-audit`. | `state_store.py`, `enterprise_store.py`, `compliance_auditor.py` |
| **Network & Cloud Isolation** | Production Kubernetes Helm chart with strict `NetworkPolicy` ingress/egress rules and Terraform private Virtual Private Cloud (VPC) templates with KMS encryption and zero `0.0.0.0/0` public outbound access. | `deploy/helm/inference-north-star/`, `deploy/terraform/` |
| **Physical Hardware Governance Gate** | `measured_on_silicon` remains strictly `false` (`BLOCKED_PRE_SILICON`) until real hardware passes all five physical lab checks: physical `board_serial_id` + `lab_timestamp_iso`, positive measured decode throughput, numerical equivalence (`cosine_similarity >= 0.995`), measured power `<= 20 kW`, and **all 4 independent specialist sign-offs** (`hardware_systems_architect`, `kernel_numerical_verifier`, `distributed_inference_lead`, and `investor_or_qa_auditor`). | `silicon_bringup_gate.py`, `POST /api/bringup-gate`, `GET/POST /api/signoffs` |

---

*Related documents: [NORTH_STAR_CHARTER.md](../NORTH_STAR_CHARTER.md) · [docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md](ARCHITECTURE-AND-DESIGN-PATTERNS.md) · [docs/PRODUCTION-RUNBOOK.md](PRODUCTION-RUNBOOK.md) · [docs/REPO-MAP.md](REPO-MAP.md) · [course/First-Principles-AI-Inference-Whitepaper.md](../course/First-Principles-AI-Inference-Whitepaper.md)*
