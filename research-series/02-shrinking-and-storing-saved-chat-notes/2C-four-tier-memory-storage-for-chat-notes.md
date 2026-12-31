# Volume 2C: Four-Tier Memory Storage Beats $40/GB Chip Memory Whenever Copying Is Faster Than Recalculating

**Series:** Inference North Star — Research Series · Volume 2 (Shrinking & Storing Saved Chat Notes)  
**Scope:** Disaggregated Saved-Notes Pools, Mooncake (FAST 2025), LMCache, NVIDIA Dynamo, Four-Tier Cost-vs.-Speed Physics, and the Copy-vs.-Recalculate Break-Even Rule  
**Status:** Publication Monograph (2024–2026 State of the Art + 2027–2031 Outlook)

---

## Storing Idle Chat Notes on $0.10/GB Flash Drives Costs 400× Less Than $40/GB Side Memory—and Beats Recalculating by Up to 144×

Even after shrinking saved chat notes by 93%–96% (Volume 2A) and reusing shared prompt beginnings (Volume 2B), an enterprise serving thousands of users builds terabytes of saved notes—far more than expensive stacked side memory can hold. Modern AI clusters therefore spread saved chat notes across **four nested storage tiers**—from **$350+/GB** fast on-chip memory down to **$0.10/GB** flash drives—governed by one exact arithmetic rule: **copy saved notes back onto the chip whenever copying takes less time than recalculating them from raw text**.

---

## Why Four Nested Storage Tiers Multiply Cluster Chat-Note Capacity by More Than 100×

Stacked side memory is the scarcest, priciest memory in an AI data center. An entire 8-GPU NVIDIA H100/H200 server holds `640 GB to 1.1 TB` of total stacked side memory, and fixed model weights immediately consume roughly half—leaving only `300–550 GB` for live saved chat notes. When thousands of employees pause 30–120 seconds between chat turns or run multi-hour coding agents, parking idle notes in `$40/GB` stacked side memory starves active users; throwing them away forces expensive `O(N^2)` re-reading on the next turn.

Production systems—led by **Moonshot AI's Mooncake** (serving Kimi, USENIX FAST 2025 Best Paper), **LMCache**, and **NVIDIA Dynamo**—pool idle server main memory and flash drives across the cluster into one **four-tier saved-notes store**.

### Four-Tier Storage Economics Show a 3,500× Price Spread From On-Chip Memory to Flash Drives

| Storage Tier | Literal Physical Medium | Cost Per GB | Typical Capacity | Effective Speed to Math Circuits | Job for Saved Chat Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 1 · On-Chip** | Fast 6-switch on-chip memory & registers | **~$350+ / GB** (chip area) | 50 MB – 256 MB / chip | 20,000 – 80,000 GB/s | Active attention tiles during live math |
| **Tier 2 · Side Memory** | Vertical stacked side memory beside the processor | **~$40 / GB** | 80 – 288 GB / chip | 3,350 – 8,000 GB/s | Live active-turn notes & hottest shared prefixes |
| **Tier 3 · Server RAM** | Host DDR5 server main memory (over mainboard slot) | **~$4 / GB** | 1 – 4 TB / server | **~55 GB/s** (Gen5 x16 direct transfer) | Warm multi-turn chats paused seconds to minutes |
| **Tier 4 · Flash Drives** | Local solid-state flash drives / cluster flash | **~$0.10 / GB** | 30 – 120 TB / server | **~10 GB/s** (per Gen5 flash drive) | Cold org-wide docs, codebases, hourly agent state |

- **Price spread:** Tier 4 flash drives cost **400× less per gigabyte** than Tier 2 stacked side memory (`$0.10/GB` vs. `$40/GB`) and **3,500× less** than Tier 1 fast on-chip memory.
- **Capacity spread:** One 8-GPU server with `2 TB` of server main memory and `64 TB` of flash expands saved-notes retention by **more than 100×** over free stacked side memory alone.

### The Exact Break-Even Rule: Copy Saved Notes Whenever Copy Time Beats Recalculate Time

Offloading and fetching saved notes from Tier 3 Server RAM or Tier 4 Flash drives pays off strictly when wire transfer finishes faster than re-reading the raw prompt text from scratch:

$$\text{Copy Time} = \frac{\text{Saved Note Bytes}}{\text{Tier Transfer Speed}} \;<\; \text{Recalculate Time} = \frac{\text{Prompt Reading Math Steps}}{\text{Effective Chip Math Speed}}$$

**Worked Production Arithmetic (70B-class model on 1× NVIDIA H100 at ~500 trillion effective math steps/sec):**
- Recalculating a **32,000-word** prompt takes roughly `4.6 quadrillion math steps` → **~9.2 seconds** on 1× H100 (or **~1.15 seconds** split across 8× H100s).
- **Case A — Standard 320 KB/word notes (`10.24 GB` total for 32,000 words):**
  - Copy from **Tier 3 Server RAM (`55 GB/s`)**: `10.24 GB ÷ 55 GB/s = 0.186 seconds` (**49× faster** than 1-GPU re-reading; **6.2× faster** than 8-GPU re-reading). **Clear win.**
  - Copy from **Tier 4 single flash drive (`10 GB/s`)**: `10.24 GB ÷ 10 GB/s = 1.024 seconds` (**9× faster** than 1-GPU re-reading; near break-even vs. 8-GPU re-reading unless striped across 4–8 drives for `40–80 GB/s`).
- **Case B — DeepSeek MLA Compact Notes (`~20 KB/word` → `0.64 GB` total for 32,000 words):**
  - Copy from **Tier 3 Server RAM (`55 GB/s`)**: `0.64 GB ÷ 55 GB/s = 0.012 seconds` (**12 milliseconds**—effectively instant).
  - Copy from **Tier 4 single flash drive (`10 GB/s`)**: `0.64 GB ÷ 10 GB/s = 0.064 seconds` (**64 milliseconds**—**144× faster** than 1-GPU re-reading and **18× faster** than 8-GPU re-reading).

### Break-Even Decision Table Shows MLA Compression Makes Even $0.10/GB Flash Win on Short Prompts

| Prompt Length | 1× H100 Re-Read | Std Notes (Tier 3 RAM) | Std Notes (Tier 4 Flash) | MLA Notes (Tier 3 RAM) | MLA Notes (Tier 4 Flash) | Scheduler Decision |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1,000 words** | ~280 ms | 5.8 ms | 32 ms | 0.4 ms | 2.0 ms | Copy from RAM; recalculate if flash queue `>200 ms` |
| **8,000 words** | ~2,300 ms | 46 ms | 256 ms | 2.9 ms | 16 ms | Copy from RAM or flash (strong win) |
| **32,000 words** | ~9,200 ms | 186 ms | 1,024 ms | 12 ms | 64 ms | Copy from RAM or flash (**up to 144× win** with MLA) |
| **128,000 words** | ~39,000 ms | 745 ms | 4,100 ms | 46 ms | 256 ms | Always copy; recalculating burns `>35s` of chip math |

**Compounding Synergy (2A × 2B × 2C):** Shrinking saved chat notes by 93%–96% (Volume 2A) does not only multiply chip memory capacity—it **multiplies the effective delivery speed of Server RAM and Flash drives by 15× to 25×**, dropping the Copy-vs.-Recalculate crossover down to short 1,500-to-2,000-word prompts even from `$0.10/GB` flash storage.

---

## Five Physical and Economic Walls That Break Naive Multi-Tier Note Offloading

### Why 1: Holding 10,000 Company Workspaces in $40/GB Side Memory Would Waste 1,250 Flagship GPUs

Stacked side memory requires expensive base wire bridge packaging (such as TSMC CoWoS) and vertical memory stacks costing `~$40/GB`. Keeping 10,000 enterprise users' 10 GB workspaces parked inside side memory would consume **100 terabytes of stacked memory**—over **1,250 NVIDIA H100 chips** burning power purely to hold idle text history.

### Why 2: Synchronous Loading Over 55 GB/s Mainboard Slots Freezes Every Live User on the Chip

A server mainboard Gen5 x16 slot moves `~55 GB/s` in real direct memory transfers (`64 GB/s` raw minus protocol overhead), and a single Gen5 flash drive moves `~10–14 GB/s`—**60× to 335× slower** than stacked side memory's `3,350 GB/s`. If serving software pauses the GPU while synchronously loading 10 GB from flash, every other active user on that chip stalls for a full second, breaking live streaming targets.

### Why 3: Standard Network Sockets Cap Cross-Server Note Transfers at 2–5 GB/s and Max Out Host CPUs

In split Reading/Writing clusters (like Mooncake), every finished prompt ships its saved notes over the network from a Reading chip to a Writing chip. Ordinary TCP/IP networking copies bytes through host processor buffers, topping out at `2–5 GB/s` while driving CPU load to 100%. Production pools require **400-gigabit direct memory-to-memory network copy** (`~45 GB/s` per network card) combined with asynchronous layer-by-layer streaming.

### Why 4: Writing Tiny 16-Word Pages Directly to Flash Triggers 40 ms Tail Spikes and Early Drive Wear

Dumping individual 16-word saved-note blocks onto solid-state flash drives creates millions of tiny random 4 KB–64 KB writes. Small random writes force internal flash garbage collection and **3×–5× write amplification**, spiking worst-case read latency from `0.1 ms` to `40+ ms` and wearing out flash cells within months. Production Tier 4 stores (**Mooncake Store**, **LMCache**, **DeepSeek 3FS**) pack pages into sequential **2 MB–64 MB slabs** using asynchronous direct disk I/O (`io_uring` or GPUDirect Storage).

### Why 5: Physics Enforces a Steep Speed-Versus-Dollar Frontier Requiring Layer-by-Layer Background Prefetching

Hardware physics forces a rigid **speed-versus-cost-per-byte ladder**: higher wire speed demands shorter, denser, hotter silicon paths (`$350+/GB` on-chip memory → `$40/GB` side memory → `$4/GB` server RAM → `$0.10/GB` flash). Because no single medium offers both 100 TB capacity and 3,350 GB/s speed, economical long-context serving depends on **layer-by-layer asynchronous prefetching**—pulling Layer `L+1` from `55 GB/s` RAM or `10 GB/s` flash in the background while the chip finishes math on Layer `L`, while strictly enforcing `Copy Time < Recalculate Time`.

---

## Six Production Tiered Storage Systems Proving 3×–10× Faster Long-Context Serving (2024–2026)

| System or Paper | Year | Core Innovation | Verified Production Metric |
| :--- | :--- | :--- | :--- |
| **Mooncake** (Qin et al., Moonshot AI / Kimi, USENIX FAST 2025 Best Paper) | 2024–2025 | Saved-notes-first split cluster pooling idle server RAM & flash across machines via direct memory links | **525% higher throughput** on long-context workloads; **75% more requests served** under strict wait targets |
| **LMCache** (UChicago / Tensormesh, vLLM & SGLang) | 2024–2026 | Modular multi-tier store (Side Memory → Server RAM → Local Flash → Cluster Store) with layer-overlapped loading | **3×–10× lower first-word wait** on multi-turn & search workloads; drop-in open connector |
| **NVIDIA Dynamo + NIXL** (NVIDIA GTC 2025–2026) | 2025–2026 | Split-serving control plane + unified transfer runtime spanning NVLink, direct network copy, mainboard slots, and flash | Zero-copy background transfers across side memory, Grace-Hopper chip-to-chip links (`900 GB/s`), server RAM, and flash |
| **SGLang HiCache (Hierarchical Prefix Tree)** | 2025–2026 | Extends the RadixAttention prefix tree directly from Tier 2 side memory into Tier 3 Server RAM and Tier 4 Flash | Expands usable prefix capacity **10×–30×** per server via background write-through & prefetch |
| **DeepSeek 3FS (Fire-Flyer File System)** | Feb 2025 | Open-source distributed flash file system built on direct memory networking + `io_uring` for saved notes & checkpoints | **6.6 terabytes/sec aggregate read speed** across 180 storage servers; makes flash racks practical Tier 4 pools |
| **CachedAttention / InfiniGen** (USENIX ATC / OSDI 2024) | 2024 | Layer-by-layer asynchronous prefetching overlapping mainboard slot transfer with prior layer math | Hides **>80%** of Tier 3 Server RAM copy delay on resumed multi-turn chats |

### Three Non-Negotiable Engineering Rules for Four-Tier Saved-Notes Pools

- **Lock Tier 3 Server RAM in pinned host memory (`cudaHostAlloc`):** Lets mainboard direct transfers stream asynchronously without CPU page-fault pauses.
- **Batch Tier 4 flash writes into 2 MB–64 MB sequential slabs:** Eliminates random-write flash garbage collection and preserves drive lifespan.
- **Enforce live admission gates:** Skip Tier 4 fetching whenever `Saved Note Bytes ÷ Live Flash Speed ≥ Estimated Re-Read Time` so busy drives never hurt user wait time.

---

## Five Storage Architectures Compared on Cost Per GB, Break-Even Length, and Complexity

| Storage Setup | Cost Per GB | Effective Transfer Speed | Capacity Per 8-GPU Server | Break-Even Prompt Length (MLA vs. Std Notes) | Operational Complexity |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Tier 2 Only (Side Memory Only)** | ~$40 / GB | 3,350 – 8,000 GB/s | 300 – 550 GB free | Immediate (0 ms copy) | Low; wastes heavy re-reading math whenever prefixes evict |
| **Tier 2 + Tier 3 (Side Memory + Server RAM)** | ~$4 / GB | ~55 GB/s (Gen5 slot) / ~450 GB/s (Grace-Hopper link) | 1 – 4 TB | `>512 words` (MLA) / `>4,000 words` (Std) | Medium; requires pinned host buffers & background transfer streams |
| **Tier 2 + 3 + 4 (Local Flash Tier)** | ~$0.10 / GB | 10 GB/s (1 drive) – 80 GB/s (8-drive stripe) | 30 – 120 TB | `>1,500 words` (MLA) / `>16,000 words` (Std) | Medium-High; needs sequential slabs + `io_uring`/GPUDirect Storage |
| **Cluster-Wide Pool (Mooncake / 3FS)** | $0.10 – $4 / GB | 50 – 400 GB/s aggregate (direct network) | Petabyte-scale | `>2,000 words` across entire fleet | High; requires direct-memory switches, global index & prefix router |
| **Always Recalculate (Stateless)** | $0 storage | N/A | Unlimited | Never copies; pays full `O(N^2)` re-read every turn | Low; **3×–10× worse** first-word wait & chip cost on agent loops |

---

## Four Unsolved Tiered-Memory Problems Shaping 2027–2031 AI Clusters

1. **Predicting Which Saved Notes Will Return (Beyond Simple Least-Recently-Used Eviction):** Today's tiered stores demote blocks strictly by last-used timestamp. Real coding agents work in loops—re-reading the same repository every 4 minutes while running test suites. Learned eviction schedulers scoring each block by `(recalculate_cost ÷ byte_size) × predicted_return_probability` are still maturing in live clusters.
2. **Hardware-Encrypted Per-Customer Tiered Pools:** Moving saved chat notes off volatile GPU side memory onto shared server RAM and persistent flash drives widens compliance risk for healthcare, banking, and defense tenants. Between 2027 and 2029, enterprise pools will standardize on **per-customer 256-bit hardware encryption in transit and at rest**, paired with short-lived session keys shredded automatically on expiration so unencrypted customer notes never touch shared RAM or flash.
3. **Rack-Scale Shared Memory Blades (Tier 2.5 at ~$5–$8/GB, 2027–2029):** Next-generation cache-coherent **shared memory bridge cables** (Compute Express Link 3.0/3.1) let racks of AI chips plug straight into shared DDR5 memory blades (`64–128 GB/s` per link, sub-microsecond access) without burning host CPU sockets or network packet overhead—filling the wide gap between `$40/GB` side memory and `$4/GB` host RAM.
4. **Glass Light Links Turning an Entire Data-Center Row Into One Flat Memory Pool (2028–2031):** Because copper mainboard and network cables hit signal-loss and heat limits past 2 meters, **co-packaged laser glass links** will wire compute trays directly to shared memory blades at `1.6–3.2 terabits/sec` per optical module with ~5× lower electricity per bit—creating one flat, low-latency saved-notes pool for 10-million-word enterprise agents.
