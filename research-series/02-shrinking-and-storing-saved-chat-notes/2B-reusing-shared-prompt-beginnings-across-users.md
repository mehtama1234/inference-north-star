# Volume 2B: Reusing Shared Prompt Beginnings Across Users

**Series:** Inference North Star — Research Series · Volume 2 (Shrinking & Storing Saved Chat Notes)  
**Scope:** PagedAttention, RadixAttention (SGLang), Automatic Prefix Caching (vLLM), Prefix-Aware Routing, and Multi-Tenant Timing Side-Channel Isolation  
**Status:** Publication Monograph (2024–2026 State of the Art + 2027–2031 Outlook)

---

## In 15 Seconds (Zero Tech Background)

Most business AI requests begin with the exact same multi-page instructions, software code files, or policy rules before asking a short new question at the end. Instead of forcing chips to re-read and recalculate those identical opening pages for every single user, modern serving software stores the saved math notes in a branching prefix tree so subsequent requests skip straight to the new question—provided strict per-customer locks prevent one company from detecting another company's cached text.

---

## 1. What Problem Is Being Solved

In consumer chat demos, every user types a unique opening sentence. In production enterprise workloads—autonomous coding agents, customer-support copilots, legal document reviewers, and multi-turn tool-calling workflows—**70% to 90% of all input tokens are repeated prompt beginnings (prefixes)**:

- **Multi-turn agentic loops:** Turn 15 of a coding agent resends Turns 1 through 14 verbatim plus one new compiler error or tool output. Without prefix reuse, the server recomputes 93% of the conversation from scratch on every single turn.
- **Shared system prompts & tool schemas:** An enterprise support assistant sends a 4,000-to-12,000-token system prompt (company policy, JSON tool definitions, compliance rules, and few-shot grading rubrics) at the start of every API call across thousands of employees.
- **Shared repository & document context:** Fifty software engineers querying the same 80,000-token repository snapshot, or twenty financial analysts questioning the same 100-page 10-K filing, send identical opening tokens followed by different 50-word questions.

Recomputing a 32,000-token shared prefix on a 70B-class model requires roughly **`4.6 × 10^15` FLOPs**—taking **2.5 to 9.0 seconds** on a single NVIDIA H100 (depending on precision) and stalling every active decode stream sharing that GPU.

### 1.1 Three Production Prefix-Reuse Systems (2023–2026)

1. **vLLM PagedAttention (SOSP 2023) & Automatic Prefix Caching (APC):**  
   PagedAttention replaced contiguous KV buffers with fixed-size virtual memory blocks (typically 16 or 32 tokens per block), eliminating 60%–80% memory waste from pre-allocation fragmentation. Building on paged blocks, **vLLM Automatic Prefix Caching (APC)** computes a deterministic cryptographic chain hash for every completed KV block:
   - `block_hash[0] = Hash(namespace || token_ids[0])`
   - `block_hash[i] = Hash(block_hash[i-1] || token_ids[i])`
   - Because causal attention at block `i` depends strictly on tokens `0..i`, any incoming request with matching leading hashes maps its virtual block table directly to the existing physical HBM blocks in `O(1)` lookup time—cutting Time-to-First-Token (TTFT) by **5× to 15×** on warm prefixes while requiring zero duplicate memory.

2. **SGLang RadixAttention (NeurIPS 2024):**  
   Standard engines discard KV blocks the moment a request completes. SGLang retains finished KV pages inside an in-memory **Radix Tree (compressed prefix tree)** where each edge represents a variable-length sequence of tokens pointing to physical KV pages:
   - When a new request arrives, RadixAttention walks the tree from the root in `O(L)` time to find the longest exact prefix match.
   - If a new prompt diverges partway along an edge, RadixAttention splits that edge in place without copying any GPU KV tensors.
   - It unifies multi-turn chat, few-shot prompting, tree-of-thought search, and self-consistency sampling under one data structure, reclaiming memory via **Least-Recently-Used (LRU)** leaf eviction only when HBM fills.

3. **Cache-Aware Cluster Routing:**  
   Local prefix caching fails in multi-node fleets if a blind round-robin load balancer sends Turn 2 of a session to Worker #7 while Turn 1's warm KV blocks reside on Worker #2. Modern cluster routers (**SGLang Router**, **NVIDIA Dynamo KV-Aware Router**, **vLLM Production Stack**) maintain a lightweight global index of active prefix trees across all workers and route each incoming prompt to the worker with the **highest prefix overlap score**, bounded by a queue-depth cap so no single warm node saturates.

### 1.2 The Cross-Tenant Privacy Isolation Mandate

Reusing prefixes *within* one organization cuts prefill compute by 70%–90%. Reusing prefixes *across different customers* without isolation creates an immediate **information-disclosure vulnerability**:

- **Attack scenario:** Tenant A (an investment bank) queries an AI with a confidential draft press release: *"Acme Corp agrees to acquire Beta Inc for $4.2B..."*. The serving cluster computes and caches those KV blocks.
- **Timing probe:** Minutes later, Tenant B (a competing trader) submits candidate probes containing that exact sentence. If the prefix cache is global, Tenant B receives a **55 ms** TTFT (cache hit) instead of a **1,850 ms** TTFT (cache miss)—a **33× latency gap** that proves with high statistical certainty that another tenant recently submitted that exact confidential text.
- **Fail-Closed Solution:** Every block hash key must cryptographically bind the authenticated tenant identity and model revision:  
  `key = SHA-256(tenant_id || secret_tenant_salt || model_rev || parent_hash || block_tokens)`.
- **Zero-fallback enforcement:** If a request arrives without a verified `tenant_id`, the cache layer **fails closed**—disabling shared reads and writes completely rather than falling back to a global namespace.

### 1.3 Production Prefix-Reuse Economics (32K-Token System Prompt, 1,000 Requests/Hour)

| Deployment Mode | Effective Prefill Compute / Hour | Median TTFT (p50) | HBM Redundancy | Cross-Tenant Leak Risk |
| :--- | :--- | :--- | :--- | :--- |
| **Stateless (No Prefix Cache)** | 32,000,000 prefill tokens | ~2,400 ms | 1× (discarded) | Zero |
| **Round-Robin + Local APC (16 GPUs)** | ~12,800,000 prefill tokens (60% miss) | ~1,150 ms | 16× copies | Zero if salted |
| **Cache-Aware Router + Tenant-Salted Radix** | **~1,600,000 prefill tokens (95% hit)** | **~65 ms** | **1–2× copies** | **Zero (fail-closed)** |

---

## 2. Why It Is Physically & Economically Hard (The 5 Whys)

**Why 1 — Why does naive prefix caching fail when scaling from 1 server to a 64-GPU cluster?**  
Because standard HTTP load balancers (round-robin or least-connections) are blind to prompt contents. Sending consecutive turns of the same agent session to different GPUs forces every GPU to store redundant copies of the same 20,000-token prefix, driving cluster-wide cache hit rates below 20% and wasting terabytes of aggregate HBM.

**Why 2 — Why can't we simply copy warm prefix blocks from Worker #2 to Worker #7 on every request?**  
Because copying a 10 GB uncompressed KV prefix over standard 100 Gbps Ethernet (`~10 GB/s` practical) takes **1.0 full second**—consuming network interface bandwidth and HBM write cycles on both nodes. Unless the cluster runs `400 Gbps` RDMA (InfiniBand/RoCEv2) or shrinks the KV notes with MLA first (Volume 2A), cross-node copying can cost nearly as much latency as local recomputation.

**Why 3 — Why does memory fragmentation still waste capacity inside paged prefix caches?**  
Because fixed-size blocks (e.g., 16 or 32 tokens) suffer from **prefix boundary misalignment**. If a shared company system prompt ends at token 1,005 and the user's unique question begins at token 1,006, block #63 (`tokens 993–1,008`) mixes shared and private tokens and cannot be shared across users. Furthermore, evicting an internal radix-tree node while child branches are still pinned by active decode streams causes memory corruption unless strict reference counting is enforced at every step.

**Why 4 — Why is global cross-tenant prefix sharing unsafe even if raw text strings are never returned?**  
Because **Time-to-First-Token (TTFT) acts as a high-signal timing side-channel**. Prefill compute scales quadratically with uncached prompt length (`O(N^2)`), whereas a prefix cache hit skips prefill entirely (`O(1)` lookup). That 10×–30× physical latency gap is easily measured over standard public internet connections, allowing an adversary to confirm the presence of confidential documents, customer names, or proprietary code snippets in another tenant's recent prompts (demonstrated in 2024–2025 KV-cache timing studies such as PromptPeek).

**Why 5 — Root Physical & Security Cause:**  
Prefix reuse achieves its speedup by trading **stateless recomputation** for **deterministic shared physical state** in memory. Any shared physical resource whose hit latency and miss latency differ by an order of magnitude leaks state across trust boundaries unless every lookup key, memory quota, and eviction boundary is cryptographically and physically partitioned per tenant.

---

## 3. State of the Art (2024–2026 Research & Industry)

| System / Paper | Year | Core Architecture | Production Benchmark / Capability |
| :--- | :--- | :--- | :--- |
| **vLLM PagedAttention & APC** (Kwon et al., SOSP; vLLM v0.4–v0.8) | 2023–2025 | Deterministic block-chain hash table over paged virtual KV memory | <4% memory fragmentation; **5×–12× TTFT speedup** on repeated system prompts |
| **SGLang RadixAttention** (Zheng et al., NeurIPS 2024) | 2024–2026 | In-memory Radix Tree over KV pages + LRU leaf eviction + Cache-Aware Router | Up to **6.4× higher throughput** on multi-turn agent, tree-search, and few-shot workloads |
| **Managed Prompt Caching APIs** (Anthropic, OpenAI, DeepSeek, Google) | 2024–2026 | Server-side prefix caching with explicit or automatic cache breakpoints | **50% to 90% input token price discount** on cached prefix reads |
| **NVIDIA Dynamo KV-Aware Router** | 2025–2026 | Global cluster radix index tracking live block placement across prefill & decode pools | Balances `(prefix_overlap_score, worker_queue_load)` to prevent hot-node saturation |
| **CacheBlend** (Yao et al., EuroSys 2025) | 2024–2025 | Selective recomputation of ~15% high-deviation tokens to fuse **non-prefix** RAG chunks | Extends KV reuse beyond strict prefixes to arbitrary reordered RAG passages (**2×–3× faster TTFT**) |
| **Tenant-Salted Fail-Closed KV Isolation** | 2024–2026 | Per-tenant cryptographic hash salting + strict cross-tenant eviction boundaries | Closes TTFT timing side-channels while preserving 100% intra-tenant prefix hit rates |

### Production Deployment Checklist for Safe Prefix Reuse
- **Align static system prompts to block multiples:** Pad or structure company-wide system prompts to end cleanly on a 16- or 32-token boundary so the final block is never dirtied by dynamic user queries.
- **Keep dynamic fields at the tail:** Never place timestamps, request IDs, or user names at token #1 of a system prompt—doing so invalidates 100% of downstream prefix hashes.
- **Enforce fail-closed tenant salts:** Rotate per-tenant salts on key revocation and audit every cache lookup path so missing credentials bypass caching completely.

---

## 4. Competing Approaches & Exact Trade-Offs

| Approach | Matching Flexibility | Lookup Overhead | Cluster Scaling | Multi-Tenant Privacy Risk | Best Production Fit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **No Prefix Caching** | None (recomputes 100%) | Zero | Trivial (round-robin) | Zero (stateless) | Short, one-off consumer prompts with unique openings |
| **vLLM APC (Fixed-Block Hash)** | Exact prefixes aligned to 16–32 token blocks | O(1) hash per block | Strong with prefix-aware router | High if global; **Zero if tenant-salted** | Enterprise chatbots with fixed system prompts & multi-turn chat |
| **SGLang RadixAttention (Radix Tree)** | Variable-length exact prefixes + branching trees | O(L) tree walk | Strong with cache-aware load balancer | High if global; **Zero if tenant-salted** | Coding agents, tool loops, tree-of-thought, batch evaluation |
| **Non-Prefix Fusion (CacheBlend)** | Arbitrary chunk order (recomputes ~10–15% tokens) | Moderate (recompute pass) | Complex (chunk index) | Medium-High (needs per-tenant chunk ACLs) | High-volume RAG where top-K retrieved documents permute per query |
| **Global Unsalted Prefix Pool** | Maximum hit rate across all API callers | O(1) | High | **CRITICAL (TTFT side-channel leak)** | **Never acceptable** for regulated or multi-tenant commercial APIs |
| **Fail-Closed Tenant-Salted Radix Pool** | Full prefix reuse within each customer org | O(L) + tenant hash | High with tenant-affinity routing | **Eliminated** (strict cryptographic boundary) | Regulated enterprise SaaS (finance, healthcare, legal, code) |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Position-Independent Chunk Reuse (Beyond Strict Prefixes):**  
   Standard prefix caching invalidates every downstream block if even a single timestamp or word changes at token #50 of a 50,000-token prompt, because causal attention binds every token to all prior tokens. Research systems such as CacheBlend (EuroSys 2025) and position-independent attention training aim to allow arbitrary document chunks to be assembled in any order with <5% selective recomputation and zero accuracy loss.
2. **Dynamic Hot-Prefix Replication vs. Queue Balancing:**  
   When 500 concurrent employee requests all target one company's 60,000-token repository prefix cached on Worker #4, strict prefix routing overloads Worker #4 while Workers #1–#3 sit idle. Optimal control software must decide in real time when to replicate a hot prefix over RDMA to a second worker versus queueing briefly on the warm worker.
3. **Eliminating Eviction-Based Side-Channels (2027–2029):**  
   Even when block hash keys are strictly tenant-salted, two customers sharing the same physical HBM pool can still observe *capacity-eviction* timing (an attacker floods HBM with dummy prompts to evict a victim's blocks and measures the resulting latency jump). Regulated 2027–2031 deployments will enforce **hard per-tenant HBM/RAM cache quotas** combined with **encrypted per-customer memory pools** inside confidential GPU enclaves.
4. **Vendor-Neutral Open KV-Block Interchange:**  
   Currently, vLLM, SGLang, TensorRT-LLM, and proprietary cloud engines store paged KV blocks in incompatible tensor layouts. Converging on an open, hardware-neutral KV-block descriptor format (building on NIXL and LMCache) will let a prefix computed on one vendor's prefill chip be reused directly on another vendor's decode chip.
