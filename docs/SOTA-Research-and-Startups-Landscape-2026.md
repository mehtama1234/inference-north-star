# Leading AI Inference Research & Startup Landscape (Late 2026)

*Plain-English technical and market synthesis for `inference-north-star`. Primary research archive: `sota_inference_research_and_startups_dossier.md`.*

---

## 1. Ground-Zero Glossary: What the Physical Hardware and Math Actually Are

Every term used in this report is defined below in plain everyday words before it appears in the tables.

| Term | What It Actually Is | Why It Matters for Cost and Speed |
| :--- | :--- | :--- |
| **Token** | A small word-piece (about three-quarters of an English word) that an AI model reads or writes. | AI serving costs and speeds are measured per million tokens or tokens per second. |
| **Inference & Serving** | **Inference** is running a trained AI model to answer a question. **Serving** is delivering those answers to many users over a network. | Most lifetime electricity and hardware costs in AI happen during serving, not initial training. |
| **Batching** | Grouping multiple users' questions together so a chip performs one large set of calculations instead of many tiny ones. | Reading model numbers from memory once to answer 32 users costs almost the same memory transfer as answering 1 user. |
| **TTFT & TPOT** | **Time to First Token (TTFT)** is how long a user waits before the first word-piece appears. **Time Per Output Token (TPOT)** is the delay between each following word-piece. | Slow TTFT makes an app feel frozen; slow TPOT makes the answer print too slowly to read comfortably. |
| **HBM & SRAM** | **High Bandwidth Memory (HBM)** is stacked memory placed next to a chip; it holds large models but transfers data slower than on-chip memory. **Static Random-Access Memory (SRAM)** is built directly inside the computing chip; it is much faster to read, but holds less data and costs more per gigabyte. | Waiting for numbers to move out of HBM is the primary speed limit during word-by-word text generation. |
| **KV Cache** | **Key-Value Cache**—stored intermediate math results from earlier words in a conversation. | Saving these results prevents the chip from re-reading the entire conversation for every new word-piece, but large conversations consume huge amounts of HBM. |
| **Kernel & Roofline** | A **kernel** is a small, low-level program that tells a chip's circuits exactly how to move numbers and multiply them. The **roofline** is the physical maximum speed a chip can reach given its arithmetic circuits and memory transfer speed. | Poorly written kernels waste expensive hardware; reaching close to the roofline extracts the full speed you paid for. |
| **CUDA** | NVIDIA's proprietary programming system for writing kernels that run on NVIDIA chips. | Software written in CUDA does not run directly on chips from other manufacturers. |
| **RDMA** | **Remote Direct Memory Access**—a high-speed network link that lets one server read or write directly into another server's memory without slowing down the main processor. | Essential for moving KV cache data quickly between separated servers. |
| **MoE** | **Mixture of Experts**—an AI model divided into many smaller sub-models ("experts"), where only a small fraction activate for each word-piece. | Cuts the amount of arithmetic needed per answer while keeping the model's total knowledge large. |
| **AFD** | **Attention-FFN Disaggregation**—splitting the two math layers of an AI model (**Attention**, which reads conversation memory, and **Feed-Forward Network**, which multiplies against model weights) onto different specialized chips. | Lets each chip type run only the kind of math it performs most efficiently. |

---

## 2. Strategic Market Finding: Chipmaker Acquisitions Removed Independent Software

Between 2024 and 2026, large chipmakers acquired nearly every major independent AI compiler, optimization tool, and model-serving software team:

| Acquirer | Target Company | Reported Value | What the Target Built | Strategic Impact |
| :--- | :--- | :--- | :--- | :--- |
| **Qualcomm** | **Modular** | **$3.9B** | Cross-chip compiler and programming language designed to replace CUDA. | Ended Modular's status as a vendor-neutral compiler layer. |
| **NVIDIA** | **Groq** (licensing & talent deal) | **$20B** | Ultra-fast SRAM-based inference chips and deterministic compiler software. | Absorbed a leading low-latency hardware rival and its compiler engineers. |
| **NVIDIA** | **Hugging Face** (pending buyout) | **~$12.9B** | Primary public repository and tooling for open-weight AI models. | Places the central open-model distribution hub under NVIDIA. |
| **NVIDIA** | **CentML, Deci, OctoAI, Run:ai, Lepton AI** | Multi-deal roll-up | Model compression, kernel optimization, cluster scheduling, and cloud serving tools. | Consolidated independent efficiency software inside NVIDIA's own stack. |
| **AMD** | **Taalas** | **~$2.9B** | Hardware that prints fixed AI model weights directly into silicon circuits. | Tied specialized fixed-model silicon to AMD. |
| **Meta** | **Rivos** | Acquired | Custom open-standard (RISC-V) server chips and AI accelerators. | Kept Rivos silicon internal to Meta rather than available to outside buyers. |

**Bottom Line:** Because chipmakers bought the independent optimization layers, AI buyers and remaining challenger chipmakers lack a neutral control layer that can split workloads across mixed chips and verify custom chip kernels safely.

---

## 3. Five Core Technical Research Areas (Late 2026)

| Research Area | Key Systems & Papers | How It Works (Plain English) | Documented Physical Result |
| :--- | :--- | :--- | :--- |
| **1. Splitting AI Math Across Chips** | **DistServe**, **Mooncake**, **DeepSeek-V3 (EP144–320)**, **Step-3 AFD**, **d-Matrix** | Separates prompt reading (prefill) from word-by-word writing (decode), stores reusable KV cache entries in cheaper shared memory over RDMA, spreads MoE experts across 144–320 chips, or splits Attention and FFN layers onto separate chip types. | **d-Matrix** demonstrated **2× faster speed** while scaling from **20 billion to 120 billion parameter models**; DeepSeek-V3 scales expert parallelism across 144–320 chips. |
| **2. Shrinking Conversation Memory** | **Multi-Head Latent Attention (MLA)**, **Kimi-K3 Hybrid Gated MLA / KDA** | Compresses KV cache entries into smaller mathematical summaries before storing them in memory, and mixes compressed attention with linear-cost attention layers. | Cuts memory required per active user, allowing one server to handle far longer conversations and larger batches simultaneously. |
| **3. Smaller Number Formats** | **NVFP4**, **MXFP4** (4-bit floating point, or **FP4**), **BitNet b1.58** | Replaces standard 16-bit numbers with 4-bit numbers (one-quarter the memory size) or 1.58-bit values (`-1`, `0`, `+1`) that replace multiplication with simple addition and subtraction. | Cuts memory transfer volume by up to 4× and lowers electricity needed per calculation. |
| **4. Drafting Multiple Word-Pieces at Once** | **EAGLE-3**, **Multi-Token Prediction (MTP)** | Instead of reading the whole model to output 1 word-piece at a time, a fast lightweight draft step predicts several upcoming word-pieces and the main model verifies all of them in a single pass. | Produces identical final text while multiplying output speed per memory read. |
| **5. AI-Written Chip Kernels** | **OpenAI + Etched** | Uses AI reasoning models to write, test, and refine low-level chip math programs automatically for non-NVIDIA hardware. | Generated custom kernels in **28 hours** that reached **97% of the chip's theoretical top speed (roofline)**—removing months of manual engineering per chip. |

---

## 4. AI Computer Chip Startups (14+ Silicon Companies)

| Company | Valuation / Status | Core Hardware Design (Plain English) | Key Facts & Numbers |
| :--- | :--- | :--- | :--- |
| **Cerebras** | **$56B+ IPO** | Builds a single giant wafer-sized chip with huge on-chip SRAM so data stays next to the math circuits. | Avoids off-chip memory delays for ultra-fast word-by-word generation. |
| **Etched** | **$21B** | Hard-wires only Transformer AI math directly into fixed silicon circuits, removing general-purpose overhead. | Paired with OpenAI to achieve **97% roofline** kernels in **28 hours**. |
| **SambaNova** | **$11B** | Reconfigurable dataflow chips that stream numbers directly from one math step to the next with large attached memory. | Built for hosting very large models on fewer server racks. |
| **Tenstorrent** | **$6.2B** | Combines open-standard RISC-V processor cores with modular chiplets to lower manufacturing costs. | Targets open software compatibility without NVIDIA licensing. |
| **Positron** | **$5B** | Memory-bandwidth-focused inference servers designed specifically for high output speed per watt. | Competes directly on power efficiency inside standard air-cooled racks. |
| **FuriosaAI** | **$2.9B** | Low-power tensor contraction chips designed for high-efficiency data-center inference. | Built to lower electricity and cooling costs per million tokens. |
| **Taalas** *(AMD)* | **~$2.9B** *(acquired)* | Etches a specific AI model's weights directly into permanent silicon circuits. | Trades model flexibility for very high speed and low power on fixed models. |
| **d-Matrix** | Independent | Places digital math circuits directly inside memory arrays so numbers travel minimal distance. | Demonstrated **2× speed** scaling from **20B to 120B** parameter models. |
| **MatX** | Independent | High-utilization chips designed specifically for large language model matrix math. | Targets higher real-world arithmetic utilization than general graphics chips. |
| **Axelera** | Independent | Low-power in-memory AI chips for local servers and edge deployments. | Focuses on compact power budgets outside hyperscale data centers. |
| **Lightmatter** | Independent | Uses pulses of light (photonics) instead of copper wires to transfer data between chips. | Cuts heat and delay when connecting many chips together. |
| **Rivos** *(Meta)* | Acquired | Custom RISC-V server processors and AI accelerators. | Now internal to Meta's own data centers. |

---

## 5. AI Serving Software, Clouds, Compilers & Routers (25+ Players)

| Company | Valuation / Funding | Category | What They Do (Plain English) |
| :--- | :--- | :--- | :--- |
| **Baseten** | **$26–30B** | Managed Inference Cloud | Hosts and auto-scales custom AI models for software teams. |
| **Fireworks** | **$17.5B** | High-Speed Inference Cloud | Runs open-weight and custom AI models optimized for fast TTFT and low cost per token. |
| **Modal** | **$15.75B** | On-Demand Compute Cloud | Starts isolated AI containers in seconds so teams pay only for active compute seconds. |
| **Together** | **$8.3B** | Open-Model Cloud | Provides hosted serving and fine-tuning for open-weight AI models. |
| **OpenRouter** | **$1.3B** | Multi-Provider Gateway | Single web endpoint that routes user prompts across dozens of hosted AI providers. |
| **Inferact** | **$150M raised @ $800M** | Core Serving Engine | Commercial company supporting high-throughput open-source AI serving software. |
| **RadixArk** | **$400M** | Core Serving Engine | Commercial team building fast structured-output and shared-prompt-caching serving software. |
| **LiteLLM** | Independent / Open Source | Developer Proxy | Lightweight translator that lets one standard code interface call over 100 AI providers. |

---

## 6. Connected Local Research Datasets

This synthesis cross-references three local workspace repositories:
- **`industry-SOTA`:** **3,751** physical hardware benchmark measurements across chips and models.
- **`startups-landscape`:** **40-company** AI computer chip cohort dataset.
- **`ai-market-intelligence-atlas`:** Engineering hiring datasets (`D3`/`D8` trackers) and analysis of **5 physical compute supply limits** (memory supply, chip packaging, power delivery, cooling, and interconnect speed).
