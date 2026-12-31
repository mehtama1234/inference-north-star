# Volume 2A: Shrinking Saved Chat Notes by 93% to 96%

**Series:** Inference North Star — Research Series · Volume 2 (Shrinking & Storing Saved Chat Notes)  
**Scope:** Multi-Head Attention (MHA), Grouped-Query Attention (GQA), Multi-Head Latent Attention (MLA), Weight Absorption, and Low-Bit Cache Compression  
**Status:** Publication Monograph (2024–2026 State of the Art + 2027–2031 Outlook)

---

## In 15 Seconds (Zero Tech Background)

Every time an AI reads a word in your chat, it writes down a long list of math notes—called keys and values—so it does not have to re-read the entire conversation before writing the next word. On standard AI designs, those saved chat notes grow to 41 gigabytes for a single 128,000-word conversation, filling an expensive chip's memory after just one or two active users until modern compression shrinks those notes by 93% to 96% down to roughly 2 gigabytes.

---

## 1. What Problem Is Being Solved

During autoregressive text generation, a transformer computes two vectors—a **Key (`K`)** and a **Value (`V`)**—for every input and output token at every layer of the neural network. Storing these vectors in memory (the **KV cache**) prevents the chip from recomputing the entire conversation history before generating each new word. Without saved chat notes, producing a 1,000-word reply would force the server to repeat full prompt processing 1,000 separate times.

The physical engineering constraint is the raw byte volume of those saved notes as context lengths climb from 4,000 tokens in 2023 to 128,000–1,000,000 tokens in 2025–2026.

### 1.1 Exact Byte Math: Why Standard Attention Overflows Chip Memory

For any transformer layer, the KV cache size per token is governed by one exact formula:

$$\text{Bytes per Token} = 2 \times L \times n_{\text{kv}} \times d_h \times b$$

Where:
- `2` accounts for both Key and Value vectors.
- `L` is the number of transformer layers.
- `n_kv` is the number of Key/Value heads per layer.
- `d_h` is the dimension of each attention head.
- `b` is bytes per stored number (`2` bytes for `BF16`/`FP16`, `1` byte for `FP8`, `0.5` bytes for `INT4`).

**Production Baseline (320 KiB/Token → 41.9 GB per User):**
- **40-layer MHA model** (`32` heads, `64` head dim, `BF16`):  
  `2 × 40 × 32 × 64 × 2 bytes = 327,680 bytes = 320 KiB per token`.
- **80-layer 70B model with 8-way GQA** (Llama-3-70B: `8` KV heads, `128` head dim, `BF16`):  
  `2 × 80 × 8 × 128 × 2 bytes = 327,680 bytes = 320 KiB per token`.  
  *(Without GQA, full 64-head MHA on that 80-layer 70B model consumes `2.5 MiB/token`, or `320 GiB` for a single 128,000-token session.)*
- **Single 128,000-token conversation** (a medium codebase or 250-page legal contract):  
  `327,680 bytes × 128,000 tokens = 41,943,040,000 bytes ≈ 41.9 GB` (`40.0 GiB`).
- **GPU HBM collapse:** On an 80 GB NVIDIA H100 where model weights already occupy `35–70 GB` (in FP4/FP8/BF16), **one single 128,000-token user overflows all remaining High-Bandwidth Memory (HBM)**. Concurrent batch size drops to `1`, leaving tensor math circuits nearly idle.

### 1.2 Step 1 — Grouped-Query Attention (GQA): ~75% Reduction

Introduced by Ainslie et al. (2023) and adopted across Llama-2-70B, Llama-3, Mistral, Gemma-2, and Qwen2.5, **Grouped-Query Attention (GQA)** shares one Key head and one Value head across a group of `G` Query heads (commonly 4:1 or 8:1).

- Moving from 32-head MHA to 4:1 GQA (8 KV heads) cuts KV memory by **75%**—shrinking a `41 GB` 128,000-token session down to **`~10.2 GB`**.
- Moving to 8:1 GQA cuts KV memory by **87.5%** (`~5.1 GB`).
- **The quality ceiling:** Pushing head-sharing all the way to Multi-Query Attention (MQA, 1 KV head) saves 96.8% of memory but measurably degrades multi-step reasoning and long-document retrieval accuracy. GQA hits a diminishing-returns wall around 4–8 KV heads.

### 1.3 Step 2 — DeepSeek Multi-Head Latent Attention (MLA): 93% to 96% Reduction

Introduced in **DeepSeek-V2** (May 2024) and scaled to 671B total parameters (37B active) in **DeepSeek-V3** (December 2024) and **DeepSeek-R1** (January 2025), **Multi-Head Latent Attention (MLA)** replaces head-by-head caching with **low-rank joint compression**:

1. **Single Compact Summary Vector (`c_t^KV`):** Instead of storing separate `K` and `V` vectors for every head, MLA projects the token's hidden state `h_t` down into one shared latent vector `c_t^KV` of dimension `d_c = 512` per layer (`c_t^KV = W^DKV h_t`), plus one small decoupled Rotary Position Embedding (RoPE) key `k_t^R` of dimension `d_R = 64`.
2. **Exact Compression Ratio:** Cached numbers per token per layer drop from `2 × n_h × d_h` (e.g., `2 × 128 × 128 = 32,768` in DeepSeek-V2's MHA equivalent, or `4,096` in a 32-head baseline) to just **`512 + 64 = 576` numbers**.
   - In DeepSeek-V2 (60 layers, `BF16`), cached KV size per token is `60 × 576 × 2 = 69,120 bytes` (~67.5 KiB) vs. `1.0+ MB/token` in equivalent MHA—a verified **93.3% reduction** while *outperforming* MHA on standard language and reasoning benchmarks.
   - Normalized against our `41 GB` 128,000-token baseline, a **93%–95% reduction** shrinks per-user memory to **`~2.0–2.7 GB`**.
   - Pairing MLA with **FP8 (1-byte) latent storage** pushes total shrinkage to **~96%** (`~1.6–1.8 GB` per 128,000-token user), allowing **15× to 25× more concurrent users** on the exact same GPU.
3. **The Matrix Absorption Trick:** Naively decompressing `c_t^KV` back into full `K = W^UK c_t^KV` and `V = W^UV c_t^KV` during decoding would re-create the HBM memory bottleneck. MLA eliminates off-chip decompression using linear algebra:
   - Because matrix multiplication is associative, the key up-projection `W^UK` is **absorbed into the Query weight matrix `W^Q`**:  
     `q_t · (W^UK c_s^KV) = (q_t W^UK) · c_s^KV`.
   - Similarly, the value up-projection `W^UV` is **absorbed into the Output weight matrix `W^O`**.
   - During word-by-word decoding, the GPU reads *only* the compact 576-element latent vector from HBM into fast on-chip SRAM and computes attention directly in latent space—never materializing full-size `K` or `V` tensors in HBM.

### 1.4 Concurrency Impact on a Single 80 GB NVIDIA H100

Assume `40 GB` of HBM is occupied by quantized model weights and activation buffers, leaving **`40 GB`** of free HBM strictly for KV cache:

| Attention Architecture | Bytes / Token | 128K-Token User Footprint | Max Concurrent 128K Users (40 GB Free) | Effective HBM Read per Decode Step (1 User, 128K) |
| :--- | :--- | :--- | :--- | :--- |
| **Standard MHA (40L)** | 320 KiB | 41.9 GB | **0** (Overflows single GPU) | 41.9 GB → 12.5 ms/token (80 tok/s max) |
| **GQA (4:1)** | 80 KiB | 10.2 GB | **3 users** | 10.2 GB → 3.0 ms/token |
| **DeepSeek MLA (BF16)** | ~21 KiB eq. | 2.7 GB | **14 users** | 2.7 GB → 0.8 ms/token |
| **DeepSeek MLA + FP8** | ~14 KiB eq. | 1.8 GB | **22 users** | 1.8 GB → 0.54 ms/token |

---

## 2. Why It Is Physically & Economically Hard (The 5 Whys)

**Why 1 — Why do long-context chats collapse server throughput and multiply cost per user?**  
Because every concurrent user requires dedicated HBM capacity for saved chat notes. When one 128,000-token session consumes 41 GB on an 80 GB chip, the server can batch only 1 to 2 users instead of 20 to 64. Because GPU fixed costs (depreciation, electricity, host server, cooling) are amortized across active batch size, cutting concurrency by 20× raises cost per output token by roughly 15×–20×.

**Why 2 — Why must the chip re-read every saved note from off-chip memory on every single generated word?**  
Because causal self-attention is a global all-to-one lookup: to predict token `N+1`, the current query vector must compute a dot product against *all* `N` prior Key vectors and take a weighted sum over *all* `N` prior Value vectors. While prompt prefill scales quadratically (`O(N^2)` FLOPs), every single decode step must stream `O(N)` bytes of saved notes across the HBM pins—repeating the full scan once per output word.

**Why 3 — Why does streaming saved notes starve the chip's math circuits?**  
Because decode attention has an arithmetic intensity of roughly **1 to 2 FLOPs per byte loaded** in `BF16` (one multiply and one add per 2-byte cached element). An NVIDIA H100 has a hardware compute-to-bandwidth balance point of **295 FLOPs/byte** (`989 TFLOP/s ÷ 3.35 TB/s`). Streaming uncompressed KV notes leaves **over 99% of the chip's tensor cores idle** waiting on HBM wires, and every bit moved across off-chip copper pins consumes 20×–100× more electrical energy than multiplying it inside a register.

**Why 4 — Why can't we simply shrink the KV cache by dropping to 1 head (MQA) or rounding every number to 2 bits?**  
Because attention heads specialize in distinct syntactic, positional, and entity-tracking roles. Collapsing all heads to 1 (MQA) degrades multi-hop retrieval ("needle-in-a-haystack" recall drops). Meanwhile, aggressive low-bit quantization of Key vectors fails on **channel outliers**: a handful of fixed feature channels in `K` carry magnitudes 10×–50× larger than neighboring channels, so naive per-token rounding distorts dot products and corrupts softmax probabilities across 128,000 positions.

**Why 5 — Root Physical & Mathematical Cause:**  
Standard multi-head attention stores `K` and `V` in an over-parameterized, head-separated basis that entangles **position-dependent rotation (RoPE)** into every key dimension. Because the RoPE rotation matrix `R_m` depends on absolute token position `m`, `R_m` sits algebraically between `W^Q` and `W^UK` (`(q_t R_t) · (R_s W^UK c_s)`), making matrix absorption impossible and forcing hardware to store full, unmerged `K` and `V` tensors in HBM. DeepSeek's MLA broke this exact mathematical deadlock by **decoupling RoPE** into a tiny 64-dimension side channel, leaving the 512-dimension content vector position-independent so `W^UK` and `W^UV` absorb cleanly into saved weights.

---

## 3. State of the Art (2024–2026 Research & Industry)

| System / Paper | Year | Key Mechanism | Verified Impact |
| :--- | :--- | :--- | :--- |
| **vLLM / PagedAttention** (Kwon et al., SOSP) | 2023 | Non-contiguous virtual memory paging of KV blocks (16–32 tokens/block) | Eliminates 60%–80% contiguous pre-allocation memory fragmentation; universal engine baseline |
| **Grouped-Query Attention (GQA)** (Ainslie et al.; Llama-3, Qwen2.5) | 2023–2024 | Shares 1 KV head per 4–8 Query heads | 75%–87.5% KV reduction vs. MHA; standard across dense open-weight models |
| **DeepSeek-V2 MLA** (DeepSeek-AI) | May 2024 | Low-rank joint KV compression (`d_c=512`) + decoupled RoPE (`d_R=64`) + matrix absorption | **93.3% KV cache reduction** vs. MHA with stronger benchmark accuracy; 5.76× max decode throughput |
| **DeepSeek-V3 & R1 MLA + FP8** (DeepSeek-AI) | Dec 2024 – Jan 2025 | Scales MLA to 671B MoE (37B active) with native FP8 training and custom Hopper kernels | **~95%–96% KV reduction**; serves 128K context in ~2 GB/user; sets industry long-context cost floor |
| **FlashMLA** (DeepSeek Open Source, Feb 2025) | 2025–2026 | Warp-specialized Hopper/Blackwell decoding kernel fusing absorbed paged MLA in SRAM | Achieves **>3,000 GB/s** effective HBM bandwidth and **>580 TFLOPS** on H800/H100 GPUs |
| **KIVI / QServe / FP8 KV Quant** (Liu et al., ICML 2024; vLLM, TRT-LLM) | 2024–2026 | Per-channel Key quantization + per-token Value quantization (FP8/INT4) | Orthogonal 2×–4× memory reduction on top of GQA or MLA with <0.5% perplexity drift |

### Production Engineering Checklist for Deploying MLA & Quantized KV
- **Separate prefill and decode kernels:** Execute unabsorbed standard FlashAttention-3 during prompt prefill (compute-bound) and absorbed FlashMLA during token-by-token decode (wire-bound).
- **Calibrate FP8 scales per-channel for Keys:** Never apply naive per-tensor scaling to Key vectors; outlier channels degrade retrieval accuracy past 64K tokens.
- **Verify numerical parity:** Assert maximum absolute error against an `FP32` reference across 128K-token needle-in-a-haystack prompts before promoting any custom MLA kernel to production.

---

## 4. Competing Approaches & Exact Trade-Offs

| Approach | Memory per 128K Session (70B-Class) | Size Cut vs. Standard MHA | Accuracy Impact | Requires Retraining? | Primary Hardware Benefit |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Standard MHA (BF16)** | ~41 GB (40L) to 320 GB (80L) | 0% (Baseline) | Reference quality | No | None; collapses at batch size 1–2 |
| **Grouped-Query Attention (GQA 4:1)** | ~10.2 GB (40L) / 41 GB (80L 8:1) | 75% – 87.5% | Minimal (<0.3% drop) | Yes (or short uptraining) | 4×–8× larger concurrent user batch |
| **Multi-Query Attention (MQA)** | ~1.3 GB (40L) | ~96.8% | Noticeable drop on long-context recall | Yes | Tiny cache, but weaker quality on complex tasks |
| **DeepSeek MLA (BF16 Latent)** | **~2.7 GB** (vs. 41 GB) | **93.3%** | **Matches or beats MHA** | Yes (architecture change) | 15× more concurrent users; matrix absorption avoids HBM bloat |
| **MLA + FP8 Latent + Paging** | **~1.6 – 2.0 GB** | **~95% – 96%** | <0.2% drift vs. BF16 MLA | No (post-training FP8) | 20×–25× more users; cuts decode HBM memory reads by ~20× |
| **Post-Training KV Quant (INT4 KIVI)** | ~2.6 GB (on 10.2 GB GQA) | 75% on top of GQA | Small drift on needle recall if <4-bit | No (drop-in runtime) | Immediate 2×–4× capacity gain on existing GQA checkpoints |
| **Hybrid Attention + SSM (Jamba, MiniMax-01)** | Fixed O(1) for SSM layers | 80%–95% | Weaker on exact verbatim copy over 100K tokens | Yes | Constant memory footprint on SSM layers, weaker exact recall |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Dual-Path Kernel Scheduling Across Mixed Silicon:**  
   Matrix absorption cuts memory reads during word-by-word decoding, where HBM bandwidth is the sole limit. During long-prompt prefill, however, absorbed matrix multiplications require *more* FLOPs than standard materialized attention. Production engines in 2025–2026 must maintain two distinct kernel paths—unabsorbed for prefill and absorbed for decode—complicating compiler verification across non-NVIDIA chips (AMD Instinct, d-Matrix, Etched, Tenstorrent).
2. **Lossless GQA-to-MLA Conversion (TransMLA):**  
   Pretraining every frontier model from scratch to adopt MLA costs tens of millions of dollars. Ongoing research uses orthogonal SVD decomposition of existing GQA weights followed by 5B–20B tokens of continued training to retrofit MLA onto Llama and Qwen checkpoints, though preserving 100% of long-context needle retrieval after conversion remains an open engineering problem.
3. **Native Sparse Long-Context Selection (2027–2031):**  
   Even at `2 GB` per 128,000-token session, a **10-million-token** enterprise agent workspace still requires `~156 GB` of MLA notes per user. The 2027–2031 direction pairs MLA latent compression with **hardware-aligned native sparse attention** (such as DeepSeek's Native Sparse Attention / NSA and Moonshot's MoBA), where the model learns block-level compression, coarse selection, and sliding-window focus during pretraining—loading only the top 5%–10% most relevant memory blocks per decode step and cutting HBM reads by another 10×.
4. **Encrypted Latent Memory & Near-Memory Decompression (2028–2031):**  
   Because MLA stores a single unified latent vector per token, future hardware memory controllers can apply per-tenant AES-GCM encryption or 2-to-4-bit micro-scaled packing directly to `c_t^KV` inside 3D-stacked memory dies, unpacking numbers inside local chip registers so raw KV bytes consume minimal off-chip pin energy.
