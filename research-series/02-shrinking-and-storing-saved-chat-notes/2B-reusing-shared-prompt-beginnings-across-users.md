# Volume 2B: Reusing Shared Prompt Beginnings Skips 70%–90% of Re-Reading—If Strict Tenant Locks Block Timing Leaks

**Series:** Inference North Star — Research Series · Volume 2 (Shrinking & Storing Saved Chat Notes)  
**Scope:** PagedAttention, SGLang RadixAttention, vLLM Automatic Prefix Caching, Cache-Aware Cluster Routing, and Multi-Tenant Timing-Leak Isolation  
**Status:** Publication Monograph (2024–2026 State of the Art + 2027–2031 Outlook)

---

## Enterprises Repeat the Same Opening Pages 70%–90% of the Time—Saving Them Cuts Wait Time 5×–15×

Most business AI requests begin with the exact same multi-page company instructions, software code files, or compliance rules before asking a short new question at the end. Instead of forcing $40,000 chips to re-read and recalculate those identical opening pages for every single user, modern serving software stores the saved math notes in a branching prefix tree so subsequent requests jump straight to the new question—cutting first-word wait time by **5× to 15×**—provided strict per-customer cryptographic locks stop one company from timing whether another company's secret text is already cached.

---

## Why Re-Reading Identical Prompt Openings Burns 2.5 to 9 Seconds of Chip Math Per Request

In consumer chat demos, every user types a unique opening sentence. In real enterprise workloads—coding agents, customer-support copilots, legal contract reviewers, and multi-step tool workflows—**70% to 90% of all input word-pieces are repeated prompt beginnings**:

- **Multi-turn coding agents:** Turn 15 resends Turns 1 through 14 verbatim plus one new compiler error. Without prefix reuse, the server recalculates **93% of the conversation from scratch** on every single turn.
- **Shared company instructions & tool definitions:** A support copilot attaches the same 4,000-to-12,000-word rulebook, tool schemas, and grading examples to every employee request.
- **Shared codebases & financial filings:** Fifty engineers querying the same 80,000-word repository snapshot, or twenty analysts questioning the same 100-page annual filing, send identical opening pages followed by different 50-word questions.

Recomputing a 32,000-word shared beginning on a 70-billion-number model burns roughly **4.6 quadrillion math steps**—taking **2.5 to 9.0 seconds** on one NVIDIA H100 (depending on number precision) and stalling every active writing stream sharing that chip.

### Three Production Prefix-Reuse Designs That Eliminate Redundant Re-Reading (2023–2026)

1. **vLLM PagedAttention (SOSP 2023) & Automatic Prefix Caching:**  
   PagedAttention broke saved chat notes into fixed 16-word or 32-word memory blocks, cutting 60%–80% memory waste from pre-allocation fragmentation. Building on those pages, **vLLM Automatic Prefix Caching** assigns each completed block a chained digital fingerprint:
   - `block_hash[0] = Hash(namespace || words[0])`
   - `block_hash[i] = Hash(block_hash[i-1] || words[i])`
   - Because each word's saved notes depend strictly on all words before it, any incoming request with matching leading fingerprints points straight to the existing physical memory blocks in constant `O(1)` lookup time—cutting **first-word wait time by 5× to 15×** with zero duplicate memory.

2. **SGLang RadixAttention (NeurIPS 2024):**  
   Older engines wiped saved notes the instant a reply finished. SGLang keeps finished note pages inside an in-memory **branching prefix tree (Radix Tree)** where each branch holds a sequence of word-pieces linked to physical chip memory pages:
   - When a new prompt arrives, RadixAttention walks the tree from the root to grab the longest exact matching beginning.
   - If a new prompt branches off midway along a stored sequence, RadixAttention splits the branch in place without copying any memory tensors.
   - One structure unifies multi-turn chat, few-shot prompts, and tree-of-thought reasoning, evicting only the **least-recently-used** leaf branches when stacked side memory fills up.

3. **Prefix-Aware Cluster Routing:**  
   Local prefix caching breaks on multi-server fleets when a blind round-robin router sends Turn 2 to Server #7 while Turn 1's warm saved notes sit on Server #2. Modern routers (**SGLang Router**, **NVIDIA Dynamo**, **vLLM Production Stack**) track a lightweight cluster-wide map of active prefix trees and steer each prompt to the server holding the **highest matching prefix overlap**, capped by queue depth so one warm server never overloads.

### Sharing One Global Prefix Cache Across Customers Leaks Secrets Through a 33× Timing Gap

Reusing prompt beginnings *inside* one company cuts reading math by 70%–90%. Sharing one global prefix cache *across different customers* opens an immediate **confidential-data timing leak**:

- **The Setup:** Customer A (an investment bank) sends a confidential draft press release: *"Acme Corp agrees to acquire Beta Inc for $4.2B..."*. The cluster computes and caches those saved note blocks.
- **The Timing Probe:** Minutes later, Customer B (a rival trader) sends candidate guesses containing that exact sentence. On a shared global cache, Customer B gets a **55-millisecond** first-word wait time (cache hit) instead of a **1,850-millisecond** wait time (cache miss)—a **33× timing gap** proving another customer recently submitted that exact confidential text.
- **The Fail-Closed Fix:** Every block fingerprint must cryptographically lock in the verified customer ID, a secret per-customer salt, and the model version:  
  `key = SHA-256(tenant_id || secret_tenant_salt || model_rev || parent_hash || block_words)`
- **Zero-Fallback Rule:** If any request arrives without a verified `tenant_id`, the cache layer **fails closed**—skipping shared cache reads and writes completely instead of falling back to a global pool.

### Real Cluster Economics on a 32,000-Word System Prompt (1,000 Requests Per Hour)

| Cluster Setup | Prompt Words Re-Read / Hour | Typical First-Word Wait | Duplicate Copies in Side Memory | Cross-Customer Timing Leak |
| :--- | :--- | :--- | :--- | :--- |
| **No Prefix Reuse (Stateless)** | 32,000,000 words | ~2,400 ms | 1× (deleted after use) | Zero |
| **Round-Robin + Local Cache (16 GPUs)** | ~12,800,000 words (60% miss) | ~1,150 ms | 16× copies | Zero if tenant-salted |
| **Prefix-Aware Router + Tenant-Salted Tree** | **~1,600,000 words (95% hit)** | **~65 ms** | **1–2× copies** | **Zero (fail-closed)** |

---

## Five Physical and Security Walls That Break Naive Prefix Reuse at Cluster Scale

### Why 1: Blind Load Balancers Drop Cluster Cache Hit Rates Below 20% Across 64 GPUs

Standard web load balancers distribute requests round-robin without inspecting prompt text. Sending Turn 1, Turn 2, and Turn 3 of the same coding agent to three different servers forces every chip to store redundant copies of the same 20,000-word beginning, driving cluster hit rates below 20% and wasting terabytes of stacked side memory.

### Why 2: Copying a 10 GB Uncompressed Prefix Over 100-Gigabit Ethernet Takes a Full Second

Shipping a 10 GB uncompressed block of saved chat notes from Server #2 to Server #7 over standard 100-gigabit Ethernet (`~10 GB/s` real throughput) burns **1.0 full second** and clogs network cards and memory writes on both machines. Unless the cluster runs **400-gigabit direct memory-to-memory network copy** or shrinks saved notes 93% with MLA first (Volume 2A), cross-server copying costs nearly as much time as re-reading locally.

### Why 3: One Misaligned Token Boundary or Premature Eviction Breaks Block Sharing

Fixed 16-word or 32-word blocks suffer from **boundary misalignment**: if a company's shared system prompt ends at word 1,005 and the user's unique question starts at word 1,006, block #63 (`words 993–1,008`) mixes shared and private text and cannot be reused. Worse, evicting an upper prefix-tree node while active replies still point to its child branches corrupts live memory unless strict reference counters lock every active path.

### Why 4: A 10×–30× First-Word Latency Gap Acts as a High-Signal Side Channel Over Public Networks

Prompt reading math grows quadratically (`O(N^2)`) with uncached length, while a prefix cache hit skips reading in `O(1)` lookup time. That **10× to 30× timing difference** is trivially measurable over the ordinary public internet, letting an attacker confirm whether confidential deals, customer names, or proprietary code appeared in another customer's recent prompts (demonstrated in 2024–2025 timing-attack studies such as PromptPeek).

### Why 5: Trading Stateless Math for Shared Physical State Always Leaks Across Trust Boundaries Without Hard Isolation

Prefix reuse gains its 5×–15× speedup by replacing stateless recalculation with **shared physical state** in chip memory. Any shared physical resource whose hit speed and miss speed differ by an order of magnitude leaks private state across customer boundaries unless every lookup key, memory quota, and eviction boundary is cryptographically and physically isolated per customer.

---

## Six Production Systems and Benchmarks Defining Prefix Reuse (2023–2026)

| System or Paper | Year | Core Architecture | Verified Production Result |
| :--- | :--- | :--- | :--- |
| **vLLM PagedAttention & APC** (Kwon et al., SOSP; vLLM v0.4–v0.8) | 2023–2025 | Chained block fingerprints over paged virtual memory | `<4%` memory fragmentation; **5×–12× faster** first-word wait on repeated system prompts |
| **SGLang RadixAttention** (Zheng et al., NeurIPS 2024) | 2024–2026 | Branching prefix tree over saved note pages + LRU leaf eviction + cache-aware router | Up to **6.4× higher throughput** on multi-turn agents, tree search, and few-shot batches |
| **Commercial Prompt Caching APIs** (Anthropic, OpenAI, DeepSeek, Google) | 2024–2026 | Server-side prefix caching with explicit or automatic breakpoints | **50% to 90% price discount** on cached input words |
| **NVIDIA Dynamo Prefix-Aware Router** | 2025–2026 | Global cluster tree index tracking live blocks across Reading and Writing pools | Balances prefix overlap against server queue depth to prevent hot-node overload |
| **CacheBlend** (Yao et al., EuroSys 2025) | 2024–2025 | Recomputes only ~15% high-deviation words to stitch **out-of-order** retrieved chunks | Extends note reuse beyond strict beginnings to reordered search passages (**2×–3× faster** first-word wait) |
| **Fail-Closed Tenant-Salted Isolation** | 2024–2026 | Per-customer cryptographic salt + strict cross-tenant eviction fences | Closes timing leaks while keeping 100% same-company prefix reuse |

### Three Prompt-Engineering Rules That Protect Prefix Hit Rates in Production

- **End static system prompts cleanly on 16-word or 32-word multiples:** Prevents dynamic user words from dirtying the final shared block.
- **Put timestamps, request IDs, and user names at the very end of the prompt:** Placing a changing timestamp at word #1 breaks 100% of downstream block fingerprints.
- **Rotate per-customer salts on key revocation and enforce fail-closed lookups:** Missing or unverified customer credentials must bypass shared cache completely.

---

## Six Prefix-Reuse Strategies Compared on Flexibility, Scaling, and Privacy Risk

| Strategy | Matching Flexibility | Lookup Work | Cluster Scaling | Cross-Customer Privacy Risk | Best Real-World Fit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **No Prefix Reuse** | None (re-reads 100%) | Zero | Trivial (round-robin) | Zero (stateless) | Short, one-off consumer prompts with unique openings |
| **vLLM Fixed-Block Hash (APC)** | Exact prefixes aligned to 16–32 word blocks | `O(1)` hash per block | Strong with prefix-aware router | High if global; **Zero if tenant-salted** | Enterprise chatbots with fixed rulebooks & multi-turn chat |
| **SGLang RadixAttention Tree** | Variable-length exact prefixes + branching trees | `O(L)` tree walk | Strong with cache-aware router | High if global; **Zero if tenant-salted** | Coding agents, tool loops, tree-of-thought, batch grading |
| **Out-of-Order Chunk Fusion (CacheBlend)** | Arbitrary chunk order (recomputes ~10%–15% words) | Moderate (selective pass) | Complex (chunk index) | Medium-High (needs per-tenant chunk locks) | Document search where top retrieved passages shuffle per query |
| **Global Unsalted Prefix Pool** | Highest hit rate across all callers | `O(1)` | High | **CRITICAL (33× timing leak)** | **Never acceptable** for regulated or multi-tenant services |
| **Fail-Closed Tenant-Salted Tree** | Full reuse inside each customer org | `O(L)` + tenant hash | High with tenant-affinity routing | **Eliminated** (cryptographic fence) | Regulated enterprise SaaS (finance, healthcare, legal, code) |

---

## Four Unsolved Prefix-Reuse Problems Driving 2027–2031 Serving Engines

1. **Reusing Document Chunks in Any Order (Breaking Strict Prefix Dependency):** Today, changing a single word at position #50 of a 50,000-word prompt invalidates every downstream saved block because causal attention ties every word to all earlier words. Systems like CacheBlend (EuroSys 2025) and position-independent attention training aim to snap retrieved document chunks together in any order with `<5%` selective recomputation and zero accuracy loss.
2. **Live Hot-Prefix Cloning Versus Queue Waiting:** When 500 employees query the same 60,000-word company codebase cached on Server #4, strict prefix routing overloads Server #4 while Servers #1–#3 sit idle. Control software must decide in milliseconds when to clone a hot prefix over direct memory-to-memory links to a second server versus waiting briefly in Server #4's queue.
3. **Blocking Capacity-Eviction Side Channels (2027–2029):** Even with tenant-salted fingerprints, two customers sharing one physical stacked-memory pool can still leak *eviction* timing (an attacker floods memory with dummy prompts to push a victim's blocks out and watches the resulting latency jump). Regulated 2027–2031 deployments will enforce **hard per-customer memory quotas** paired with **encrypted per-customer memory pools** inside confidential hardware enclaves.
4. **One Open Saved-Notes Format Across Competing Engines and Chips:** Today, vLLM, SGLang, TensorRT-LLM, and proprietary engines store paged saved notes in incompatible memory layouts. Converging on an open, hardware-neutral block format (building on NVIDIA NIXL and LMCache) will let a prefix built on one vendor's Reading chip be reused straight on another vendor's Writing chip.
