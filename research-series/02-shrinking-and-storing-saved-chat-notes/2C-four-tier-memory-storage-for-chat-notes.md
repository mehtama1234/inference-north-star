# Volume 2C: Four-Tier Memory Storage for Saved Chat Notes

**Series:** Inference North Star — Research Series · Volume 2 (Shrinking & Storing Saved Chat Notes)  
**Scope:** Disaggregated KV-Cache Pools, Mooncake (FAST 2025), LMCache, NVIDIA Dynamo, Four-Tier Cost/Bandwidth Physics, and the Copy-vs.-Recalculate Break-Even Rule  
**Status:** Publication Monograph (2024–2026 State of the Art + 2027–2031 Outlook)

---

## In 15 Seconds (Zero Tech Background)

Even after shrinking saved chat notes and reusing shared prompt beginnings, an active company serving thousands of users generates terabytes of saved notes—far more than expensive chip memory can hold. Modern AI clusters therefore store those notes across four nested storage layers—from $350/GB on-chip memory down to $0.10/GB flash drives—and follow one strict arithmetic rule: copy saved notes back to the chip whenever copying is faster than recalculating them from scratch.

---

## 1. What Problem Is Being Solved

GPU High-Bandwidth Memory (HBM) is the scarcest and costliest memory medium in an AI data center. A full 8-GPU NVIDIA H100/H200 server provides `640 GB to 1.1 TB` of aggregate HBM, and fixed model weights immediately occupy roughly half of it—leaving only `300–550 GB` for live saved chat notes. When thousands of enterprise users pause 30–120 seconds between chat turns or run multi-hour coding agents, keeping dormant chat notes pinned in `$40/GB` HBM starves active users; evicting them forces expensive `O(N^2)` prefill recomputation on the next turn.

The production architecture—pioneered by **Moonshot AI's Mooncake** (serving Kimi, USENIX FAST 2025 Best Paper), **LMCache**, and **NVIDIA Dynamo**—treats the entire cluster's underutilized host RAM and flash drives as a **four-tier disaggregated KV-cache pool**.

### 1.1 Four-Tier Storage Economics & Bandwidth Physics

| Memory Tier | Physical Medium | Capital Cost / GB | Typical Capacity | Effective Bandwidth to Compute | Role for Saved Chat Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 1 · On-Chip** | GPU SRAM (L1/L2 / Registers) | **~$350+ / GB** (die area) | 50 MB – 256 MB / chip | 20,000 – 80,000 GB/s | Active FlashAttention / FlashMLA tile execution |
| **Tier 2 · Side Memory** | Stacked HBM3 / HBM3e | **~$40 / GB** | 80 – 288 GB / chip | 3,350 – 8,000 GB/s | Live active-turn KV blocks & hottest shared prefixes |
| **Tier 3 · Server RAM** | Host DDR5 DRAM (PCIe Gen5) | **~$4 / GB** | 1 – 4 TB / server | **~55 GB/s** (PCIe Gen5 x16 DMA) | Warm multi-turn sessions (seconds to minutes idle) |
| **Tier 4 · Flash Drives** | Local NVMe Gen5 SSD / Cluster Flash | **~$0.10 / GB** | 30 – 120 TB / server | **~10 GB/s** (per Gen5 NVMe drive) | Cold org-wide documents, codebases, hourly agent state |

- **Cost spread:** Tier 4 flash drives cost **400× less per gigabyte** than Tier 2 GPU HBM (`$0.10/GB` vs. `$40/GB`) and **3,500× less** than Tier 1 on-chip SRAM.
- **Capacity spread:** A single 8-GPU server with `2 TB` DDR5 RAM and `64 TB` NVMe flash expands KV retention capacity by **more than 100×** relative to free GPU HBM alone.

### 1.2 The Exact Break-Even Rule: Copy Time < Recalculate Time

Storing and fetching saved chat notes from Tier 3 Server RAM or Tier 4 Flash is only economically and physically superior when transfer time is strictly lower than recomputing prefill from raw text:

$$\text{Copy Time} = \frac{\text{Bytes}_{\text{KV}}}{\text{BW}_{\text{tier}}} \;<\; \text{Recalculate Time} = \frac{\text{FLOPs}_{\text{prefill}}}{\text{Compute}_{\text{effective}}}$$

**Worked Production Arithmetic (70B-class model on 1× H100 at ~500 TFLOP/s effective prefill):**
- Recomputing a **32,000-token** prompt requires roughly `2 × 70B × 32,000 + attention ≈ 4.6 × 10^15 FLOPs` → **~9.2 seconds** on 1× H100 (or **~1.15 seconds** across 8× H100 tensor-parallel).
- **Case A — Standard 320 KB/token KV (`10.24 GB` total for 32,000 tokens):**
  - Fetch from **Tier 3 Server RAM (`55 GB/s`)**: `10.24 GB ÷ 55 GB/s = 0.186 s` (**49× faster** than 1-GPU prefill; **6.2× faster** than 8-GPU prefill). **Clear win.**
  - Fetch from **Tier 4 single NVMe SSD (`10 GB/s`)**: `10.24 GB ÷ 10 GB/s = 1.024 s` (**9× faster** than 1-GPU prefill; near break-even vs. 8-GPU prefill unless striped across 4–8 NVMe drives for `40–80 GB/s`).
- **Case B — DeepSeek MLA Compressed KV (`~20 KB/token` → `0.64 GB` total for 32,000 tokens):**
  - Fetch from **Tier 3 Server RAM (`55 GB/s`)**: `0.64 GB ÷ 55 GB/s = 0.012 s` (**12 milliseconds** — virtually instantaneous).
  - Fetch from **Tier 4 single NVMe SSD (`10 GB/s`)**: `0.64 GB ÷ 10 GB/s = 0.064 s` (**64 milliseconds** — **18× faster** even than an 8-GPU prefill).

### 1.3 Break-Even Decision Matrix by Prompt Length & Compression

| Prompt Length | 1× H100 Prefill | Std KV (Tier 3 RAM) | Std KV (Tier 4 SSD) | MLA KV (Tier 3 RAM) | MLA KV (Tier 4 SSD) | Scheduler Action |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1,000 tokens** | ~280 ms | 5.8 ms | 32 ms | 0.4 ms | 2.0 ms | Copy from RAM; recompute if SSD queue > 200 ms |
| **8,000 tokens** | ~2,300 ms | 46 ms | 256 ms | 2.9 ms | 16 ms | Copy from RAM or SSD (strong win) |
| **32,000 tokens** | ~9,200 ms | 186 ms | 1,024 ms | 12 ms | 64 ms | Copy from RAM or SSD (up to 144× win with MLA) |
| **128,000 tokens** | ~39,000 ms | 745 ms | 4,100 ms | 46 ms | 256 ms | Always copy; recomputing wastes >35s of GPU compute |

**Compounding Synergy (2A × 2B × 2C):** Shrinking saved chat notes by 93%–96% (Volume 2A) does not only multiply HBM capacity—it **multiplies the effective transfer speed of Server RAM and Flash drives by 15×–25×**, pushing the Copy-vs.-Recalculate crossover down to short 1,500-to-2,000-token prompts even when reading from `$0.10/GB` flash storage.

---

## 2. Why It Is Physically & Economically Hard (The 5 Whys)

**Why 1 — Why can't every GPU simply keep all active company workspaces inside Tier 2 HBM?**  
Because HBM requires advanced 2.5D silicon interposer packaging (such as TSMC CoWoS) and stacked DRAM dies costing `~$40/GB`. Holding 10,000 enterprise users' 10 GB workspaces in HBM would require **100 TB of HBM**—more than 1,250 H100 GPUs dedicated purely to idle memory retention.

**Why 2 — Why does fetching saved notes from Server RAM or Flash stall active GPUs if implemented naively?**  
Because PCIe Gen5 x16 delivers `~55 GB/s` practical DMA throughput (`64 GB/s` theoretical minus protocol overhead), and a single Gen5 NVMe drive delivers `~10–14 GB/s`—**60× to 335× slower** than HBM3's `3,350 GB/s`. If a serving engine blocks GPU execution while synchronously loading 10 GB from disk, every other user on the chip freezes for a full second, violating Time-Between-Tokens (TBT) service guarantees.

**Why 3 — Why does cross-node KV pooling saturate standard data-center networks?**  
Because disaggregated clusters (such as Mooncake) run separate **Prefill nodes** and **Decode nodes**. Every completed prompt must ship its newly computed KV cache over the network from a Prefill GPU to a Decode GPU. Standard TCP/IP sockets copy bytes through host CPU buffers, saturating at `2–5 GB/s` and spiking CPU utilization to 100%. Production pools require **GPUDirect RDMA** (`400 Gbps` InfiniBand or RoCEv2, delivering `~45 GB/s` per NIC) and asynchronous layer-by-layer streaming.

**Why 4 — Why do flash drives degrade and exhibit severe tail-latency spikes under naive KV offloading?**  
Because writing individual 16-token KV pages creates millions of small, random 4 KB–64 KB writes. Random small writes trigger internal SSD garbage collection and 3×–5× write amplification, pushing p99 read latency from `0.1 ms` to `40+ ms` and exhausting flash endurance (DWPD) within months. Production Tier 4 stores (Mooncake Store, LMCache, DeepSeek 3FS) coalesce KV pages into sequential **2 MB–64 MB slabs** using asynchronous Direct I/O (`io_uring` or GPUDirect Storage).

**Why 5 — Root Physical & Economic Cause:**  
Hardware physics enforces a steep **bandwidth-versus-cost-per-byte frontier**: higher transfer speed demands shorter, denser, higher-power silicon interconnects (`$350+/GB` SRAM → `$40/GB` HBM → `$4/GB` DDR5 → `$0.10/GB` NAND flash). Because no single memory medium provides both 100 TB capacity and 3,350 GB/s speed, economic long-context serving requires **layer-wise asynchronous prefetching**—overlapping `55 GB/s` RAM or `10 GB/s` flash transfers for Layer `L+1` with GPU compute on Layer `L`, while strictly enforcing `Copy Time < Recalculate Time`.

---

## 3. State of the Art (2024–2026 Research & Industry)

| System / Paper | Year | Core Innovation | Verified Production Metric |
| :--- | :--- | :--- | :--- |
| **Mooncake** (Qin et al., Moonshot AI / Kimi, USENIX FAST 2025 Best Paper) | 2024–2025 | KV-cache-centric disaggregated architecture pooling idle CPU DRAM & SSDs across the cluster via RDMA | **525% higher throughput** on long-context workloads; **75% more requests served** under strict TTFT/TBT SLOs |
| **LMCache** (UChicago / Tensormesh, vLLM & SGLang integration) | 2024–2026 | Modular multi-tier KV store (HBM → CPU RAM → Local NVMe → distributed store) with layer-wise overlapped loading | **3×–10× lower TTFT** on multi-turn & RAG workloads; open-source drop-in storage connector |
| **NVIDIA Dynamo + NIXL** (NVIDIA GTC 2025–2026) | 2025–2026 | Disaggregated serving control plane + NVIDIA Inference Xfer runtime (`NIXL`) unifying NVLink, RDMA, PCIe, and GDS | Zero-copy asynchronous KV transfers across HBM, Grace-Hopper NVLink-C2C (`900 GB/s`), DDR5, and NVMe flash |
| **SGLang HiCache (Hierarchical Radix Cache)** | 2025–2026 | Extends RadixAttention tree cleanly from Tier 2 HBM into Tier 3 Host DRAM and Tier 4 Storage | Expands effective prefix cache capacity **10×–30×** per node with asynchronous write-through & prefetch |
| **DeepSeek 3FS (Fire-Flyer File System)** | Feb 2025 | Open-source high-throughput distributed NVMe SSD file system using RDMA + `io_uring` for KV caches & checkpoints | **6.6 TiB/s aggregate read throughput** across 180 storage nodes; makes flash clusters viable Tier 4 KV pools |
| **CachedAttention / InfiniGen** (USENIX ATC / OSDI 2024) | 2024 | Layer-by-layer asynchronous KV prefetching overlapping PCIe transfer with previous layer math | Hides >80% of Tier 3 RAM transfer latency during multi-turn conversation resume |

### Production Deployment Checklist for Four-Tier KV Pools
- **Use pinned host memory (`cudaHostAlloc`)** for Tier 3 DDR5 pools so PCIe Gen5 DMA runs asynchronously without CPU page-fault stalls.
- **Coalesce Tier 4 SSD writes into 2–64 MB sequential slabs** via `io_uring` or GPUDirect Storage to eliminate random-write SSD garbage-collection spikes.
- **Enforce dynamic admission control:** Reject offloading to Tier 4 when `Bytes_KV / Live_SSD_BW >= Estimated_Prefill_Time` so busy disks never degrade user TTFT.

---

## 4. Competing Approaches & Exact Trade-Offs

| Storage Architecture | Cost per GB | Effective Bandwidth | Capacity per 8-GPU Node | Break-Even Prompt Length (MLA vs. Standard KV) | Operational Complexity |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 2 Only (HBM-Only Serving)** | ~$40 / GB | 3,350 – 8,000 GB/s | 300 – 550 GB free | Immediate (0 ms copy) | Low; wastes heavy prefill compute whenever prefixes evict |
| **Tier 2 + Tier 3 (HBM + Host DDR5 RAM)** | ~$4 / GB | ~55 GB/s (PCIe 5) / ~450 GB/s (NVLink-C2C) | 1 – 4 TB | >512 tokens (MLA) / >4,000 tokens (Standard) | Medium; requires pinned host buffers & async DMA streams |
| **Tier 2 + 3 + 4 (Local NVMe Flash Tier)** | ~$0.10 / GB | 10 GB/s (1 drive) – 80 GB/s (8-drive RAID) | 30 – 120 TB | >1,500 tokens (MLA) / >16,000 tokens (Standard) | Medium-High; requires sequential slab layout + `io_uring`/GDS |
| **Cluster-Wide Disaggregated Pool (Mooncake / 3FS)** | $0.10 – $4 / GB | 50 – 400 GB/s aggregate (RDMA) | Petabyte-scale | >2,000 tokens across entire fleet | High; requires RDMA switches, global metadata index & KV router |
| **Always Recompute (Stateless Prefill)** | $0 storage | N/A | Unlimited | Never copies; pays full `O(N^2)` prefill every turn | Low; 3×–10× worse TTFT and GPU cost on multi-turn agent loads |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Cost-Aware Tier Placement & Eviction Prediction:**  
   Current tiered stores rely on simple LRU eviction to demote blocks from HBM to RAM and Flash. Real agentic workloads exhibit cyclical reuse (for example, a coding agent re-reading a repository every 4 minutes while running unit tests). Learned eviction policies that score each block by `(recompute_cost / byte_size) × predicted_reuse_probability` are still maturing in production schedulers.
2. **Encrypted Per-Customer Tiered Memory Pools:**  
   Offloading saved chat notes from volatile GPU HBM onto shared host DDR5 and persistent NVMe SSDs widens the compliance audit scope for healthcare (HIPAA), banking, and defense tenants. Between 2027 and 2029, enterprise KV stores will standardize on **per-tenant AES-GCM-256 hardware-accelerated encryption at rest and in transit**, paired with ephemeral session keys shredded automatically on TTL expiry so plaintext customer KV tensors never touch shared RAM or flash.
3. **CXL 3.x Pooled Memory Blades (2027–2029):**  
   Compute Express Link (CXL 3.0/3.1) enables racks of AI accelerators to attach directly to shared, cache-coherent DDR5 memory blades (`64–128 GB/s` per x16 link, sub-microsecond access) without burning host CPU sockets or network serialization—creating a rack-scale **Tier 2.5** at `~$5–$8/GB`.
4. **Co-Packaged Optical Memory Pooling (2028–2031):**  
   Because copper PCIe and InfiniBand cables hit signal-integrity and power limits beyond 2 meters, **co-packaged optics (CPO)** will link compute trays directly to disaggregated memory blades at `1.6–3.2 Tbps` per optical module with ~5× lower energy per bit—turning an entire data-center row's RAM into one flat, low-latency KV-cache pool for 10-million-token enterprise agents.
