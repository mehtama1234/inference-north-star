# Volume 1B: Splitting Reading From Writing Across Mixed Chips

**Series:** Sense-to-Silicon Research Monographs — Volume 1 (Moving Numbers Across Copper Wires & Splitting Chips by Job)  
**Scope:** Prefill-Decode disaggregation, Attention-FFN splitting, and heterogeneous multi-chip serving (2024–2026)  
**Focus:** Compute-bound vs. wire-bound phase separation, KV cache link physics, Attention-FFN disaggregation, and large-scale MoE expert parallelism

---

## In 15 Seconds (Zero Tech Background)

Reading a user's prompt and writing an AI reply are physically opposite hardware jobs: reading saturates every multiplier on the chip at once, while writing leaves 99% of multipliers idle waiting on memory wires. Splitting those two jobs—and even splitting sub-layers inside a single answer—onto separate, specialized chips doubles serving speed and cuts wasted silicon cost.

---

## 1. What Problem Is Being Solved

Every time a user submits a prompt to a large language model, the serving cluster executes two sequential phases with opposite electrical and memory behavior:

1. **Reading (Prefill Phase):** The processor ingests all input prompt tokens (for example, 4,000 tokens of a document or code file) **in parallel** during a single forward pass. Because every weight loaded from memory is multiplied across 4,000 tokens simultaneously, arithmetic intensity exceeds **2,000 operations per byte**—far above the 295:1 balance point of an NVIDIA H100. Reading is strictly **compute-bound**: it saturates the chip's multiply-add units (>90% active) and finishes faster with more TFLOPS.
2. **Writing (Decode Phase):** After emitting the first output token, the processor generates every subsequent token **one at a time**, reloading all model weights plus the growing conversation history (**key-value cache, KV cache**) for each single step. Arithmetic intensity drops near **1 operation per byte** at batch size 1 (or 10–60 under moderate batching). Writing is strictly **memory-bandwidth-bound**: it saturates copper memory wires (>90% active) while leaving multipliers below 5%–15% active.

When a traditional serving engine runs both Reading and Writing on the same GPU pool (**colocated serving**), severe **prefill-decode interference** degrades service quality:
- One arriving 8,000-token prompt consumes 200–500 milliseconds of continuous matrix math to read, freezing every active user on that GPU who is waiting for their next streamed word (spiking **time-per-output-token, TPOT**).
- Conversely, slicing prompt reads into tiny chunks to protect active writers stretches **time-to-first-token (TTFT)**, leaving new users staring at an empty screen.

### Splitting One Level Deeper: Attention vs. Feed-Forward (AFD)

Even inside a single transformer layer during the Writing phase, the calculation splits into **two physically distinct sub-operations**:
- **Attention:** Compares the new token against every prior token's stored KV cache vector. Attention demands **large memory capacity** (growing linearly with prompt length and concurrent user count) and performs small matrix-vector products with very low reuse of KV bytes.
- **Feed-Forward Network (FFN) / Mixture-of-Experts (MoE):** Multiplies the token vector against large fixed weight matrices. When batched across many users, FFN has much higher weight reuse and responds directly to **high local SRAM/HBM bandwidth** and dense matrix arithmetic.

Real 2024–2026 research and production systems proved that splitting these jobs across dedicated or mixed chips delivers major speed and cost gains:

| System / Architecture | Split Boundary | Measured Hardware Configuration | Published Result |
| --- | --- | --- | --- |
| **DistServe (OSDI 2024)** | Separate Prefill & Decode GPU pools | Homogeneous NVIDIA A100/H100 clusters | **Up to 4.48×–7.4× higher request rate** meeting strict TTFT + TPOT latency targets |
| **Splitwise (ISCA 2024)** | Compute-heavy Prefill GPUs + Bandwidth/Cost-optimized Decode GPUs | Mixed NVIDIA H100 (Prefill) + A100/H100 (Decode) | **1.4× higher throughput at 20% lower cost** (or **2.35× throughput** at equal power/cost) |
| **d-Matrix AFD (2026)** | Attention on GPU + FFN/MoE on SRAM-rich digital in-memory cards | **2 NVIDIA H100 GPUs + 24 d-Matrix Corsair cards** | **2× generation speed** scaling from **20B to 120B** models with lower rack power |
| **DeepSeek-V3 Production (2025)** | Separate Prefill (EP32) & Decode (**EP144–EP320**) MoE clusters | 40 nodes × 8 NVIDIA H800 GPUs (320 GPUs for decode) | **14.8k–73.7k tokens/sec per node** with **93% KV cache reduction** via Multi-head Latent Attention (MLA) |

---

## 2. Why It Is Physically & Economically Hard (Deep 5 Whys)

### Why 1: Why can't one homogeneous chip design handle both Reading and Writing at peak efficiency?
Because silicon floor space is a fixed budget inside the 858 mm² lithography reticle. Every square millimeter allocated to tensor multiply-add circuits accelerates Reading but sits electrically idle during Writing; every millimeter allocated to memory controllers, shoreline copper pins, or 6-transistor SRAM accelerates Writing but leaves Reading compute-starved. No single fixed compute-to-bandwidth ratio can match both a 2,000:1 Reading pass and a 10:1 Writing pass simultaneously.

### Why 2: Why does moving Reading and Writing onto separate chips create a brand-new physical bottleneck?
Once the Reading chip finishes processing a user's prompt, it has computed the **KV cache**—tens to hundreds of megabytes of intermediate numerical vectors representing every token in that prompt. For a standard 70B grouped-query-attention model (~320 KB per token at 16-bit), a 4,000-token prompt produces **~1.28 GB of KV cache** (and a 32,000-token prompt produces **~10.2 GB**). The Writing chip cannot generate word #2 without physically receiving that entire KV cache over the inter-chip network.

### Why 3: Why is copying the KV cache across network cables so much slower than reading local memory?
Compare the literal physical byte rates of local stacked memory against data-center interconnects:

| Physical Link Type | Unidirectional Bandwidth | Time to Copy 1.28 GB KV Cache | Slowdown vs. Local HBM3 |
| --- | --- | --- | --- |
| **Local HBM3 (inside H100 package)** | **3,350 GB/s** | **0.38 ms** | **1× (baseline)** |
| **NVIDIA NVLink 5 (Blackwell NVL72)** | **900 GB/s** (1,800 GB/s bidir.) | **1.42 ms** | **3.7× slower** |
| **800 Gbps InfiniBand / RoCE Ethernet** | **100 GB/s** | **12.8 ms** | **33.5× slower** |
| **400 Gbps InfiniBand / RoCE Ethernet** | **50 GB/s** | **25.6 ms** | **67.0× slower** |

Before accounting for switch serialization, packet headers, or network queueing, a 400 Gbps cable is **67× slower** than local HBM3. Without layer-by-layer streaming over Remote Direct Memory Access (RDMA) or NVLink, KV transfer delay can erase the latency savings of disaggregation.

### Why 4: Why is Attention-FFN Disaggregation (AFD) across mixed chips even harder than Prefill-Decode splitting?
Prefill-Decode splitting transfers the KV cache **once per user request** (at the boundary between Reading and Writing). By contrast, a 70B to 671B language model contains **60 to 80 sequential transformer layers**, each alternating between an Attention block and an FFN/MoE block.

Splitting Attention onto 2 NVIDIA H100 chips and FFN onto 24 d-Matrix Corsair cards requires shipping hidden-state activation vectors across the inter-chip network **twice per layer—120 to 160 network hops for every single generated token**:
$$\text{80 layers} \times 2\text{ hops/layer} \times 15\text{ }\mu\text{s/hop} = \mathbf{2.4\text{ milliseconds of pure link delay per token}}$$
Unless micro-batch execution overlaps network transit for batch A with matrix arithmetic for batch B, inter-chip hop latency becomes the dominant wall.

### Why 5: Why do mixed-chip disaggregated clusters remain operationally hard for enterprises to deploy?
Heterogeneous serving introduces four compounding operational costs:
1. **Dynamic Ratio Drift:** At 9:00 AM, users may submit long document-analysis prompts (heavy Reading, light Writing), saturating the Prefill pool while Decode chips sit idle; at 2:00 PM, coding agents may generate multi-file outputs (light Reading, heavy Writing), inverting the bottleneck. Static hardware ratios waste capacity unless pools rebalance dynamically.
2. **Cross-Silicon Numeric Parity:** Different chip vendors implement FP8, BF16, and INT8 rounding and accumulation order slightly differently, risking subtle probability drift unless every deployment is audited against 32-bit reference math checks.
3. **Fault Blast Radius:** When one active request spans 2 Attention GPUs and 24 FFN cards (or 320 Expert-Parallel GPUs in DeepSeek-V3), a single card fault stalls the synchronized step unless sub-second circuit breakers and hot-standby replicas are wired into the control plane.
4. **Driver & Firmware Fragmentation:** Operating two or more vendor software stacks doubles kernel validation, security patching, and spare-parts inventory.

---

## 3. State of the Art (2024–2026 Research & Industry)

- **DistServe (Zhong et al., OSDI 2024):** Formulated the mathematical placement solver that assigns independent tensor-parallelism degrees to Prefill and Decode clusters—showing that higher tensor parallelism lowers Prefill TTFT while lower tensor parallelism with more replicas maximizes Decode throughput per dollar.
- **Splitwise (Patel et al., ISCA 2024, Microsoft Research & University of Washington):** Demonstrated heterogeneous hardware pairing—running compute-bound prompts on NVIDIA H100 nodes and bandwidth-bound generation on lower-cost A100/H100 pools while streaming KV caches layer-by-layer over InfiniBand RDMA so transfer overlaps with remaining prefill layers.
- **Mooncake (Qin et al., FAST 2025, Moonshot AI):** Extended disaggregation into a **KVCache-centric serving design** that pools distributed CPU DRAM and NVMe SSD across the cluster as a shared prefix store, reusing previously computed system prompts and documents across users instead of recomputing them.
- **DeepSeek-V3 / R1 Serving Architecture (DeepSeek-AI, 2025):** Attacked both the KV transfer wall and the MoE memory wall simultaneously:
  - **Multi-head Latent Attention (MLA)** projects keys and values into a compact low-rank latent vector, shrinking KV memory and network bytes by **~93%** compared to standard multi-head attention.
  - **Large-Scale Expert Parallelism (EP32 Prefill / EP144–EP320 Decode)** spreads 256 routed experts across 144 to 320 H800 GPUs (just 1–2 experts per GPU), multiplying aggregate HBM bandwidth across 40 nodes while hiding InfiniBand all-to-all dispatch latency behind **dual micro-batch overlap** and custom DeepEP RDMA kernels.
- **d-Matrix Attention-FFN Disaggregation (2026):** Demonstrated heterogeneous mixed-vendor AFD pairing **2 NVIDIA H100 GPUs** (high-capacity HBM3 for Attention and long KV caches) with **24 d-Matrix Corsair cards** (digital in-memory compute chiplets with high local SRAM bandwidth for FFN/MoE weights), scaling across 20B to 120B parameter models at **2× generation speed** over GPU-only baselines while lowering total watts per token.
- **NVIDIA Blackwell NVL72 + Dynamo (2025–2026):** Links 72 Blackwell GPUs inside one liquid-cooled rack over NVLink copper backplanes delivering **1.8 TB/s bidirectional per GPU (130 TB/s aggregate)**, turning an entire 72-GPU rack into a single low-latency domain for disaggregated Prefill, Decode, and large-scale EP without hitting 400G Ethernet bottlenecks.

---

## 4. Competing Approaches & Exact Trade-Offs Table

| Strategy | Hardware Setup | Key Advantage | Primary Bottleneck / Risk | Best Fit |
| --- | --- | --- | --- | --- |
| **Colocated Continuous Batching (vLLM / SGLang)** | Single uniform GPU pool | Zero KV network transfer; simplest operations and scheduling | Severe TTFT vs. TPOT interference when long prompts arrive | Small deployments (<8 GPUs) or unpredictable bursty user load |
| **Homogeneous Prefill-Decode Split (DistServe / NVL72)** | Dedicated Prefill GPUs + Decode GPUs of same vendor | Eliminates interference; independent parallelism tuning per phase | Still pays full GPU price for idle multipliers on Decode pool | Large-scale uniform GPU clusters with strict latency SLAs |
| **Heterogeneous Prefill-Decode Split (Splitwise)** | High-FLOPS GPUs (Prefill) + High-BW/Lower-Cost chips (Decode) | 20%–40% lower hardware cost per token at matched latency | Static pool ratio can mismatch shifting prompt-to-output request mixes | High-volume SaaS workloads with predictable prompt/reply ratios |
| **Attention-FFN Disaggregation (d-Matrix 2 H100 + 24 Corsair)** | High-capacity HBM GPUs (Attention) + SRAM-rich cards (FFN/MoE) | Matches each sub-layer to optimal memory type; 2× speed on 20B–120B | 120–160 inter-chip hops per token require microsecond deterministic links | Long-context enterprise serving and MoE inference at rack scale |
| **Large-Scale MoE Expert Parallelism (DeepSeek-V3 EP144–320)** | 144–320 GPUs holding 1–2 experts each + MLA KV compression | High aggregate HBM bandwidth and 14.8k–73.7k tok/s per node | Requires large minimum cluster size (18–40 nodes) and tight expert load balance | Frontier-scale public API providers serving millions of concurrent users |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Vendor-Neutral High-Speed Chip-to-Chip Links:** Inside an NVIDIA NVL72 rack, GPUs exchange KV caches and activations at 1,800 GB/s over proprietary NVLink. Across mixed vendors (for example, NVIDIA Attention GPUs talking to d-Matrix, AMD, or custom FFN cards), link speed drops down to PCIe Gen5/Gen6 (~64–128 GB/s) or 400G–800G Ethernet (~50–100 GB/s). **2027–2031 direction:** Open standards (**UALink 1.0/2.0** targeting 200G/lane scale-up links and **Ultra Ethernet Consortium**) aim to deliver sub-microsecond, coherent memory-level transfers across mixed vendors.
2. **Co-Packaged Glass Light Links (Optical Interconnects):** Copper twinax cables suffer severe electrical attenuation past ~2 meters at 224 Gbps per lane, physically confining NVL72-style scale-up domains to a single rack. Moving laser transceivers directly onto the chip package allows disaggregated Prefill, Decode, Attention, and FFN pools to span **multi-rack rows** at uniform microsecond latency without copper distance limits.
3. **Elastic Role-Switching Without Weight Reload Delays:** Today, converting a Prefill node into a Decode node (or reallocating Attention vs. FFN capacity during midday shifts in request mix) requires draining active KV caches and reloading weights. Shared disaggregated KV storage tiers and zero-copy RDMA migration are required so mixed-chip fleets adapt in seconds rather than hours.
4. **Automated Chip-Neutral Control Planes:** As enterprises combine H100/B200 GPUs with specialized FFN or Decode cards, hand-tuned static routing percentages go stale whenever latency or cloud pricing shifts. Production clusters increasingly depend on chip-neutral telemetry routers that score each pool live on wait time, error rate, and dollar cost per million tokens while verifying numeric parity across silicon types.

---

## 6. Worked Latency Budget: Colocated vs. Disaggregated Serving

Consider a production cluster serving a 70B FP8 model under two strict user-facing service targets:
- **Time-to-First-Token (TTFT):** $\le 500\text{ ms}$ on a 4,000-token prompt.
- **Time-Per-Output-Token (TPOT):** $\le 40\text{ ms}$ per streamed token ($\ge 25\text{ tokens/sec}$).

| Serving Layout | What Happens When a 4,000-Token Prompt Arrives | Typical TTFT | Typical TPOT (During Burst) | Hardware Utilization Profile |
| --- | --- | --- | --- | --- |
| **Colocated GPU Pool** | Prompt prefill preempts active writers for ~240 ms | ~260 ms | Spikes to **240–280 ms** (violates SLA) | Compute & wire phases fight on same silicon |
| **Homogeneous P/D Split (DistServe)** | Prefill GPU reads prompt; streams 1.28 GB KV over 800G RDMA (~13 ms) | ~275 ms | Steady **22–30 ms** (meets SLA) | Independent tensor parallelism per pool |
| **Heterogeneous AFD (2 H100 + 24 Corsair)** | H100 holds Attention/KV; 24 SRAM cards stream FFN weights locally | ~250 ms | **2× faster decode** (20B–120B) | Each sub-layer matched to ideal memory type |
| **DeepSeek-V3 EP144–320** | 32-GPU prefill + 144–320 GPU decode with 93% MLA KV compression | <300 ms | **<20 ms** at high batch | Aggregate HBM bandwidth scaled across 40 nodes |

---

## 7. Reference Physical Glossary (Plain English)

- **Prefill (Reading Phase):** Parallel processing of all tokens in the user's input prompt to build the initial KV cache and emit the first output token. Strictly compute-bound.
- **Decode (Writing Phase):** Sequential generation of each subsequent output token, reloading model weights and KV cache on every step. Strictly memory-bandwidth-bound.
- **Time-to-First-Token (TTFT):** Milliseconds elapsed from when the user presses send until the first word-piece appears on screen.
- **Time-Per-Output-Token (TPOT):** Average milliseconds between consecutive streamed word-pieces after the first token appears.
- **Attention-FFN Disaggregation (AFD):** Splitting each transformer layer across two different chip pools—high-capacity HBM chips for Attention/KV history and high-bandwidth SRAM chips for Feed-Forward / MoE weights.
- **Expert Parallelism (EP):** Placing different sparse Mixture-of-Experts sub-networks onto separate GPUs (e.g., EP144 or EP320) so each GPU stores only 1–2 experts in local HBM.
- **Multi-head Latent Attention (MLA):** Architectural compression introduced by DeepSeek that projects attention keys and values into a compact shared vector, cutting KV cache bytes by ~93%.
- **RDMA (Remote Direct Memory Access):** High-speed network transfer allowing one server's memory card to read/write another server's memory directly without waking the host CPU.

---

## 8. Practical Takeaways for Infrastructure & Architecture Teams

1. **Disaggregate Only Once Cluster Scale Justifies Link Overhead:**
   - Below 8 GPUs or without 400G–800G RDMA / NVLink, colocated chunked prefill remains simpler and avoids KV transfer penalties.
   - Above 16–32 GPUs under strict TTFT + TPOT SLAs, Prefill-Decode disaggregation pays back immediately by eliminating cross-phase stalls.
2. **Compress KV Cache Before Buying Faster Cables:**
   - Models with grouped-query attention or DeepSeek-style MLA cut KV transfer bytes by 8× to 14×, turning a 25 ms Ethernet copy into a <2 ms background transfer.
3. **Design for Heterogeneous Pools Without Vendor Lock-In:**
   - Pairing HBM-rich GPUs (Attention/Prefill) with high-bandwidth SRAM cards (FFN/Decode) aligns silicon cost with physical physics—provided a neutral control plane enforces 32-bit numeric parity and sub-second failover across mixed hardware.

---

## 9. Primary Sources & Citations

- **Zhong et al., "DistServe: Disaggregating Prefill and Decoding for Goodput-Optimized Large Language Model Serving" (USENIX OSDI, 2024):** Formalized prefill-decode interference and independent parallelism placement (up to 4.48×–7.4× higher request rate under strict SLAs).
- **Patel et al., "Splitwise: Efficient Generative LLM Inference Using Phase Splitting" (ACM/IEEE ISCA, 2024):** Microsoft Research & University of Washington heterogeneous phase splitting (1.4× throughput at 20% lower cost / 2.35× at equal budget).
- **Qin et al., "Mooncake: A KVCache-centric Disaggregated Architecture for LLM Serving" (USENIX FAST, 2025):** Distributed DRAM/SSD KV prefix caching for long-context serving.
- **DeepSeek-AI, "DeepSeek-V3 Technical Report & Inference System Overview" (2024–2025):** MLA 93% KV compression, EP32 prefill / EP144–EP320 decode across 40 H800 nodes, dual micro-batch all-to-all overlap.
- **d-Matrix Heterogeneous Attention-FFN Disaggregation Architecture Brief (2026):** 2 NVIDIA H100 GPUs paired with 24 d-Matrix Corsair digital in-memory cards achieving 2× decode speed scaling from 20B to 120B parameters.
