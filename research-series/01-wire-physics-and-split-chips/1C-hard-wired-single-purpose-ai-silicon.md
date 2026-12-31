# Volume 1C: Stripping General-Purpose Control Logic Makes Single-Purpose AI Chips 5×–20× Faster—Until Model Designs Change

**Series:** Sense-to-Silicon Research Monographs — Volume 1 (Moving Numbers Across Copper Wires & Splitting Chips by Job)  
**Scope:** Hard-wired transformer chips, whole-wafer on-chip memory processors, spatial dataflow silicon, and 18–30 month hardware lock-in risk (2024–2026)  
**Focus:** Reclaiming 20%–40% GPU control overhead, whole-wafer defect bypass physics, 20× on-chip memory area economics, and $100M–$500M upfront chip-design risk

---

## General AI Chips Spend 20%–40% of Their Silicon on Flexibility That Language Models Never Use

General-purpose AI chips (like NVIDIA H100 and B200) spend a huge slice of their `814 mm²` silicon area and 700-watt power budget on flexible control circuits so they can run any program ever written. By stripping away that general control logic and etching fixed language-model math—or an entire 300-millimeter wafer of fast on-chip memory—directly into silicon, specialized chips run **5× to 20× faster per watt**. The catch is brutal: a chip takes **18 to 30 months** and **$100M to $500M+** to build, so if AI model math changes after the blueprint is frozen, hard-wired silicon risks becoming stranded overnight.

---

## Six Specialized Chip Architectures Attacking GPU Control Overhead and Copper Wires Directly in Silicon

A general-purpose graphics processor is engineered to run arbitrary parallel software: 3D games, fluid physics, database queries, image networks, and language models. Keeping that universal flexibility consumes roughly **20% to 40% of the chip's silicon area and electricity**:
- Circuits that fetch, decode, and branch arbitrary software instructions.
- Dynamic thread schedulers swapping thousands of tiny tasks every clock tick to hide memory waits.
- Large multi-ported temporary registers and hardware memory-coherency trackers.
- Flexible internal switching networks letting any thread reach any memory address.

In a modern transformer language model, however, **over 90% of all math follows one rigid, predictable sequence**: dense matrix multiplications paired with fixed normalization and attention steps. Running a fixed math recipe through a general-purpose instruction scheduler burns silicon area and watts on flexibility the model never touches during text generation.

Between 2024 and 2026, six distinct hardware designs moved into production or late bring-up to reclaim that wasted silicon and bypass off-chip copper wires:

1. **Etched (Sohu — Hard-Wired Transformer Chip):** Etches the transformer math sequence permanently into fixed circuits on TSMC 4-nanometer silicon. By deleting general-purpose instruction schedulers and dynamic thread control, Etched puts **over 90% of the chip's silicon area** into transformer matrix math and fixed data paths. Etched projects an 8-chip Sohu server running Llama 3 70B at **>500,000 word-pieces per second**—an order of magnitude above an 8-GPU NVIDIA H100 server on the same fixed transformer design.
2. **Cerebras (WSE-3 — Whole-Wafer Fast On-Chip Memory):** Instead of slicing a circular 300-millimeter silicon wafer into ~60 separate `814 mm²` chips and wiring them back together across slow circuit boards, Cerebras leaves the entire wafer intact as **one `46,225 mm²` processor** (**56× the silicon area** of an NVIDIA H100). The WSE-3 packs **4 trillion electrical switches**, **900,000 AI cores**, and **44 gigabytes of fast 6-switch on-chip memory** directly beside the math cores, delivering **21,000 trillion bytes per second (`21 PB/s`)** of internal wire speed—roughly **6,200× the stacked side-memory wire speed of one H100**. That pushes single-user Llama 70B writing past **1,800 to 2,500 word-pieces per second**.
3. **SambaNova (SN40L — Three-Tier Spatial Dataflow Chip):** Replaces instruction-by-instruction GPU execution with a **spatial dataflow map** where consecutive model layers sit side by side on the chip so intermediate numbers stream directly from Layer `N` to Layer `N+1` without returning to side memory. Each chip pairs **520 megabytes of fast on-chip memory**, **64 gigabytes of stacked side memory**, and **up to 1.5 terabytes of server main memory**—letting one 16-chip rack hold trillion-number models or switch among 100+ fine-tuned models in milliseconds.
4. **Positron (Atlas — Wire-Efficiency-First Hardware):** Targets **>90% real-world stacked side-memory wire utilization** (versus typical 40%–65% on general GPUs) using custom hardware paths tailored specifically to one-word-at-a-time writing at substantially lower wall electricity per word.
5. **MatX:** Founded by former Google TPU architects, building a tight grid of simple multiply-add cells paired with rich on-chip memory—stripping away legacy graphics and thread-scheduling circuits while keeping enough matrix programmability for both frontier training and high-speed serving.
6. **Tenstorrent (Wormhole & Blackhole — Open RISC-V Tile Grid + Built-In Ethernet):** Builds chips from grids of compact open-instruction matrix/vector tiles connected by an internal 2D mesh and **native 400-gigabit to 800-gigabit Ethernet ports built directly into the processor silicon**, cutting out the capital cost of external proprietary network switches.

---

## Five Economic and Physical Traps That Keep General GPUs Above 85% Market Share

### Why 1: Building One Leading-Edge Custom Chip Costs $100M–$500M+ and Takes 18–30 Months Before Dollar One

Even when a custom chip is 5×–20× faster per watt, designing, mathematically verifying, and printing a 3-nanometer or 4-nanometer single-purpose chip requires massive upfront cash paid years before the first server ships:

| Upfront Cost or Schedule Item (3nm–4nm Custom AI Chip) | Typical Industry Range | Literal Physical / Commercial Driver |
| --- | --- | --- |
| **Circuit Design & Formal Verification** | **$40M – $150M** | 150–400 senior chip engineers working 18+ months |
| **Chip-Design Software & High-Speed Wire Blocks** | **$25M – $80M** | 224-gigabit/lane wire drivers, side-memory controllers, server-slot interfaces |
| **Extreme-Ultraviolet Lithography Mask Set & First Wafers** | **$30M – $60M** | 80+ precision glass photomasks plus base wire bridge masks |
| **Board Bring-Up, Compiler Stack & Rack Testing** | **$50M – $200M+** | Server boards, liquid cooling plates, PyTorch compiler software |
| **Total Time Before First Revenue Rack** | **18 – 30 months** | Fixed physical floor of semiconductor factory production |

### Why 2: AI Model Designs Mutate 3× Faster Than Chip Factories Can Print New Silicon

Freezing a chip's circuits for 18 to 30 months creates severe **architectural lock-in risk** because AI model math evolves much faster than lithography cycles. A chip hard-wired in 2024 strictly for dense standard transformers (like Llama 2/3) faces immediate obsolescence as frontier models shift in 2025–2027 toward:
- **Sparse Mixture-of-Experts routing** sending different words to different sub-networks dynamically (DeepSeek-V3, Qwen3).
- **Compact latent attention (MLA)** replacing full saved keys and values with compressed low-rank summaries.
- **Linear-time state-space hybrids** (Mamba-2, Jamba) or **diffusion language models**.
- **Variable test-time reasoning loops** and dynamic word-pruning steps.

If a hard-wired chip cannot run a newly invented attention or routing step in fixed circuits, it either refuses to run the model or falls back to a host processor at **100× slower speed**.

### Why 3: One Microscopic Wafer Flaw Kills an Entire Whole-Wafer Chip Without Spare Self-Routing Circuits

Not every chipmaker can copy Cerebras WSE-3's whole-wafer design because keeping a full 300-millimeter silicon wafer working defies ordinary factory defect math:
- Every 300 mm wafer contains dozens of random microscopic crystal flaws. Normal chipmakers slice the wafer into ~60 pieces and throw away the few bad dies. On a whole-wafer chip, **one unbypassed flaw destroys the entire `46,225 mm²` processor**.
- Surviving those flaws requires printing spare redundant cores across the wafer, wiring self-routing 2D bypass paths around dead silicon, building custom mechanical connectors that flex as a `21.5 cm × 21.5 cm` silicon plate expands under heat without cracking solder joints, and pulling **~23 kilowatts of heat** evenly off one flat surface with liquid cooling.

### Why 4: Fast On-Chip Memory's 20× Area Penalty Multiplies Hardware Count on 70B–405B Models

Because fast 6-switch on-chip memory takes **~20× more silicon floor space per bit** than stacked side memory (Volume 1A), chips that store all model weights strictly in on-chip memory need far more silicon area as models grow:

| Model Size (1 Byte Per Weight) | Total Weight Size | Cerebras WSE-3 Wafers Needed (`44 GB`/wafer) | Groq 14nm Chips Needed (`~230 MB`/chip) | NVIDIA B200 GPUs Needed (`192 GB`/GPU) |
| --- | --- | --- | --- | --- |
| **70B Model (8-Bit)** | ~70 GB (+ chat notes) | **2 wafers** | **~350–400 chips** | **1 GPU** |
| **405B Model (8-Bit)** | ~405 GB (+ chat notes) | **10–12 wafers** | **~2,000+ chips** | **3 GPUs** |

Pure on-chip memory systems win decisively on **single-user speed** (1,000–2,500 word-pieces/sec) and rock-steady sub-millisecond timing, but carry a much higher **capital cost per gigabyte of model weight capacity** than stacked side-memory GPUs or three-tier memory systems.

### Why 5: Faster Silicon Loses Sales When New Models Take 6–12 Weeks to Port to Its Compiler

Silicon is only half the product; the other half is **how fast a newly released AI model runs on it**. General GPUs ride two decades of mature CUDA libraries, fused attention kernels (FlashAttention-3), and day-zero PyTorch support. When a major open-weight model drops on Monday, GPU clusters serve it by Tuesday. If a custom chip needs 6 to 12 weeks of hand-written compiler work for a new activation step or 4-bit number format, commercial buyers hesitate to bet live operations on it.

---

## Six Commercial Proofs Testing Where Specialized Silicon Wins (2024–2026)

- **Etched Sohu (2024–2026):** The purest commercial bet on hard-wired transformer silicon—wagering that the core transformer block will dominate AI serving long enough to repay 4-nanometer design costs and deliver >10× throughput per dollar over general GPUs.
- **Cerebras WSE-3 / CS-3 (2024–2026):** Live 5-nanometer whole-wafer cloud inference delivering **>1,800 word-pieces/sec** on Llama 3.1 70B and **>450 word-pieces/sec** on 405B models—proving that deleting off-chip copper memory wires cuts per-word wait time by an order of magnitude for coding agents and live voice loops.
- **SambaNova SN40L (2024–2026):** Proved three-tier spatial dataflow (`520 MB` fast on-chip memory + `64 GB` stacked side memory + `1.5 TB` server main memory per chip) in live cloud serving, reaching **>1,000 word-pieces/sec** on 8B–70B models while hosting dozens of models on one 16-chip rack.
- **Groq Language Processing Unit (LPU):** Proved deterministic, compiler-timed on-chip memory execution (`~230 MB` fast memory and `80 TB/s` internal wire speed per 14nm chip) with zero hardware caches or branch guesses, delivering steady microsecond per-word timing across multi-rack meshes.
- **Google TPU v6e (Trillium) & v7 (Ironwood, 2025–2026):** The longest-running production proof of domain-specific AI silicon—combining dense multiply-add grids, stacked side memory, and optical circuit switches while keeping enough compiler programmability to run dense transformers, sparse experts, diffusion, and scientific models.
- **Positron Atlas, MatX & Tenstorrent Blackhole (2025–2026):** The second wave of inference challengers—targeting near-100% stacked memory wire usage (Positron), TPU-grade matrix grids (MatX), or open RISC-V tiles with built-in chip-level Ethernet avoiding proprietary switch fees (Tenstorrent).

---

## Six Silicon Families Compared on Speed, Area Cost, and Model-Change Survival

| Silicon Family | Representative Chips | Core Physical Advantage | Hard Physical or Economic Limit | Optimal Workload |
| --- | --- | --- | --- | --- |
| **General-Purpose GPU** | NVIDIA H100 / B200, AMD MI325X / MI355X | Runs any model day-zero; mature software and strong resale market | 20%–40% silicon spent on general control; wire-idle time at low user count | Fast-changing research, mixed jobs, multi-tenant clouds |
| **Hard-Wired Transformer Chip** | Etched Sohu | >90% silicon dedicated to transformer math; peak words per watt | Severe lock-in risk if post-transformer designs take over | High-volume fixed-architecture API serving |
| **Whole-Wafer On-Chip Memory** | Cerebras WSE-3 | `21 PB/s` internal wire speed; zero off-chip memory wait; `1,800+` word-pieces/sec | 20× on-chip memory area cost per GB; wafer defect bypass & 23 kW cooling | Ultra-fast agentic reasoning, live coding, real-time voice |
| **Reticle-Sized On-Chip Memory** | Groq LPU | Deterministic compiler timing; `80 TB/s` internal wire speed per chip | Hundreds of chips required to hold one 70B–405B model | Ultra-low-latency streaming where steady timing matters most |
| **Three-Tier Spatial Dataflow** | SambaNova SN40L | Layer-to-layer on-chip streaming + `1.5 TB` main memory per chip | Complex spatial compiler; lower peak dense math than pure grids | Multi-model enterprise hosting (100+ fine-tuned models per rack) |
| **Wire-First / Open-Mesh Challengers** | Positron Atlas, MatX, Tenstorrent Blackhole | Near-100% side-memory wire use or built-in chip Ethernet avoiding switch cost | Smaller software communities and earlier field maturity than CUDA | Cost-focused dedicated inference fleets and open-stack clusters |

---

## Four Survival Tests Every Buyer Must Run Before Committing to Specialized Silicon

| Model-Change Survival Test | General GPU (H100 / B200) | Spatial Dataflow / Matrix Grid (SN40L / TPU / MatX) | Whole-Wafer On-Chip Memory (Cerebras WSE-3) | Hard-Wired Transformer Chip (Etched Sohu) |
| --- | --- | --- | --- | --- |
| **New Attention Math (e.g., Compact Latent or Linear)** | Runs day-zero via PyTorch/Triton | Supported via compiler update (weeks) | Supported via wafer software update (weeks) | High risk if fixed circuit cannot express operator |
| **Sparse Experts Routing (256+ Sub-Networks)** | Native CUDA/NVLink dispatch | Strong on 3-tier memory or optical pods | Needs multi-wafer link routing | Depends on whether sparse dispatch was etched in |
| **Sub-4-Bit or Custom Number Formats** | Unpacked in software on the fly | Supported if lookup/unpack units exist | Supported via programmable core logic | Fixed to number formats etched into multipliers |
| **Secondary Resale & Loan Collateral Value** | High liquid resale market | Moderate (enterprise niche) | Specialized cloud/vertical market | Tightly tied to transformer longevity |

---

## Four 2027–2031 Shifts Resolving the Speed-Versus-Flexibility Trade-Off

1. **"Semi-Rigid" Silicon (Cutting GPU Overhead Without Hard-Wired Lock-In):** The key design goal for 2027–2031 is hard-wiring the stable math cores (dense/sparse matrix multiply, low-bit number unpacking, attention reductions) while leaving routing and element-wise steps programmable in tiny microcode—so state-space hybrids and future post-transformer layers still run near peak efficiency.
2. **Vertical 3D Memory Stacked Directly Above Math Grids:** Stacking dense fast memory vertically on top of multiply-add grids shrinks the 20× flat-area penalty dramatically, letting single standard-sized chips hold multi-gigabyte active working sets without whole-wafer mechanical complexity.
3. **AI-Written and Mathematically Audited Chip Kernels:** Automated coding and verification loops that write, benchmark, and audit custom chip kernels in hours rather than months threaten to close the GPU software gap—provided every generated kernel passes automated 32-bit math parity and memory-isolation checks before touching live traffic.
4. **Glass Light Links Unifying Multi-Chip On-Chip Memory Fleets:** Replacing copper cables between dozens of on-chip memory chips (like Groq or multi-wafer clusters) with direct laser light links attached to the chip package lets distributed on-chip memory act like one unified low-latency memory pool across a full data-center row.

---

## Three Capital-Allocation Rules for Hardware Buyers and Finance Teams

1. **Match Chip Payback Window to Model Half-Life:**  
   - Never lock multi-year capital into hard-wired single-purpose silicon unless your target fixed-architecture workload pays back the hardware within 12–24 months.
2. **Deploy On-Chip Memory Silicon Where Human or Agent Wait Time Drives Revenue:**  
   - Live voice assistants, interactive coding tools, and multi-step reasoning agents chaining 10–50 model calls capture direct business value from `1,800+` word-pieces/sec—justifying fast on-chip memory's higher capital cost per gigabyte.
3. **Demand a Live Recent-Model Proof Before Signing Hardware Contracts:**  
   - Require an end-to-end live run of a newly released open-weight model (such as a recent sparse-expert or reasoning checkpoint) with verified 32-bit math parity before sizing a production fleet.

---

## Primary Evidence Behind Every Number in This Monograph

- **Etched Architecture Disclosures (2024–2026):** Sohu TSMC 4nm hard-wired transformer chip (>90% silicon area dedicated to transformer math, >500,000 word-pieces/sec projected on 8-chip Llama 70B server).
- **Cerebras Systems WSE-3 Technical Specifications (2024–2026):** 5nm `46,225 mm²` whole-wafer chip, 4 trillion switches, 900,000 AI cores, 44 GB fast on-chip memory, `21 PB/s` internal wire speed, ~23 kW CS-3 system, >1,800–2,500 word-pieces/sec Llama 70B inference.
- **SambaNova Systems SN40L Architecture Whitepaper (2024–2025):** Three-tier spatial dataflow chip (`520 MB` fast on-chip memory + `64 GB` stacked side memory + up to `1.5 TB` server main memory per chip).
- **Groq LPU Architecture & ISCA Papers (Abts et al., 2020–2024):** Deterministic compiler-scheduled on-chip memory execution (`~230 MB` fast memory per 14nm chip, `80 TB/s` internal wire speed).
- **Positron Atlas, MatX & Tenstorrent Blackhole Public Briefs (2024–2026):** Wire-utilization-first decode hardware, matrix-grid LLM chips, and open RISC-V + native chip-level Ethernet tile meshes.
