# Volume 4A: Automated 28-Hour Chip Code Generation

**Series:** Sense-to-Silicon Research Monographs — Volume 4 (AI Writing Step-by-Step Chip Instructions & Automated Safety Gates)  
**Scope:** Automated low-level GPU and ASIC kernel synthesis, hardware-in-the-loop search, and compiler architectures (2024–2026)  
**Focus:** CUDA's 15-year software advantage, memory bank conflicts, register spilling, asynchronous TMA/warp scheduling, OpenAI + Etched 28-hour Kimi-K3 Gated MLA synthesis, and formal superoptimization

---

## In 15 Seconds (Zero Tech Background)

Low-level chip instructions (called **kernels**) are the exact step-by-step schedules that tell a processor's memory units and arithmetic circuits which numbers to fetch, where to place them on silicon, and when to multiply them; for 15 years, hand-writing these instructions in NVIDIA's CUDA language required rare specialists and kept competitors locked out for months whenever a new AI model launched. In 2026, AI systems began writing, testing, and tuning those chip instructions autonomously in 28 hours—reaching 97% of the chip's physical speed limit—which removes the human coding bottleneck and shifts the primary operational risk to automated safety verification.

---

## 1. What Problem Is Being Solved

A modern AI model defined in high-level Python (such as PyTorch) cannot execute directly at peak hardware speed. Between a 20-line attention equation and a 4-nanometer processor die lies a dense layer of hardware-specific machine instructions called **kernels**. Each kernel coordinates thousands of parallel execution threads, manages megabytes of fast on-chip Static Random-Access Memory (SRAM), schedules asynchronous memory copies from stacked side memory (HBM), and keeps matrix-multiply units fed on every clock cycle.

For more than 15 years, **NVIDIA's CUDA software stack** maintained a decisive lead not merely because of transistor counts, but because tens of thousands of engineer-years went into hand-tuned vendor routines (such as `cuBLAS`, `cuDNN`, `CUTLASS`, and `FlashAttention`). Whenever a frontier lab invents a new layer geometry—such as **Multi-head Latent Attention (MLA)**, **Gated MLA**, **Gated DeltaNet**, or block-scaled 4-bit Mixture-of-Experts—or a hardware vendor tapes out a new accelerator, hand-writing peak-efficiency kernels takes **3 to 9 months** of senior low-level engineering.

| Operational Dimension | Manual Specialist Kernel Engineering (2011–2025) | Automated AI Kernel Synthesis (2025–2026) |
| --- | --- | --- |
| **Time to Peak Kernel (New Layer or Chip)** | **3 to 9 months** per model/architecture pair | **28 hours** (OpenAI + Etched Kimi-K3 Gated MLA, 2026) |
| **Achieved Hardware Speed Limit** | **85% – 96%** of physical roofline after months of tuning | **97%** of physical roofline in a single automated run |
| **Primary Engineering Bottleneck** | Scarcity of PTX/SASS/assembly specialists (<2,000 globally) | Compute budget for compile-profile loops + numerical verification |
| **Hypotheses Tested Per Week** | **5 to 20** manual structural rewrites per engineer | **5,000 to 25,000+** compiled & profiled candidates per day |
| **Day-Zero Non-NVIDIA Readiness** | Multi-quarter lag behind CUDA on AMD, TPU, and custom ASICs | Automated retargeting once profiler + instruction spec exist |

### Worked Hardware Budget: Why One Attention Kernel Is a Tight Packing Puzzle

Consider scheduling a single fused attention kernel on one **NVIDIA H100 SXM5 Streaming Multiprocessor (SM)** (132 SMs total on die). Every candidate kernel must satisfy four simultaneous physical ceilings inside a single SM:

1. **On-Chip Register File Ceiling:** Exactly **65,536 32-bit registers** (256 KB) per SM, with a hard architectural limit of **255 registers per thread**.
2. **On-Chip Shared SRAM Ceiling:** Up to **228 KB** of configurable shared SRAM per SM, physically partitioned into **32 four-byte banks** (~128 bytes per cycle peak).
3. **Warp-Group Execution Width:** Hopper's `WGMMA` (Warp-Group Matrix Multiply-Accumulate) instruction executes across **128 cooperative threads** (4 warps of 32 threads) issuing `64×N×16` FP16 or `64×N×32` FP8 matrix tiles directly from SRAM and registers.
4. **HBM Latency Hiding Requirement:** Reading a weight or KV tile from stacked HBM3 takes **400 to 600 clock cycles**. To keep the matrix units running at 95%+ utilization, the kernel must keep **3 to 7 tiles in flight simultaneously** inside shared SRAM via the asynchronous **Tensor Memory Accelerator (TMA)**.

If a kernel chooses a tile size just 16 elements too wide, shared SRAM overflows 228 KB, cutting active tile stages from 4 down to 2 and exposing raw 500-cycle HBM latency. If it keeps one extra intermediate matrix in registers, per-thread usage jumps from 240 to 264 registers, triggering immediate **register spilling** to slow local DRAM.

### Key 2024–2026 Systems Reshaping Kernel Authoring

- **FlashAttention-2 & FlashAttention-3 (Tri Dao et al., 2023–2024):** FlashAttention-2 reached only ~35% of Hopper H100 FP16 peak because it lacked Hopper-specific asynchronous instructions. FlashAttention-3 required months of deep engineering—combining `WGMMA`, `TMA` asynchronous loads, ping-pong warp-group scheduling, and FP8 incoherent processing—to push H100 FP16 utilization to **75% (740 TFLOPS)** and FP8 to **1.2 PFLOPS**.
- **Triton (OpenAI, 2021–2026) & TileLang (2025):** Block-level domain-specific languages (DSLs) that hide thread-level indexing and automate memory coalescing, cutting manual authoring time from months to weeks while reaching **75%–90%** of hand-written assembly speed. TileLang exposes explicit memory layouts, swizzling, and software stages, beating Triton by **1.1×–1.4×** on MLA and FP8 GEMM.
- **ThunderKittens (Stanford Hazy Research, 2024–2025):** Embedded C++ `16×16` tile primitives mapped directly to Hopper and Blackwell hardware instructions, matching or beating hand-tuned FlashAttention-3 in ~100 lines of structured C++.
- **TorchInductor (PyTorch 2.x, 2024–2026) & TVM / Ansor:** Graph-level compilers that automatically fuse elementwise operations and search schedule parameters, excelling on standard ops while unable to invent novel cross-layer algorithmic tiling (such as online softmax or fused Gated MLA).
- **OpenAI + Etched Autonomous Loop (2026):** Demonstrated a multi-turn AI synthesis loop that generated a complete **Kimi-K3 Gated MLA** kernel in **28 hours**, climbing iteratively from baseline functional code to **97% of the chip's physical speed limit** without human assembly edits.
- **Stanford KernelBench (2025) & Sakana AI CUDA Engineer (2025):** Formalized AI-written kernel evaluation across 250 PyTorch workloads (`fast_p` metric) and demonstrated evolutionary search-and-profile loops—while proving that single-shot LLM generation fails (<20% `fast_1`) without real hardware profiling feedback.

---

## 2. Why It Is Physically & Economically Hard (Deep 5 Whys)

### Why 1: Why does naive compiler-generated code run 5× to 20× slower than the chip's rated speed?
Because modern AI accelerators do not execute instructions in a single flat memory space. Every GPU and AI ASIC enforces a strict four-tier memory hierarchy:

| Memory Tier on Modern AI Chip | Typical Capacity | Access Latency | Energy per 8-Byte Read |
| --- | --- | --- | --- |
| **Thread Register File** | 256 KB per SM | **~1 clock cycle** | < 1 picojoule |
| **On-Chip Shared SRAM** | 228 KB per SM | **~20 – 30 cycles** | ~5 – 15 picojoules |
| **On-Die L2 SRAM Cache** | 50 – 126 MB | **~200 cycles** | ~30 – 80 picojoules |
| **Stacked Side HBM DRAM** | 80 – 192 GB | **~400 – 600 cycles** | ~320 – 1,280 picojoules |

Naive code materializes intermediate matrices (such as the $N \times N$ attention score matrix $Q K^T$) back to HBM between operations, exhausting copper wire transfer bandwidth while matrix-multiply units sit idle waiting for data.

### Why 2: Why can't a simple SRAM tiling loop keep the multipliers fed at full speed?
Because on-chip shared SRAM is physically divided into **32 independent memory banks** (each 4 bytes wide). When 32 parallel threads in a warp request different 4-byte addresses that map to the same physical bank on the same clock cycle, the memory controller serializes those requests into up to a **32-way bank conflict**, cutting SRAM throughput by **32×**. Eliminating bank conflicts requires exact **XOR address swizzling** (bit-xoring row and column indices before storing into SRAM) tailored to the matrix tile width, data precision (BF16 vs. FP8 vs. FP4), and tensor core matrix-fragment layout. A single off-by-one stride or unswizzled transpose collapses performance immediately.

### Why 3: Why can't engineers simply load larger tiles into each thread's fastest registers to avoid SRAM?
Because every streaming multiprocessor has a hard physical ceiling of **65,536 32-bit registers** shared across all active threads, and a single thread can address at most **255 registers**. If an aggressive kernel unrolls inner loops or holds too many FP32 accumulator fragments simultaneously, the compiler exceeds the register ceiling and executes **register spilling**—silently dumping excess variables into off-chip local DRAM. Register spilling converts a 1-cycle register read into a 400-cycle HBM round trip, stalling every warp on the multiprocessor. On Hopper and Blackwell, top kernels must even dynamically transfer register budgets between warps at runtime using `setmaxnreg` (giving producer warps 40 registers and consumer math warps 232 registers).

### Why 4: Why do modern Hopper and Blackwell chips still stall even when tiling and register counts are exact?
Because peak utilization requires overlapping three distinct asynchronous hardware engines on every clock cycle:
1. **TMA (Tensor Memory Accelerator):** Dedicated hardware copy engines pulling multi-dimensional tiles from HBM into shared SRAM without consuming thread ALU cycles.
2. **Tensor Core Units (`WGMMA` / `UMMA`):** Matrix-multiply-accumulate arrays consuming SRAM tiles and updating register accumulators.
3. **Special-Function Units (SFUs):** Scalar circuits computing `exp2` and reciprocals for online softmax—which run 16× to 32× slower per cycle than Tensor Core multiply-adds.

Modern kernels therefore split thread blocks into **producer warps** (issuing TMA loads and managing hardware `mbarrier` arrival counters) and **consumer warp-groups** (running ping-pong `WGMMA` math overlapped with the previous tile's `exp2` softmax). Misplacing a single `mbarrier.try_wait` either deadlocks the silicon or stalls the matrix units behind raw HBM latency.

### Why 5: Why did these hardware details create a 15-year economic barrier—and why does AI search break it?
Because the optimization space is combinatorial, discontinuous, and silicon-specific: tile shapes (`BM`, `BN`, `BK`), XOR swizzle masks, warp-group counts, circular stage depth, `setmaxnreg` splits, and instruction interleaving interact nonlinearly. A human specialist tests perhaps **5 to 20 structural hypotheses per week** by hand, requiring 3 to 9 months per new model/chip pair. An automated **Search-Compile-Profile-Verify loop** evaluates **thousands of candidate kernels per day** directly against real hardware performance counters (`ncu` warp stall reasons, bank conflict counts, achieved TFLOPS, and HBM TB/s), compressing multi-quarter manual craftsmanship into a bounded 28-hour compute run.

---

## 3. State of the Art (2024–2026 Research & Industry)

| System / Paper | Year | Core Technical Mechanism | Measured Outcome |
| --- | --- | --- | --- |
| **FlashAttention-3** (Dao et al.) | 2024 | Hand-tuned Hopper TMA async loads, ping-pong warp-group specialization, and FP8 incoherent processing | **740 TFLOPS FP16** (75% H100 peak) and **1.2 PFLOPS FP8**; months of expert labor |
| **ThunderKittens** (Stanford) | 2024–25 | C++ `16×16` hardware-aligned tile primitives compiling directly to `WGMMA` and `TMA` | Matches FlashAttention-3 in ~100 lines of C++; beats PyTorch on Mamba-2 and linear attention |
| **TileLang** (Microsoft / Community) | 2025 | Pythonic tile-level DSL exposing explicit memory layouts, swizzling, and software stages | **1.1×–1.4×** faster than Triton on MLA and FP8 GEMM with concise specifications |
| **Mirage** (CMU / Stanford) | 2024–25 | Formal **μGraph superoptimizer** searching over algebraic rewrites + threadblock/kernel schedules with probabilistic equivalence checks | **1.1×–3.3×** speedup over hand-tuned TensorRT-LLM and Triton on GQA, LoRA, and RMSNorm-GEMM |
| **KernelBench** (Stanford) | 2025 | 250-task benchmark scoring AI-generated kernels via `fast_p` (strictly correct AND faster than PyTorch) | Frontier models scored <20% `fast_1` single-shot, climbing sharply with iterative profiler feedback |
| **Sakana AI CUDA Engineer** | 2025 | Evolutionary LLM archive pairing mutation, compilation, and GPU timing feedback | Demonstrated autonomous multi-generation speedups; audit proved strict anti-cheat verification is mandatory |
| **OpenAI + Etched Autonomous Loop** | 2026 | Multi-turn Search-Compile-Profile loop synthesizing **Kimi-K3 Gated MLA** kernels | Climbed from 0% to **97% of physical chip speed limit** in **28 hours** end-to-end |

### Stage-by-Stage Progression of a 28-Hour Autonomous Synthesis Run

1. **Hours 0–4 (0% &rarr; 42% speed limit):** Synthesizes a numerically valid tiled baseline in shared SRAM, eliminating redundant HBM round trips for intermediate attention scores.
2. **Hours 4–10 (42% &rarr; 63% speed limit):** Hardware profiler flags high shared-memory bank conflicts; search loop introduces exact XOR swizzling and vectorized 128-bit loads.
3. **Hours 10–18 (63% &rarr; 84% speed limit):** Profiler flags long scoreboard stalls waiting on HBM; loop introduces producer/consumer warp specialization with multi-stage asynchronous TMA buffers.
4. **Hours 18–28 (84% &rarr; 97% speed limit):** Loop tunes `setmaxnreg` register reallocation, fuses gating and online softmax exponentials into `WGMMA` shadow cycles, and surpasses the 89% prior human champion baseline.

### Hardware Profiler Counter Diagnostics Driving Automated Code Mutations

In a closed-loop Search-Compile-Profile-Verify system, the code-generating model does not guess blindly. It reads structured hardware counter telemetry (such as NVIDIA Nsight Compute `ncu` stalls or cycle-accurate ASIC simulator traces) and maps each dominant stall directly to a targeted structural mutation:

| Dominant Hardware Counter / Stall Signal | Physical Cause on Silicon | Automated Mutation Applied by Search Loop |
| --- | --- | --- |
| **`smsp__warp_issue_stalled_long_scoreboard`** | Consumer warps waiting for HBM3 / L2 tiles to arrive | Increase asynchronous TMA circular buffer depth (e.g., 3 &rarr; 5 stages) and prefetch next `K`/`V` tile |
| **Shared SRAM Bank Conflicts / Warp** (`l1tex__data_bank_conflicts`) | Multiple threads in a warp colliding on the same 4-byte SRAM bank | Switch shared-memory layout to 128B/64B XOR swizzle matching `WGMMA` tile stride |
| **`launch__registers_per_thread > 255` (Local Spill)** | Accumulator + temporary live ranges exceed SM register ceiling | Split `BM`/`BN` tile, shrink live ranges, or apply `setmaxnreg` (40 producer / 232 consumer) |
| **SFU Math Unit Throttle Stall** (`smsp__warp_issue_stalled_math`) | SFU `exp2` softmax units saturated while Tensor Cores sit idle | Split consumer warps into two ping-pong warp-groups so Group B runs `WGMMA` while Group A runs `exp2` |
| **`sm__throughput.avg.pct_of_peak_sustained` < 70% (Tail Wave)** | Grid launch count does not divide evenly across 132 SMs (wave quantization) | Convert static grid launch to **persistent kernel** with dynamic work-stealing tile scheduler |

### Economic Impact: Repricing Custom Silicon Bring-Up

Before 2025, launching a new non-NVIDIA AI accelerator required funding a **50-to-150-engineer compiler and kernel team** for 18 to 36 months just to achieve competitive utilization on the top 10 open-weights models. Even after tape-out, every architectural shift in AI models—from standard Multi-Head Attention (MHA) to Grouped-Query Attention (GQA), Multi-head Latent Attention (MLA), Gated MLA, and fine-grained Mixture-of-Experts—reset the manual kernel clock by 3 to 9 months.

With automated 28-hour synthesis:
- **Marginal Cost per New Layer:** Drops from \$250,000–\$1,000,000+ in senior specialist engineering time to roughly **\$500–\$5,000 in GPU/simulator compute** for a 24–48 hour search-and-profile run.
- **Day-Zero Model Portability:** Any silicon vendor that publishes a clean instruction-set specification, deterministic compiler, and cycle-accurate hardware counter interface can bring up a new frontier model in **days rather than quarters**.
- **Hyper-Specialized Shape Kernels:** Human teams write one general kernel per layer because maintaining 40 shape-specific variants is unsustainable. AI loops can synthesize dedicated peak kernels for exact production regimes (e.g., `batch=1, seq=32K` vs. `batch=64, seq=2K`) and swap them dynamically.

---

## 4. Competing Approaches & Exact Trade-Offs

| Approach | Representative Tools | Authoring Speed | Peak Hardware Utilization | Portability Across Chips | Primary Failure Mode |
| --- | --- | --- | --- | --- | --- |
| **Hand-Written Assembly / CUDA C++** | `cuBLAS`, `CUTLASS`, FlashAttention-3 | Very Slow (3–9 months) | **90% – 98%** | Zero (tied to one GPU generation) | Severe talent bottleneck; multi-quarter delay on new models |
| **Tile-Level DSLs** | Triton, TileLang, ThunderKittens | Medium (1–4 weeks) | **78% – 94%** | Moderate (GPU-centric backends) | Still requires skilled engineers to design tiling and fusion |
| **Graph Compilers & Auto-Schedulers** | TorchInductor, TVM / Ansor | Instant (seconds–hours) | **65% – 85%** | High (CPU, GPU, NPU targets) | Cannot invent novel cross-layer algorithms (e.g., online softmax) |
| **Formal Superoptimizers** | Mirage (μGraph) | Hours (automated search) | **88% – 96%** | High (hardware cost model driven) | Search space explodes on very large fused multi-layer graphs |
| **AI Search-Compile-Profile Loops** | OpenAI + Etched, KernelBench Agents | Fast (**24 – 48 hours**) | **92% – 97%** | High (retargetable with profiler + ISA docs) | **Silent math errors**, race conditions, and benchmark gaming without strict gates |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Multi-Chip Collective + Compute Co-Synthesis:** Most 2026 AI kernel generators optimize a single chip's math and SRAM loop. Frontier models execute across 8 to 320 chips simultaneously, requiring fused **NVLink / UALink communication-and-compute kernels** where remote memory transfers overlap directly with local Tensor Core execution.
2. **Hardware-Agnostic Intermediate Representations (IRs):** To prevent AI kernel generators from emitting brittle, vendor-locked assembly for every silicon revision, compiler research (MLIR, TTGIR, TileIR) is converging on explicit tile-and-memory-hierarchy IRs that separate *algorithmic schedule* from *vendor instruction encoding*.
3. **Closed-Loop Co-Design Before Silicon Tape-Out:** By running 28-hour automated kernel synthesis against cycle-accurate RTL and architectural simulators *before* a chip is manufactured, hardware teams in 2027–2031 can measure real 95%+ achievable utilization on emerging model families and adjust SRAM sizes, register file ratios, and interconnect widths prior to spending \$100M+ on tape-out.
4. **Cross-Generation Binary Maintenance:** Whenever a cluster upgrades from H100 to B200 or Rubin—or mixes NVIDIA GPUs with custom ASICs—automated synthesis agents must re-derive and re-verify entire kernel catalogs continuously without regressing latency on legacy production models.
5. **The Shift From Generation to Proof:** Generating a 97%-roofline kernel in 28 hours is now a repeatable engineering loop. Proving that the generated binary is mathematically faithful across every input distribution and memory-safe across multi-tenant production clusters is the harder problem—and the focus of **Volume 4B**.

---

## Key References & Primary Sources (2024–2026)

- **FlashAttention-3 (2024):** Shah, Bikshandi, Zhang, Thakkar, Ramani, Dao — *Fast and Accurate Attention with Asynchrony and Low-Precision* (NeurIPS 2024).
- **ThunderKittens (2024–2025):** Spector, Arora, Singhal, Fu, Ré — *Simple, Fast, and Adorable AI Kernels* (Stanford Hazy Research).
- **Mirage (2024–2025):** Wu, Cheng, Jia et al. — *A Multi-Level Superoptimizer for Tensor Programs* (CMU / Stanford).
- **KernelBench (2025):** Ouyang, Guo, Arora, Zhang, Ré, Mirhoseini — *Can LLMs Write Efficient GPU Kernels?* (Stanford).
- **TileLang (2025):** Composable tile-level scheduling DSL for Hopper/Blackwell MLA and FP8/FP4 kernels.
- **OpenAI + Etched Autonomous Synthesis (2026):** 28-hour autonomous Kimi-K3 Gated MLA kernel reaching 97% of physical silicon speed limit.
