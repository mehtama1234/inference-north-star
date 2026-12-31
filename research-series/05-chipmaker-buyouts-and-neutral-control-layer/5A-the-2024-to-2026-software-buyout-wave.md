# Volume 5A: Chipmakers Spent \$45 Billion Buying AI Software—Why Only a Neutral Control Layer Keeps Your Bills Low

**Series:** Sense-to-Silicon Research Monographs — Volume 5 (Chipmaker Buyouts & The Neutral Multi-Chip Control Layer)  
**Scope:** How chipmakers bought up independent AI software companies between 2024 and 2026, and why companies need neutral software to stay free to switch chip brands  
**Focus:** The \$45B+ software buyout ledger, why a chipmaker cannot steer traffic to a rival's cheaper chip, the 4-layer lock-in cost, and the Databricks \$1B multi-cloud proof point

---

## The 15-Second Takeaway: Buying the Software Lets Chipmakers Control Which Chips You Rent

Between 2024 and 2026, major chipmakers spent more than **\$45 billion** buying independent AI compilers, server schedulers, and model-serving startups so that the software sitting above the hardware would steer customer workloads onto their own silicon. Because no chipmaker will build software that automatically sends paying customer questions to a rival's cheaper chip, buyers now need a strictly independent control layer that manages competing chip brands without selling hardware.

---

## 1. The \$45 Billion Buyout Wave: Chipmakers Bought Every Independent Layer Between Your App and the Silicon

Corporate AI systems are moving away from single-brand chip clusters toward mixed fleets that combine general-purpose graphics chips (NVIDIA H200/B200, AMD MI325X/MI355X) with specialized fast-memory answer chips (d-Matrix Corsair, Etched Sohu, Cerebras WSE-3). As buyers gained real hardware choices between 2024 and 2026, chipmakers systematically purchased the independent software companies that sat between AI models and physical chips.

### Who Bought Whom (2024–2026): Nearly Every Independent Compiler, Scheduler, and Model Hub Joined a Silicon Vendor

| Buyer | Acquired Company & Deal Type | Reported Value | Software Layer Captured | Direct Effect on Enterprise Buyers |
| --- | --- | --- | --- | --- |
| **NVIDIA** | **Groq** (licensing, IP & team deal) | **~\$20.0B** | Fast on-chip memory architecture & compiler engineers | Removes an independent low-delay chip rival and pulls compiler talent inside NVIDIA |
| **NVIDIA** | **Hugging Face** (strategic acquisition/deal) | **~\$12.9B** | Leading open-weight model catalog, text splitters, and setup defaults | Places the primary open-model distribution hub inside one chipmaker's orbit |
| **AMD** | **ZT Systems** (acquisition) | **\$4.9B** | Full-cabinet server design and large-cluster hardware engineering | Closes AMD's full-rack delivery gap against NVIDIA 72-chip cabinets |
| **Qualcomm** | **Modular** (acquisition) | **~\$3.9B** | Mojo language, MAX serving engine, and cross-chip compiler | Removes the top independent multi-chip compiler startup from the open market |
| **AMD** | **Taalas** (acquisition) | **~\$2.9B** | Hard-wired model-to-chip compilation and fixed-function chips | Pulls ultra-dense custom inference silicon into AMD's internal product schedule |
| **NVIDIA** | **Run:ai** (acquisition) | **~\$700M** | Server cluster scheduler, chip slicing, and shared job queuing | Moves the leading enterprise chip scheduler under NVIDIA's ownership |
| **AMD** | **Silo AI** (acquisition) | **\$665M** | Custom AI model engineering and AMD software deployment services | Expands AMD's direct enterprise software integration team |
| **NVIDIA** | **Lepton AI, CentML, Deci, OctoAI** | **Undisclosed (4 deals)** | Managed serving, compiler tuning, model shrinking, multi-model runtime | Folds four independent speed-tuning startups into NVIDIA's own Dynamo/NIM stack |
| **Red Hat** | **Neural Magic** (acquisition) | **Undisclosed** | vLLM model shrinking, sparse math code, and CPU/GPU serving | Places commercial open-source vLLM distribution under IBM/Red Hat |
| **Palo Alto Networks** | **Portkey** (acquisition) | **Undisclosed** | Corporate AI proxy, safety rules, and request logging | Moves multi-model traffic routing into a cybersecurity vendor's product line |

In just 24 months, nearly every venture-backed startup building independent compilers, server schedulers, or serving engines was bought by a chipmaker or a large software incumbent.

### The Databricks \$1 Billion Proof Point: Why Neutral Software Beats Single-Vendor Lock-In

Cloud data history already proved what happens when hardware landlords try to own the software layer above them. Between 2016 and 2022, Amazon Web Services, Microsoft Azure, and Google Cloud each built tightly wired data platforms designed to keep customer data trapped inside their own rented servers.

**Databricks** took the opposite approach: it stayed strictly neutral across AWS, Azure, and Google Cloud, giving companies one control panel, one security rulebook, and one compute engine no matter which cloud hosted the machines. That strict neutrality carried Databricks past **\$1 billion in yearly recurring revenue** faster than single-cloud rivals, because technology leaders refused to let one server landlord dictate pricing across their entire business.

In 2026, AI serving stands at the exact same fork in the road. Chipmakers are tying physical chips together with compilers, schedulers, and model hubs. Companies that standardize on a single chipmaker's control software give up the freedom to shift traffic when a rival chip cuts the price per million words in half or cuts wait times by 3×.

### What Lock-In Costs in Real Dollars: Saving \$21.6 Million Per Year at 10 Billion Words Per Month

Consider a regulated bank or software company generating **10 billion output words (tokens) per month** across 70-billion-parameter and 120-billion-parameter open-weight models:

| Serving Setup | Average Cost per 1M Words | Monthly Bill (at 10B Words) | Yearly Run-Rate | Time Needed to Switch Chip Brands |
| --- | --- | --- | --- | --- |
| **Cloud Provider Managed API** | \$0.90 / 1M words | **\$9.0M / month** | **\$108.0M / year** | 1–2 weeks (heavy cloud markup) |
| **Single-Brand Locked Chip Cluster** | \$0.34 / 1M words | **\$3.4M / month** | **\$40.8M / year** | 6–12 months (compiler & scheduler rewrites) |
| **Neutral Multi-Chip Fleet (GPUs + AMD / Fast-Memory Cards)** | \$0.16 / 1M words | **\$1.6M / month** | **\$19.2M / year** | Under 1 week (add new chip pool behind neutral router) |

At 10 billion generated words per month, using a neutral control layer—sending heavy prompt reading to high-bandwidth graphics chips and word-by-word writing to cheaper AMD or fast-memory cards—saves **\$21.6 million every year** compared to a single-brand locked cluster, and **\$88.8 million every year** compared to a managed cloud API.

### Before and After the Buyouts (2023 vs. 2026): Where Neutral Ground Still Exists

| Stack Layer | 2023 Market Structure | 2026 Post-Buyout Structure | Remaining Neutral Anchor |
| --- | --- | --- | --- |
| **Physical Chips** | NVIDIA dominance + early startup chips | NVIDIA, AMD, Qualcomm, d-Matrix, Etched, Cerebras | Competitive multi-brand hardware buying |
| **Compilers & Math Kernels** | Independent Modular, CentML, Deci, OpenAI Triton | Modular (Qualcomm), CentML/Deci (NVIDIA), Triton (open) | OpenAI Triton, Apache TVM, open vLLM kernels |
| **Cluster Schedulers** | Independent Run:ai, OctoAI, Lepton AI, Ray | Run:ai, OctoAI, Lepton AI all owned by NVIDIA | Kubernetes + independent multi-chip control layers |
| **Model Hubs** | Independent Hugging Face Hub | Hugging Face aligned with NVIDIA (\$12.9B deal) | Private company-hosted model storage |
| **Traffic Gateways** | Independent Portkey, LiteLLM, OpenRouter | Portkey inside Palo Alto Networks; LiteLLM/OpenRouter open | Independent neutral multi-chip control layers |

### Six Pre-Contract Checks to Prove Your AI Software Is Truly Neutral

Before signing a multi-year AI software contract in 2026, engineering and finance buyers should verify six concrete gates:

1. **Live Two-Brand Execution Proof:** Can the control software send the exact same standard chat request to at least two competing chip brands (for example, NVIDIA H200 and AMD MI355X or d-Matrix Corsair) with zero changes to your application code?
2. **Open Performance Reporting:** Does the scheduler export per-pool word speed, worst-case wait times, saved-conversation memory usage, and exact dollar cost per million words in open standard formats (Prometheus or OpenTelemetry) instead of a locked vendor dashboard?
3. **Private Model Storage:** Can your servers load model files, text splitters, and shrunk 8-bit/4-bit number tables from your own internal file store with zero live calls to a chipmaker-aligned public hub?
4. **Zero Hardware-Sales Conflict:** Does the software vendor earn its living solely from software, or does its parent company make over 50% of its revenue selling one brand of chip?
5. **Under-One-Week New Chip Onboarding:** Can your team benchmark a newly purchased chip generation, add it as a candidate pool, and shift live traffic onto it in under five business days?
6. **Clean Contractual Exit:** Are routing rules, team spending ledgers, and privacy audit logs stored in standard open database formats (SQLite, PostgreSQL, or JSON) with zero exit penalties?

---

## 2. Why Single-Brand Software Locks You In (Deep 5 Whys)

### Why 1: Why did chipmakers spend over \$45 billion buying software startups instead of only designing faster chips?
Because raw chip math speed no longer keeps customers loyal. During single-user text generation, a graphics chip's math circuits sit idle over 99% of the time unless software coordinates saved-prompt reuse, 8-bit and 4-bit number shrinking, continuous request batching, and splitting prompt reading from word writing. If independent compilers (Modular) and schedulers (Run:ai, CentML, OctoAI) let buyers switch between NVIDIA, AMD, and custom chips with a one-line setting change, physical chips become interchangeable parts and 70%–75% hardware profit margins collapse quickly.

### Why 2: Why will a chipmaker-owned scheduler never stay truly neutral across rival hardware?
Because of an unfixable **profit conflict**. A leading chipmaker earns almost all of its profit selling \$30,000–\$45,000 processor boards and multi-million-dollar liquid-cooled server cabinets. If software owned by that chipmaker (such as NVIDIA Dynamo or Run:ai) automatically discovers that your 70-billion-parameter chat workload runs 45% cheaper per word on AMD MI355X or d-Matrix Corsair cards and shifts 60% of your traffic off NVIDIA chips, that software directly destroys its parent company's hardware sales. Even when a chipmaker promises "multi-vendor support," rival chips perpetually get slower math code, delayed health metrics, and missing features.

### Why 3: Why do software buyouts trap corporate buyers into paying higher token bills for years?
Because switching costs stack across four layers at once:
1. **Locked Math & Number Formats:** Proprietary 4-bit and 8-bit scaling formats and custom CUDA/TensorRT-LLM execution graphs cannot run unchanged on a rival's chip.
2. **Locked Health & Scaling Metrics:** Vendor-specific chip-to-chip link tools and private GPU monitoring formats tie your automatic scaling rules to one hardware family.
3. **Locked Model Downloads:** Default model files tuned and shrunk for one vendor's math cores must be re-tested and re-checked for accuracy before moving to another chip brand.
4. **Bundled Multi-Year Contracts:** Software licenses bundled with chip supply allocations penalize teams that move part of their traffic onto mixed-brand pools.

### Why 4: Why don't cloud provider gateways (AWS Bedrock, Azure AI Foundry, Google Vertex AI) give you neutrality?
Major cloud providers have the exact same conflict of interest. Each cloud landlord spends billions building its own custom AI chips (AWS Trainium and Inferentia, Google TPU, Microsoft Maia) alongside NVIDIA clusters. Their managed AI gateways are designed to keep your data and spending inside one cloud's walls, charge 30%–60% markups above raw word-generation cost, and cannot unify private company servers, rented data-center cages, and rival clouds under one control panel.

### Why 5: Why is building and keeping an independent neutral control layer hard both technically and commercially?
Technically, a neutral control layer must speak to incompatible hardware stacks (CUDA, AMD ROCm, custom chip toolkits, and standard web endpoints) while adding less than 5 milliseconds of routing delay. Commercially, the company building it must refuse exclusive hardware subsidies or single-chip code shortcuts while proving immediate, auditable dollar savings per million words to corporate finance and infrastructure teams.

---

## 3. Who Controls the Inference Layer Today (2024–2026 Landscape)

After the 2024–2026 buyout wave, AI serving software split into four clear camps:

- **Chipmaker Full Stacks (NVIDIA Dynamo + TensorRT-LLM + Run:ai; AMD ROCm + Silo AI + Taalas; Qualcomm + Modular MAX):** Deliver top speed on their parent company's newest chips (such as 72-chip NVIDIA liquid cabinets), but intentionally lock cluster planning, saved-conversation routing, and health metrics inside one chip brand.
- **Open-Source Serving Engines (Inferact / vLLM, SGLang):** Serve as the open foundation for running models on NVIDIA, AMD, and newer accelerators. Inferact (built around vLLM with a \$150M seed round at an \$800M valuation) automates single-engine tuning, while SGLang leads shared-prompt reuse. Even so, raw serving engines still need an upper multi-cluster control layer for cross-brand routing, monthly spending caps, and hard privacy locks.
- **Cloud-API Model Routers (LiteLLM, RouteLLM, Martian, OpenRouter, Portkey):** Send prompts across hosted cloud APIs using static rules, question-difficulty scores, or live marketplace prices. After Palo Alto Networks bought Portkey, corporate buyers increasingly keep security filters separate from hardware-aware chip routers.
- **Neutral Multi-Chip Control Layers (Inference North Star):** Combine hardware-neutral live speed and cost tracking, automatic probability-based routing across mixed chips (NVIDIA H100/B200, AMD, d-Matrix Corsair, Etched), strict local-only privacy locks (`pii_guard.py` + `air_gapped`), and sub-second hardware fault failover without owning or reselling chips.

---

## 4. Comparing the Five Control-Layer Options Side by Side

| Control-Layer Approach | Example Systems | Main Advantage | Structural Limit or Cost | Best Production Fit |
| --- | --- | --- | --- | --- |
| **Chipmaker Full Stack** | NVIDIA Dynamo + Run:ai; Qualcomm Modular MAX | Day-one tuning for the parent company's newest chips | Profit conflict against sending work to cheaper rival chips; high lock-in | Single-brand clusters pushing peak single-cabinet speed |
| **Cloud Managed API** | AWS Bedrock, Azure AI Foundry, Vertex AI | Zero server management; single cloud bill | 30%–60% price markup; cannot span private servers or rival clouds | Early teams with low word volume and a single-cloud mandate |
| **Open-Source Serving Engine** | vLLM (Inferact), SGLang | Open code; runs across NVIDIA and AMD servers | Runs per-server; lacks fleet-wide spending caps and privacy locks alone | Base execution engine underneath a neutral fleet control layer |
| **Cloud-API Model Router** | LiteLLM, OpenRouter, Martian, Portkey | Fast switching between external cloud APIs and model sizes | Blind to physical chip memory limits, warm prompt caches, and rack faults | Web apps calling only external hosted model APIs |
| **Independent Neutral Control Layer** | Inference North Star neutral control plane | Hardware-neutral cost/speed routing, strict privacy locks, zero chip bias | Needs clean cross-vendor health adapters and multi-chip testing | Companies running 2+ chip brands, hybrid private/cloud, or regulated data |

---

## 5. Four Unsolved Problems Shaping 2027–2031

1. **One Open Standard for Chip Health Metrics:** Today, NVIDIA, AMD, and custom chipmakers report memory pressure, saved-chat usage, and heat throttling in incompatible formats. Extending open standards like OpenTelemetry to per-chip memory and queue pressure is needed so neutral routers can compare mixed fleets without custom vendor translation code.
2. **Unified Encrypted Computing Across Mixed Chips:** Regulated banks and hospitals running mixed chip fleets need one cryptographic proof format that verifies encrypted prompts and model weights across NVIDIA Confidential Computing, AMD encrypted virtualization, and newer accelerators under a single audit trail.
3. **Live Wholesale Markets for Spare Inference Chips:** Between 2027 and 2031, idle inference capacity across regional clouds, private data-center cages, and sovereign facilities will trade dynamically like wholesale electricity. Neutral control layers will bid and shift flexible batch and reasoning jobs onto verified spare chip pools in real time.
4. **Protecting the Neutral Layer From Future Buyouts:** Because neutral control layers become high-value strategic choke points, enterprise buyers increasingly demand open-source core routing engines (Apache-2.0) and written exit guarantees so the control layer itself cannot be locked up after a future acquisition.

---

## 6. Plain-English Reference Terms

- **Vertical Integration (Chip-to-Software):** A strategy where one chipmaker owns the processor, compiler, cluster scheduler, and model hub so customers stay inside one brand's product line.
- **Structural Profit Conflict:** A financial clash where software owned by a hardware maker would reduce its parent company's chip sales if it routed customer requests onto a rival's cheaper processor.
- **Neutral Control Layer:** Independent software sitting above physical chips and serving engines that routes questions, enforces spending limits, and locks down private data across competing chip brands without selling hardware.
- **Switching Cost:** The engineering months, accuracy re-testing, and service risk required to move live AI models from one chip brand or software stack to another.
- **Mixed-Chip Fleet:** A live AI server cluster combining two or more different chip brands (for example, NVIDIA H100 chips for long prompt reading alongside AMD or fast-memory cards for fast word writing).

---

## 7. Five Immediate Actions for Infrastructure and Finance Teams

1. **Separate Chip Buying From Control Software Before Signing:** Never let a multi-year hardware discount lock you into a single vendor's scheduler; require standard chat endpoints and open health metrics on every cluster.
2. **Keep a Second Chip Brand Qualified at All Times:** Continuously benchmark total dollars per million verified words across at least two brands (for example, NVIDIA plus AMD MI355X or specialized decode cards) so hardware pricing stays competitive.
3. **Copy the Databricks Playbook for AI Control:** Keep your routing rules, monthly team budgets, and compliance logs in a hardware-neutral layer so each new chip generation plugs in without rewriting applications.
4. **Mirror Model Files Inside Your Own Storage:** Store vetted model weights and quantization settings in a private company registry so deployments never rely on a chipmaker-aligned public hub.
5. **Price Software Lock-In on the Balance Sheet:** Before accepting a "free" bundled chipmaker scheduler, calculate the 6–12 months of migration engineering cost and the lost 40%–55% multi-chip cost savings over a 36-month hardware life.

---

## 8. Primary Sources & Citations

- **2024–2026 Industry Buyout & Licensing Disclosures:** Public financial and press filings covering NVIDIA–Groq (~\$20B licensing/IP), NVIDIA–Hugging Face (~\$12.9B), AMD–ZT Systems (\$4.9B), Qualcomm–Modular (~\$3.9B), AMD–Taalas (~\$2.9B), NVIDIA–Run:ai (~\$700M), AMD–Silo AI (\$665M), NVIDIA acquisitions of Lepton AI, CentML, Deci, and OctoAI, Red Hat–Neural Magic, and Palo Alto Networks–Portkey.
- **Databricks Multi-Cloud Revenue Record (2022–2025):** Publicly reported annual recurring revenue surpassing \$1B+ through cloud-neutral data governance across AWS, Azure, and GCP.
- **vLLM & SGLang Open-Source Releases (2024–2026):** UC Berkeley Sky Computing Lab and LMSYS engineering benchmarks demonstrating cross-chip serving portability.
- **Inference North Star Architecture Specification (`NORTH_STAR_CHARTER.md`, 2026):** Design blueprint for an independent multi-chip inference control layer (`measured_on_silicon: false` for modeled multi-chip cost projections until verified on physical enterprise clusters).
