# Volume 1B: Splitting Reading From Writing Across Mixed Chips Doubles Speed and Cuts Wasted Silicon

**Series:** Sense-to-Silicon Research Monographs — Volume 1 (Moving Numbers Across Copper Wires & Splitting Chips by Job)  
**Scope:** Separating prompt reading from answer writing, splitting attention from feed-forward math across mixed vendors, and large-scale sparse-expert clusters (2024–2026)  
**Focus:** Math-limited vs. wire-limited phase separation, network transfer physics for saved chat notes, mixed-vendor sub-layer splitting, and 320-chip expert clusters

---

## Reading a Prompt and Writing a Reply Are Physically Opposite Jobs—Putting Them on One Chip Wrecks Both

Reading a user's prompt and writing an AI reply push a chip in opposite physical directions: reading puts **over 90% of the math circuits to work at once**, while writing leaves **99% of those same math circuits idle** waiting on copper memory wires. Forcing one uniform pool of chips to do both jobs causes incoming long prompts to freeze every active user's streaming reply. Splitting reading from writing—and even splitting sub-layers inside a single answer across two different chip types—doubles generation speed and cuts wasted hardware cost.

---

## Why Reading Saturates Math Circuits at 2,000 Steps/Byte While Writing Starves Them at 1 Step/Byte

Every time a user sends a prompt to a language model, the server executes two sequential stages with opposite electrical behavior:

1. **Reading the Prompt (Prefill):** The chip ingests all input word-pieces (for example, 4,000 word-pieces of a contract or code file) **in parallel** in one sweep. Because every model number loaded from stacked side memory is multiplied across 4,000 word-pieces at once, math intensity exceeds **2,000 math steps per byte**—far above the 295:1 balance point of an NVIDIA H100. Reading is strictly **math-limited**: it keeps >90% of multipliers busy and runs faster on chips with high raw math speed.
2. **Writing the Reply (Decode):** Once the first output word-piece appears, the chip writes every remaining word-piece **one at a time**, reloading all model numbers plus the growing saved chat notes for every single step. Math intensity plunges to **~1 math step per byte** for one user (or 10–60 under moderate user grouping). Writing is strictly **wire-limited**: it fills >90% of copper memory wire capacity while leaving math circuits below 5%–15% active.

Running both Reading and Writing on the same shared pool of chips creates severe **cross-job interference**:
- One arriving 8,000-word prompt grabs 200–500 milliseconds of continuous matrix math, freezing every active user on that chip who is waiting for their next streamed word.
- Slicing incoming prompt reads into tiny pieces to protect active writers stretches **first-word wait time**, leaving new users staring at a blank screen.

### Even Inside One Writing Step, Two Back-to-Back Sub-Layers Need Completely Different Memory

Inside every single layer of a language model during Writing, the math splits into **two physically distinct halves**:
- **Attention (Looking Back at Saved Chat Notes):** Compares the new word-piece against every prior word-piece's saved notes. Attention demands **large memory capacity** (growing with conversation length and concurrent users) and does tiny calculations with almost zero reuse of fetched bytes.
- **Feed-Forward / Sparse Experts (Applying Stored Knowledge):** Multiplies the word-piece against large fixed model weight tables. When grouped across many users, this step reuses weights heavily and speeds up directly with **ultra-fast local on-chip memory** and dense matrix math.

Four real 2024–2026 systems proved that splitting these opposite jobs across dedicated or mixed chips delivers large speed and cost gains:

| Production System or Paper | Where the Job Is Split | Exact Hardware Setup | Published Measured Result |
| --- | --- | --- | --- |
| **DistServe (OSDI 2024)** | Separate Reading and Writing chip pools | Uniform NVIDIA A100 / H100 clusters | **Up to 4.48×–7.4× higher user request rate** meeting strict wait-time targets |
| **Splitwise (ISCA 2024)** | Math-heavy Reading chips + Wire/Cost-optimized Writing chips | Mixed NVIDIA H100 (Reading) + A100/H100 (Writing) | **1.4× higher throughput at 20% lower cost** (or **2.35× throughput** at equal power/cost) |
| **d-Matrix Mixed-Chip Split (2026)** | Attention on GPU + Feed-Forward on fast on-chip memory cards | **2 NVIDIA H100 GPUs + 24 d-Matrix Corsair cards** | **2× faster word writing** scaling from **20B to 120B** models with lower rack watts |
| **DeepSeek-V3 Production (2025)** | Separate Reading (32-chip) & Writing (**144 to 320-chip**) sparse-expert pools | 40 servers × 8 NVIDIA H800 chips (320 chips for writing) | **14,800–73,700 word-pieces/sec per server** with **93% smaller saved chat notes** |

---

## Five Physical and Operational Walls That Make Splitting Jobs Across Chips Hard

### Why 1: A Fixed 858 mm² Chip Area Cannot Match Both 2,000:1 Reading and 10:1 Writing Simultaneously

Because chip lithography caps silicon area at `858 mm²`, every square millimeter spent on extra multiply-add circuits speeds up Reading but sits electrically idle during Writing. Every square millimeter spent on memory controllers, copper edge pins, or fast 6-switch on-chip memory speeds up Writing but starves Reading. No single fixed chip layout can hit peak efficiency on both phases at once.

### Why 2: Splitting Reading and Writing Forces Gigabytes of Saved Chat Notes Across Network Cables

Once a Reading chip finishes ingesting a user's prompt, it holds the freshly built **saved chat notes**—tens to thousands of megabytes of intermediate numbers describing every word in that prompt. On a standard 70-billion-number model (~320 kilobytes per word-piece at 2 bytes per number), a 4,000-word prompt creates **~1.28 GB of saved notes** (and a 32,000-word prompt creates **~10.2 GB**). The separate Writing chip cannot write word #2 until that entire block of saved notes physically crosses the network.

### Why 3: Standard Data-Center Network Cables Are 33× to 67× Slower Than Local Stacked Side Memory

Compare the literal byte speeds of local stacked side memory against inter-chip and server network cables:

| Physical Wire or Cable | One-Way Transfer Speed | Time to Copy 1.28 GB of Saved Notes | Slowdown vs. Local Side Memory |
| --- | --- | --- | --- |
| **Local Stacked Side Memory (inside NVIDIA H100)** | **3,350 GB/s** | **0.38 milliseconds** | **1× (baseline)** |
| **NVIDIA NVLink 5 Copper Backplane (Blackwell NVL72)** | **900 GB/s** (`1,800 GB/s` two-way) | **1.42 milliseconds** | **3.7× slower** |
| **800-Gigabit Data-Center Cable** | **100 GB/s** | **12.8 milliseconds** | **33.5× slower** |
| **400-Gigabit Data-Center Cable** | **50 GB/s** | **25.6 milliseconds** | **67.0× slower** |

Even before counting switch delays or network queues, a 400-gigabit cable is **67× slower** than local stacked side memory. Unless the software streams saved notes layer-by-layer using **direct memory-to-memory network copy** (bypassing the host processor) or NVLink, network copy time can wipe out the speed gain of splitting chips.

### Why 4: Splitting Attention and Feed-Forward Inside Each Layer Triggers 120 to 160 Network Hops Per Word

Splitting Reading from Writing copies saved chat notes **once per user prompt**. By contrast, a 70-billion to 671-billion-number model contains **60 to 80 stacked layers**, each alternating between an Attention block and a Feed-Forward block.

Placing Attention on 2 NVIDIA H100 chips and Feed-Forward on 24 d-Matrix Corsair cards means shipping intermediate numbers across the inter-chip link **twice per layer—120 to 160 network hops for every single generated word**:

`80 layers × 2 hops per layer × 15 microseconds per hop = 2.4 milliseconds of pure wire transit per word`

Unless the serving engine runs two small user batches back-to-back—overlapping network transit for Group A with math execution for Group B—pure hop delay dominates total writing time.

### Why 5: Mixed-Chip Fleets Suffer Ratio Drift, Rounding Drift, Bigger Fault Blast Radius, and Double Driver Work

Running specialized Reading, Writing, Attention, and Feed-Forward pools adds four real-world operational costs:

1. **Shifting Daytime Ratios:** At 9:00 AM, users upload long documents (heavy Reading, light Writing), saturating Reading chips while Writing chips sit idle; at 2:00 PM, coding agents generate long multi-file outputs (light Reading, heavy Writing), flipping the choke point. Static hardware splits waste money unless roles rebalance dynamically.
2. **Cross-Vendor Rounding Differences:** Different chipmakers round 8-bit and 16-bit numbers in slightly different accumulation orders, risking subtle answer drift unless every deployment passes automated 32-bit reference math checks.
3. **Wider Hardware Fault Blast Radius:** When one active user request spans 2 Attention GPUs and 24 Feed-Forward cards (or 320 sparse-expert GPUs in DeepSeek-V3), one failing card stalls the entire synchronized step unless sub-second circuit breakers and hot-standby spares are wired in.
4. **Double Software Maintenance:** Operating two or more chip vendors doubles driver qualification, security patching, and spare-parts inventory.

---

## Six Production Systems (2024–2026) That Proved Split-Chip Serving Works at Scale

- **DistServe (Zhong et al., OSDI 2024):** Built the mathematical placement solver that assigns different chip-splitting layouts to Reading and Writing pools—proving that splitting one prompt across many chips cuts first-word wait time during Reading, while running more independent copies maximizes Writing throughput per dollar.
- **Splitwise (Patel et al., ISCA 2024, Microsoft Research & University of Washington):** Paired math-heavy NVIDIA H100 servers for Reading with lower-cost A100/H100 pools for Writing, streaming saved chat notes layer-by-layer over direct memory-to-memory network links so transfer finishes before Reading even ends.
- **Mooncake (Qin et al., FAST 2025, Moonshot AI):** Turned disaggregated serving into a cluster-wide saved-notes pool across server main memory and flash drives so repeated instructions and documents are reused across users instead of re-read.
- **DeepSeek-V3 & R1 Serving Architecture (DeepSeek-AI, 2025):** Attacked both the saved-notes network wall and the model-weight wire wall at once:
  - **Compact Latent Saved Notes (MLA)** shrinks saved chat notes and network copy bytes by **~93%** compared to standard attention.
  - **Large-Scale Sparse-Expert Splitting (32 Reading chips / 144–320 Writing chips)** spreads 256 routed sub-networks across 144 to 320 NVIDIA H800 chips (just 1–2 sub-networks per chip), multiplying total stacked side-memory wire speed across 40 servers while hiding network transit behind **dual micro-batch overlap**.
- **d-Matrix Mixed-Chip Attention / Feed-Forward Split (2026):** Paired **2 NVIDIA H100 GPUs** (holding large Attention saved chat notes in stacked side memory) with **24 d-Matrix Corsair cards** (digital in-memory compute chiplets holding Feed-Forward weights in ultra-fast local memory), delivering **2× faster word writing** across 20B to 120B models at lower rack electricity than GPU-only racks.
- **NVIDIA Blackwell NVL72 + Dynamo (2025–2026):** Links 72 Blackwell chips inside one liquid-cooled rack over copper NVLink backplanes delivering **1,800 GB/s two-way per chip (`130 TB/s` total)**, turning an entire 72-chip rack into one low-latency domain for split Reading, Writing, and sparse-expert routing without hitting 400-gigabit Ethernet slowdowns.

---

## Five Cluster Layouts Compared Side-by-Side on Speed, Cost, and Operational Risk

| Cluster Layout | Physical Hardware Setup | Primary Gain | Main Limit or Risk | Best Production Fit |
| --- | --- | --- | --- | --- |
| **Shared Uniform Pool (vLLM / SGLang)** | One uniform GPU pool doing both jobs | Zero saved-notes network copy; simplest operations | Long prompts freeze active writers' streaming words | Small clusters (`<8` chips) or unpredictable bursts |
| **Same-Vendor Reading / Writing Split (DistServe / NVL72)** | Dedicated Reading chips + Writing chips from one vendor | Zero cross-phase stalls; independent parallelism tuning | Still pays full flagship chip price for idle Writing multipliers | Large uniform clusters with strict user wait-time targets |
| **Mixed-Tier Reading / Writing Split (Splitwise)** | High-math chips (Reading) + Wire/cost-optimized chips (Writing) | **20%–40% lower hardware cost** per word at matched speed | Static pool ratio can mismatch shifting prompt/reply mixes | High-volume business apps with steady prompt/reply ratios |
| **Mixed-Vendor Sub-Layer Split (2 H100 + 24 d-Matrix Corsair)** | High-capacity side-memory GPUs (Attention) + fast on-chip memory cards (Feed-Forward) | Matches each sub-layer to its ideal memory; **2× speed** on 20B–120B | 120–160 inter-chip hops/word demand microsecond links | Long-context enterprise serving and rack-scale sparse models |
| **320-Chip Sparse-Expert Split (DeepSeek-V3)** | 144–320 chips holding 1–2 experts each + 93% smaller saved notes | Huge combined side-memory wire speed; **14.8k–73.7k word-pieces/sec per server** | Needs large minimum cluster (18–40 servers) and tight load balance | Frontier public services serving millions of active users |

---

## What Happens to a 4,000-Word Prompt Burst Under Four Real Serving Layouts

Consider a live cluster serving a 70-billion-number (1-byte weight) model under two strict user experience targets:
- **First-Word Wait Time:** `≤ 500 milliseconds` on a 4,000-word prompt.
- **Gap Between Streamed Words:** `≤ 40 milliseconds` per word-piece (`≥ 25 word-pieces/sec`).

| Serving Layout | Physical Behavior When a 4,000-Word Prompt Arrives | Typical First-Word Wait | Typical Word-to-Word Gap During Burst | What the Hardware Is Doing |
| --- | --- | --- | --- | --- |
| **Shared Uniform Pool** | Prompt reading stalls active writers for ~240 ms | ~260 ms | Spikes to **240–280 ms** (fails target) | Math-heavy and wire-heavy jobs fight on one chip |
| **Same-Vendor Reading / Writing Split (DistServe)** | Reading chip processes prompt; streams 1.28 GB notes over 800G direct link (~13 ms) | ~275 ms | Steady **22–30 ms** (passes target) | Independent parallelism tuned per phase |
| **Mixed-Vendor Sub-Layer Split (2 H100 + 24 Corsair)** | H100 holds Attention/notes; 24 fast-memory cards stream Feed-Forward locally | ~250 ms | **2× faster writing** (20B–120B) | Each sub-layer sits on its ideal memory medium |
| **DeepSeek-V3 144–320 Chip Split** | 32-chip Reading + 144–320 chip Writing with 93% smaller saved notes | `<300 ms` | **`<20 ms`** at high user count | Combined side-memory wire speed across 40 servers |

---

## Four Unsolved Interconnect and Control Problems Driving 2027–2031 Clusters

1. **Open High-Speed Links Between Different Chip Vendors:** Inside an NVIDIA NVL72 rack, chips trade saved notes at `1,800 GB/s` over proprietary NVLink. Across mixed vendors (for example, NVIDIA Attention GPUs talking to d-Matrix, AMD, or custom Feed-Forward cards), link speed drops to `64–128 GB/s` over server mainboard slots or `50–100 GB/s` over Ethernet. **2027–2031 direction:** Open standards (**UALink 1.0/2.0** and **Ultra Ethernet Consortium**) aim to deliver sub-microsecond direct memory transfers across mixed vendors.
2. **Glass Light Links Breaking the Single-Rack Copper Distance Limit:** Copper backplane cables lose electrical signal integrity past ~2 meters at 224 gigabits per second per lane, trapping NVL72-style domains inside one cabinet. Moving laser transceivers onto the chip package allows split Reading, Writing, Attention, and Feed-Forward pools to span **multi-rack rows** at uniform microsecond speed.
3. **Switching a Chip's Role in Seconds Instead of Hours:** Today, turning a Reading server into a Writing server when midday traffic shifts requires draining active conversations and reloading gigabytes of weights. Shared cluster memory tiers and zero-copy direct network migration are needed so fleets rebalance in seconds.
4. **Chip-Neutral Traffic Routers With Live Parity Checks:** As enterprises mix flagship GPUs with specialized Writing or Feed-Forward cards, hand-coded routing percentages go stale whenever cloud prices or latency shift. Modern clusters increasingly rely on vendor-neutral routers that score each pool live on wait time, error rate, and dollar cost per million words while verifying 32-bit math parity across silicon types.

---

## Three Practical Rules Before Splitting Any Production Cluster

1. **Do Not Split Below 8 Chips or Without Fast Direct Memory Links:**  
   - Below 8 chips, or on slow 100-gigabit Ethernet without direct memory-to-memory network copy, keeping both jobs on one pool with chunked prompt reading avoids network transfer penalties.  
   - Above 16–32 chips under strict user wait-time targets, splitting Reading from Writing pays back immediately by eliminating cross-phase freezes.
2. **Shrink Saved Chat Notes Before Buying Pricier Network Switches:**  
   - Models using grouped attention or DeepSeek-style compact latent notes cut saved-notes bytes by **8× to 14×**, turning a 25-millisecond network copy into a `<2 millisecond` background transfer.
3. **Keep Vendor-Neutral Control Over Mixed-Chip Pools:**  
   - Pairing large-memory GPUs (Attention/Reading) with fast on-chip memory cards (Feed-Forward/Writing) matches dollars to physics—provided a neutral control layer enforces 32-bit math parity and sub-second failover.

---

## Primary Evidence Behind Every Number in This Monograph

- **Zhong et al., "DistServe: Disaggregating Prefill and Decoding for Goodput-Optimized Large Language Model Serving" (USENIX OSDI, 2024):** Formalized reading-writing interference and independent parallelism placement (up to 4.48×–7.4× higher request rate under strict wait-time targets).
- **Patel et al., "Splitwise: Efficient Generative LLM Inference Using Phase Splitting" (ACM/IEEE ISCA, 2024):** Microsoft Research & University of Washington mixed-chip phase splitting (1.4× throughput at 20% lower cost / 2.35× at equal budget).
- **Qin et al., "Mooncake: A KVCache-centric Disaggregated Architecture for LLM Serving" (USENIX FAST, 2025):** Cluster-wide server memory and flash pooling for long-context serving.
- **DeepSeek-AI, "DeepSeek-V3 Technical Report & Inference System Overview" (2024–2025):** 93% saved-notes shrinkage, 32-chip Reading / 144–320 chip Writing across 40 NVIDIA H800 servers, dual micro-batch overlap.
- **d-Matrix Mixed-Chip Attention-FFN Split Architecture Brief (2026):** 2 NVIDIA H100 GPUs paired with 24 d-Matrix Corsair digital in-memory cards achieving 2× writing speed scaling from 20B to 120B parameters.
