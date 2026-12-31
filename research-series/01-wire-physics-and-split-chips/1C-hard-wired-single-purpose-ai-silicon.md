# Volume 1C: Hard-Wired, Single-Purpose AI Silicon

**Series:** Sense-to-Silicon Research Monographs — Volume 1 (Moving Numbers Across Copper Wires & Splitting Chips by Job)  
**Scope:** Transformer-specific ASICs, wafer-scale SRAM silicon, reconfigurable dataflow, and architectural lock-in physics (2024–2026)  
**Focus:** Eliminating general-purpose GPU control overhead, wafer-scale yield physics, 20× SRAM capacity economics, and 18–30 month tape-out risk

---

## In 15 Seconds (Zero Tech Background)

General-purpose AI chips spend a large share of their silicon area and electricity on flexible control circuits so they can run any program. By stripping away that general control logic and etching fixed neural-network math—or entire wafer-sized pools of fast on-chip memory—directly into silicon, specialized chips run 5× to 20× faster per watt, at the risk of becoming obsolete if AI model designs change.

---

## 1. What Problem Is Being Solved

A general-purpose GPU (such as an NVIDIA H100 or B200) is engineered to run arbitrary parallel software: 3D rendering, fluid physics, database queries, convolutional vision models, and transformers. To preserve that universal flexibility, roughly **20% to 40% of the 814 mm² silicon die and power budget** is spent on **programmability overhead**:
- Instruction fetch, decode, and branch-divergence control logic.
- Dynamic warp schedulers that swap threads every clock cycle to hide memory wait delays.
- Large multi-ported register files and hardware cache-coherency directories.
- Flexible crossbar networks letting arbitrary thread blocks reach arbitrary memory addresses.

In a modern transformer language model, however, **over 90% of all calculations follow one rigid, predictable pattern**: dense matrix multiplications paired with fixed element-wise operations (RMSNorm, SwiGLU, softmax, and rotary position embeddings). Pushing a fixed computation graph through a general-purpose instruction scheduler burns silicon area and watts on flexibility the model never uses during inference.

Between 2024 and 2026, six distinct hardware designs emerged to reclaim GPU overhead and attack the copper wire wall directly in silicon:

1. **Etched (Sohu — Hard-Wired Transformer ASIC):** Etches the transformer computation graph directly into fixed circuits on TSMC 4nm silicon. By removing general-purpose instruction scheduling and dynamic thread control, Etched allocates over **90% of the chip's silicon area** to transformer matrix math and fixed dataflow. Etched projects an 8-chip Sohu server running Llama 3 70B at **>500,000 tokens per second**—an order of magnitude above an 8-GPU H100 server on the same fixed transformer architecture.
2. **Cerebras (WSE-3 — Wafer-Scale On-Chip SRAM):** Instead of dicing a 300 mm silicon wafer into ~60 separate 814 mm² chips and wiring them back together across slow circuit boards, Cerebras keeps the entire wafer intact as **one 46,225 mm² processor** (56× the silicon area of an H100). The WSE-3 integrates **4 trillion transistors**, **900,000 AI cores**, and **44 gigabytes of 6-transistor on-chip SRAM** directly beside the compute cores, delivering **21 petabytes per second (21,000 TB/s)** of internal memory bandwidth—roughly **6,200× the off-chip HBM3 bandwidth of one H100**. This drives single-user Llama 70B generation past **1,800–2,500 tokens per second**.
3. **SambaNova (SN40L — Three-Tier Reconfigurable Dataflow Unit):** Replaces GPU instruction-by-instruction execution with a **spatial dataflow graph** mapped across reconfigurable compute and memory blocks, backed by a **three-tier memory hierarchy** per chip: **520 MB of on-chip SRAM** (fast local working memory), **64 GB of HBM** (active layer weights), and **up to 1.5 TB of DDR DRAM** (hosting dozens of full models concurrently). Fusing consecutive layers spatially keeps intermediate activations on-chip instead of writing them back to HBM, while the 1.5 TB DDR tier allows a single 16-chip rack to hold trillion-parameter models or switch among 100+ fine-tuned models in milliseconds.
4. **Positron (Atlas — Memory-Bandwidth-First Inference Hardware):** Targets **>90% real-world HBM bandwidth utilization** (versus typical 40%–65% on general GPUs) using custom FPGA-to-ASIC execution paths tailored specifically to autoregressive decoding at substantially lower wall power per token.
5. **MatX:** Founded by former Google TPU architects, building a systolic-array-centric, SRAM-rich LLM chip that strips away legacy GPU graphics and warp-scheduling machinery while retaining enough matrix programmability for both frontier training and high-throughput inference.
6. **Tenstorrent (Wormhole & Blackhole — Open RISC-V Tile Mesh + Native Ethernet):** Constructs processors from grids of compact RISC-V-controlled matrix/vector tiles linked by a 2D on-chip mesh and **native 400G–800G Ethernet ports built directly into the processor die**, eliminating the capital tax of external proprietary switches.

---

## 2. Why It Is Physically & Economically Hard (Deep 5 Whys)

### Why 1: Why do general-purpose GPUs still command over 85% of AI data-center spending if specialized silicon can be 5×–20× faster per watt?
Because designing, verifying, and manufacturing a leading-edge 3-nanometer or 4-nanometer Application-Specific Integrated Circuit (**ASIC**) requires **\$100 million to \$500 million+ in non-recurring engineering (NRE)**—including \$30M–\$50M for extreme-ultraviolet photomask sets alone—and takes **18 to 30 months** from architectural freeze to volume rack delivery.

| Cost / Time Component (Leading-Edge 3nm–4nm AI ASIC) | Typical Industry Range | Physical / Commercial Driver |
| --- | --- | --- |
| **Architecture, RTL Design & Formal Verification** | \$40M – \$150M | 150–400 senior silicon engineers over 18+ months |
| **EDA Software Licenses & IP Blocks (HBM/SerDes)** | \$25M – \$80M | High-speed 224G SerDes, HBM3e/HBM4 PHY, PCIe Gen6 IP |
| **EUV Photomask Set & Initial Wafer Tape-Out** | \$30M – \$60M | 80+ lithography mask layers + CoWoS interposer masks |
| **Bring-Up, Compiler Stack & System Qualification** | \$50M – \$200M+ | Board design, liquid cooling, PyTorch/XLA compiler kernels |
| **Total Time Before First Revenue Rack** | **18 – 30 months** | Hard physical floor of foundry manufacturing & qualification |

### Why 2: Why is an 18-to-30-month hardware freeze uniquely dangerous for hard-wired AI chips?
Because neural network architectures evolve 3× faster than silicon lithography cycles. A chip whose dataflow is hard-wired in 2024 for dense standard transformers (such as Llama 2/3) faces acute **architectural lock-in risk** when frontier models shift in 2025–2027 toward:
- Sparse **Mixture-of-Experts (MoE)** routing with dynamic all-to-all token dispatch (DeepSeek-V3, Qwen3).
- **Multi-head Latent Attention (MLA)** and compressed low-rank KV projections.
- **Linear-time state-space hybrids** (Mamba-2, Jamba, hybrid attention-recurrence layers) or **diffusion language models**.
- Variable **test-time reasoning loops** and dynamic token pruning.

If a hard-wired ASIC cannot execute a new attention or routing operator in fixed silicon, it either cannot run the new model at all or falls back to an attached host CPU at 100× slower speed.

### Why 3: Why can't every vendor simply build giant wafer-scale SRAM chips like Cerebras WSE-3 to bypass off-chip memory walls?
Because keeping an entire 300 mm silicon wafer alive defies standard semiconductor **yield physics**:
- Every 300 mm wafer contains dozens of random microscopic crystalline defects. On normal reticle-sized chips, defective dies are discarded after dicing the wafer. On a wafer-scale chip, **one unmitigated defect kills the entire 46,225 mm² wafer**.
- Overcoming this requires dedicating spare redundant cores across the wafer, engineering self-routing 2D fault-bypass circuits around dead silicon, building custom mechanical connectors that absorb thermal expansion across a 21.5 cm × 21.5 cm silicon plate without cracking solder joints, and delivering **~23 kilowatts of electricity and liquid cooling** uniformly across one flat surface.

### Why 4: Why do SRAM-only chips face a steep economic wall on very large models (100B–1T parameters)?
Returning to transistor area physics from Volume 1A: **6-transistor SRAM requires ~20× more silicon area per bit than 1-transistor + 1-capacitor HBM DRAM**.

| Model Size (FP8, 1 Byte/Weight) | Total Weight Footprint | Cerebras WSE-3 Wafers Needed (44 GB/wafer) | Groq 14nm LPU Chips Needed (~230 MB/chip) | NVIDIA B200 GPUs Needed (192 GB/GPU) |
| --- | --- | --- | --- | --- |
| **70B Model (FP8)** | ~70 GB (+ KV) | **2 wafers** | **~350–400 chips** | **1 GPU** |
| **405B Model (FP8)** | ~405 GB (+ KV) | **10–12 wafers** | **~2,000+ chips** | **3 GPUs** |

Consequently, SRAM-only systems excel at **single-user speed** (1,000–2,500 tokens/sec) and deterministic sub-millisecond latency, but carry a much higher **capital cost per gigabyte of model weight capacity** than HBM-based or 3-tier DDR/HBM systems.

### Why 5: Why do technically superior custom chips still lose customer deployments to slower GPUs?
Because hardware silicon is only half the product; the other half is **compiler and kernel velocity**. General-purpose GPUs benefit from two decades of CUDA libraries, fused attention kernels (FlashAttention-3), and day-zero PyTorch support. When a new open-weights model releases on Monday, GPU clusters serve it by Tuesday. If a custom ASIC requires 6 to 12 weeks of manual compiler engineering to support a new activation function or quantization format, commercial buyers refuse to lock their operations onto it.

---

## 3. State of the Art (2024–2026 Research & Industry)

- **Etched Sohu (2024–2026):** The purest commercial test of hard-wired transformer silicon—betting that the core transformer block (matrix multiply + attention + normalization) will remain the dominant AI workhorse long enough to amortize 4nm ASIC development and deliver >10× throughput-per-dollar over general GPUs.
- **Cerebras WSE-3 / CS-3 (2024–2026):** Deployed 5nm wafer-scale inference clouds delivering >1,800 tokens/sec on Llama 3.1 70B and >450 tokens/sec on 405B models—proving that eliminating off-chip HBM wires collapses per-token latency by an order of magnitude for agentic coding and real-time voice loops.
- **SambaNova SN40L (2024–2026):** Validated the 3-tier memory architecture (520 MB SRAM + 64 GB HBM + 1.5 TB DDR) in production cloud inference, demonstrating rapid multi-model serving and >1,000 tokens/sec on 8B–70B models on a compact 16-socket rack.
- **Groq LPU (Language Processing Unit):** Demonstrated deterministic, compiler-scheduled SRAM-only execution without hardware caches or dynamic branch predictors, delivering predictable microsecond-level per-token latency across multi-rack copper and optical meshes.
- **Google TPU v6e (Trillium) & v7 (Ironwood, 2025–2026):** The longest-running production proof of domain-specific AI silicon—combining large systolic matrix arrays, high-bandwidth HBM, and optical circuit switches (OCS) while retaining enough XLA compiler programmability to run dense transformers, MoE, diffusion, and scientific models.
- **Positron Atlas, MatX, & Tenstorrent Blackhole (2025–2026):** Represent the second wave of specialized inference challengers—targeting either near-100% HBM bandwidth utilization (Positron), TPU-grade systolic efficiency (MatX), or open RISC-V + native Ethernet scale-out without proprietary switch lock-in (Tenstorrent).

---

## 4. Competing Approaches & Exact Trade-Offs Table

| Silicon Architecture | Representative Chips | Core Physical Advantage | Primary Physical or Economic Limit | Optimal Workload |
| --- | --- | --- | --- | --- |
| **General-Purpose GPU** | NVIDIA H100 / B200, AMD MI325X / MI355X | Runs any model architecture day-zero; mature software and high resale liquidity | 20%–40% die overhead on general control; memory-wall idle time at low batch | Rapidly changing research, mixed workloads, multi-tenant clouds |
| **Hard-Wired Transformer ASIC** | Etched Sohu | >90% silicon dedicated to transformer math; highest theoretical tokens/watt | Severe architectural lock-in if post-transformer models dominate | High-volume fixed-architecture API serving (standard transformers) |
| **Wafer-Scale On-Chip SRAM** | Cerebras WSE-3 | 21 PB/s internal bandwidth; zero off-chip HBM wire delay; 1,800+ tok/s | 20× SRAM area cost per GB; complex wafer yield & 23 kW cooling | Ultra-fast agentic reasoning, real-time code generation, voice AI |
| **SRAM-Only Reticle Chip** | Groq LPU | Deterministic compiler timing; 80 TB/s on-chip SRAM bandwidth per chip | Hundreds of chips needed to hold a single 70B–405B model in SRAM | Ultra-low-latency streaming where predictable response time is paramount |
| **3-Tier Reconfigurable Dataflow** | SambaNova SN40L | Spatial operator fusion + 1.5 TB DDR per chip for instant model switching | Complex spatial graph compiler; lower peak TFLOPS than pure systolic arrays | Multi-model enterprise hosting (100+ fine-tuned models on one rack) |
| **Bandwidth-First / Open-Mesh Challengers** | Positron Atlas, MatX, Tenstorrent Blackhole | Near-100% HBM utilization or native chip-level Ethernet avoiding switch tax | Smaller software communities and earlier production maturity than CUDA | Cost-sensitive dedicated inference fleets and sovereign open-stack clusters |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **"Semi-Rigid" Reconfigurable Silicon (Escaping Lock-In Without GPU Tax):** The core architectural puzzle for 2027–2031 is finding the exact middle ground between a programmable GPU and a fixed transformer ASIC—hardware blocks that hard-wire dense/sparse matrix math, low-bit decompression, and attention reductions while leaving routing and element-wise nonlinearities programmable in microcode so state-space hybrids and future post-transformer layers still run at high efficiency.
2. **3D Vertical SRAM-on-Logic & High-Bandwidth Flash:** Stacking dense SRAM or upcoming non-volatile memory directly vertically atop systolic arrays can cut the 20× planar silicon area penalty substantially, allowing single reticle-sized chips to hold multi-gigabyte active working sets without wafer-scale mechanical complexity.
3. **AI-Automated Kernel & Compiler Generation:** Emerging automated coding and verification loops (generating, benchmarking, and mathematically auditing custom chip kernels in hours rather than months) threaten to erode the historical software advantage of general-purpose GPUs—provided every AI-generated kernel passes automated 32-bit numeric parity and memory-isolation verification before touching live user requests.
4. **Co-Packaged Optical Meshes for SRAM-Only Fleets:** Today, multi-chip SRAM clusters (like Groq or wafer-scale clusters) burn substantial board area and power moving activations across copper cables between dozens of chips. Replacing inter-chip copper with direct glass light links allows large distributed SRAM pools to behave like a single unified low-latency memory space across an entire data-center row.

---

## 6. Architectural Lock-In Risk Assessment Matrix

Before committing capital to single-purpose or wafer-scale silicon, engineering leaders evaluate four concrete survival tests:

| Survival Test | General GPU (H100 / B200) | Reconfigurable Dataflow / Systolic (SN40L / TPU / MatX) | Wafer-Scale SRAM (Cerebras WSE-3) | Hard-Wired Transformer ASIC (Etched Sohu) |
| --- | --- | --- | --- | --- |
| **New Attention Variant (e.g., MLA, Linear Attn)** | Runs day-zero via PyTorch/Triton | Supported via compiler graph update (weeks) | Supported via wafer kernel update (weeks) | High risk if circuit graph cannot express operator |
| **Sparse MoE Routing (256+ Experts)** | Native CUDA/NVLink all-to-all | Strong on 3-tier DDR/HBM or OCS pods | Requires multi-wafer link routing | Dependent on whether MoE dispatch was etched in |
| **Sub-4-Bit / Custom Quantization** | Software-decompressed on the fly | Supported if LUT/dequant units exist | Supported via programmable core logic | Fixed to numeric formats etched into multipliers |
| **Secondary Resale & Collateral Value** | High liquid secondary market | Moderate (enterprise niche) | Specialized cloud/vertical market | Tightly coupled to transformer longevity |

---

## 7. Reference Physical Glossary (Plain English)

- **ASIC (Application-Specific Integrated Circuit):** A computer chip whose transistors are permanently wired at the foundry for one specific mathematical workload rather than general-purpose software.
- **Programmability Overhead:** The 20%–40% of a general GPU's silicon area and power spent on instruction decoders, thread warp schedulers, and cache coherency rather than raw matrix multiplication.
- **Tape-Out:** The final design freeze when completed digital circuit blueprints are sent to a semiconductor foundry (such as TSMC) to manufacture extreme-ultraviolet photomasks.
- **Non-Recurring Engineering (NRE):** Upfront fixed design, verification, EDA license, and photomask costs (\$100M–\$500M+ on 3nm–4nm nodes) paid before a single chip is sold.
- **Wafer-Scale Integration:** Manufacturing an entire 300 mm circular silicon wafer as one continuous 46,225 mm² processor instead of slicing it into ~60 smaller dies.
- **Spatial Dataflow Execution:** Mapping consecutive neural network layers onto neighboring physical compute units on the chip so data streams directly from layer $N$ to layer $N+1$ without returning to off-chip memory.
- **Systolic Array:** A tightly packed 2D grid of simple multiply-add cells that pass numbers rhythmically to immediate neighbors, minimizing control logic and register file reads.

---

## 8. Practical Takeaways for Hardware & Capital Allocators

1. **Match Silicon Commitment Horizon to Model Half-Life:**
   - Never lock multi-year capital into hard-wired single-purpose silicon unless your target workload (such as high-volume standard transformer serving) is guaranteed to generate payback within 12–24 months.
2. **Use SRAM-Only Silicon Where Human or Agent Latency Dominates Economics:**
   - Real-time voice assistants, interactive multi-step coding agents, and automated reasoning loops that chain 10–50 sequential model calls derive direct business value from 1,800+ tokens/sec generation—justifying SRAM's higher capital cost per gigabyte.
3. **Audit Compiler Maturity Before Signing Hardware Contracts:**
   - Require live demonstration of a recently released open-weights model (such as a newly quantized MoE or reasoning checkpoint) running end-to-end with verified 32-bit numeric parity before sizing production fleets.

---

## 9. Primary Sources & Citations

- **Etched Architecture Disclosures (2024–2026):** Sohu TSMC 4nm transformer-specific ASIC (>90% silicon area dedicated to transformer math, >500,000 tokens/sec projected on 8-chip Llama 70B server).
- **Cerebras Systems WSE-3 Technical Specifications (2024–2026):** 5nm 46,225 mm² wafer-scale chip, 4 trillion transistors, 900,000 AI cores, 44 GB on-chip SRAM, 21 PB/s internal bandwidth, ~23 kW CS-3 system, >1,800–2,500 tok/s Llama 70B inference.
- **SambaNova Systems SN40L Architecture Whitepaper (2024–2025):** Reconfigurable Dataflow Unit (RDU) with 3-tier memory (520 MB on-chip SRAM + 64 GB HBM + up to 1.5 TB DDR DRAM per chip).
- **Groq LPU Architecture & ISCA Papers (Abts et al., 2020–2024):** Deterministic compiler-scheduled SRAM-only execution (~230 MB SRAM per 14nm chip, 80 TB/s on-chip bandwidth).
- **Positron Atlas, MatX, and Tenstorrent Blackhole Public Technical Briefs (2024–2026):** Bandwidth-first decode efficiency, systolic LLM arrays, and open RISC-V + native Ethernet tile meshes.
