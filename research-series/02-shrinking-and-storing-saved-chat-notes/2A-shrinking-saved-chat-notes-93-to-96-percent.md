# Volume 2A: Shrinking Saved Chat Notes by 93% to 96% Turns One-User Chips Into 20-User Workhorses

**Series:** Inference North Star — Research Series · Volume 2 (Shrinking & Storing Saved Chat Notes)  
**Scope:** Standard Multi-Head Attention, Grouped-Query Attention, DeepSeek Multi-Head Latent Attention (MLA), Weight Absorption, and 8-Bit/4-Bit Saved-Notes Compression  
**Status:** Publication Monograph (2024–2026 State of the Art + 2027–2031 Outlook)

---

## One 128,000-Word Chat Eats 41.9 GB of Saved Notes—Until Compact Latent Math Shrinks It to 1.8 GB

Every time an AI reads a word-piece in your conversation, it saves two long lists of math notes—called **Keys** and **Values**—so it does not have to re-read the entire chat before writing the next word. On standard AI designs, those saved chat notes balloon to **41.9 gigabytes** for a single 128,000-word conversation, filling an 80 GB NVIDIA H100 after just one active user. By replacing separate per-head note lists with a **512-number compact summary plus a 64-number word-order tag**, modern compression shrinks those saved notes by **93% to 96% down to ~1.8–2.7 gigabytes**, fitting **14 to 22 simultaneous long-context users** on the exact same chip.

---

## Why Standard Saved Chat Notes Overflow an 80 GB AI Chip on User #1

While writing text one word-piece at a time, a transformer calculates a **Key** vector and a **Value** vector for every input and output word-piece across every layer of the model. Keeping those saved chat notes in stacked side memory stops the chip from re-reading the whole conversation before every new word—without saved notes, writing a 1,000-word reply would force the server to re-process the full prompt 1,000 separate times.

The physical wall is raw byte volume as conversation lengths jump from 4,000 word-pieces in 2023 to 128,000–1,000,000 word-pieces in 2025–2026.

### Exact Byte Math Shows Why 320 Kilobytes Per Word-Piece Collapses Concurrent User Capacity

For any transformer model, the size of saved chat notes per word-piece obeys one exact multiplication:

$$\text{Bytes per Word-Piece} = 2 \times L \times n_{\text{kv}} \times d_h \times b$$

- `2` counts both the Key list and the Value list.
- `L` is the number of stacked model layers.
- `n_kv` is the number of saved Key/Value note groups (heads) per layer.
- `d_h` is the count of numbers in each head.
- `b` is bytes per stored number (`2` bytes for 16-bit numbers, `1` byte for 8-bit numbers, `0.5` bytes for 4-bit numbers).

**Production Baseline (320 Kilobytes/Word-Piece → 41.9 GB Per User):**
- **40-layer standard multi-head model** (`32` heads, `64` numbers per head, 2-byte numbers):  
  `2 × 40 × 32 × 64 × 2 bytes = 327,680 bytes` (**320 kilobytes per word-piece**).
- **80-layer 70B model with 8-way grouped heads** (Llama-3-70B: `8` saved heads, `128` numbers per head, 2-byte numbers):  
  `2 × 80 × 8 × 128 × 2 bytes = 327,680 bytes` (**320 kilobytes per word-piece**).  
  *(Without grouped heads, full 64-head storage on that 80-layer 70B model eats `2.62 megabytes/word-piece`, or `335 GB` for one single 128,000-word chat.)*
- **One 128,000-word conversation** (a medium software repository or 250-page contract):  
  `327,680 bytes × 128,000 word-pieces = 41,943,040,000 bytes ≈ 41.9 GB`.
- **Chip Memory Collapse:** On an 80 GB NVIDIA H100 where model weights already take `35–70 GB`, **one single 128,000-word user overflows all remaining stacked side memory**. Active user count drops to `1`, leaving the chip's math circuits >99% idle.

### Sharing Heads Across Groups Cuts Saved Notes by 75% to 87.5%—Then Hits a Quality Ceiling

Introduced by Ainslie et al. (2023) and deployed in Llama-2-70B, Llama-3, Mistral, Gemma-2, and Qwen2.5, **Grouped-Query Attention** lets 4 or 8 reading heads share a single saved Key and Value head:

- Moving from 32 separate saved heads to 8 shared heads (4:1 sharing) cuts saved notes by **75%**—shrinking a `41.9 GB` 128,000-word chat down to **`~10.2 GB`**.
- Moving to 8:1 head sharing cuts saved notes by **87.5%** (`~5.1 GB`).
- **The Quality Ceiling:** Collapsing all the way down to 1 single shared head (Multi-Query Attention) saves 96.8% of memory, but measurably hurts multi-step reasoning and exact long-document lookup. Head sharing stalls out around 4–8 saved heads.

### DeepSeek's 512-Number Compact Summary + 64-Number Word-Order Tag Cuts Notes by 93% to 96%

Introduced in **DeepSeek-V2** (May 2024) and scaled to 671B total parameters (37B active) in **DeepSeek-V3** (December 2024) and **DeepSeek-R1** (January 2025), **Multi-Head Latent Attention (MLA)** replaces separate per-head note lists with **joint low-rank compression**:

1. **One Compact Summary Plus One Tiny Word-Order Tag:** Instead of saving separate Key and Value lists for every head, MLA compresses each word's layer state into one **512-number compact summary** (`c_t^KV`), plus one tiny **64-number word-order tag** (`k_t^R`) that tracks exact word position in the document.
2. **Exact Shrinkage Ratio:** Stored numbers per word-piece per layer fall from `2 × 128 × 128 = 32,768` (in DeepSeek-V2's uncompressed equivalent, or `4,096` in a 32-head model) down to just **`512 + 64 = 576` numbers**.
   - In DeepSeek-V2 (60 layers, 2-byte numbers), saved notes drop to `60 × 576 × 2 = 69,120 bytes` (~67.5 kilobytes) vs. `>1 megabyte/word-piece` in standard attention—a verified **93.3% reduction** while *beating* standard attention on reasoning benchmarks.
   - Normalized against our `41.9 GB` 128,000-word baseline, a **93%–95% cut** shrinks one user's saved notes to **`~2.0–2.7 GB`**.
   - Storing that compact summary in **1-byte (8-bit) numbers** pushes total shrinkage to **~96%** (`~1.6–1.8 GB` per 128,000-word user), fitting **15× to 25× more concurrent users** on the same chip.
3. **Absorbing the Unpacking Math Into Saved Weights Eliminates Off-Chip Expansion:** Unpacking the 512-number summary back into full-size Keys and Values in stacked side memory before doing attention would recreate the wire wait. MLA avoids expanding the notes using associative matrix algebra:
   - The key-unpacking matrix (`W^UK`) is multiplied ahead of time into the Query weight matrix (`W^Q`), and the value-unpacking matrix (`W^UV`) is multiplied into the Output weight matrix (`W^O`).
   - During word-by-word writing, the chip pulls *only* the tiny 576-number compact summary across the copper wires into fast on-chip memory and computes attention directly—never writing full-size Key or Value tables back to stacked side memory.

### How 93%–96% Shrinkage Multiplies Live Users on One 80 GB NVIDIA H100 From 0 to 22

Assume `40 GB` of stacked side memory holds model weights and working buffers, leaving **`40 GB`** strictly for saved chat notes:

| Saved-Notes Design | Bytes / Word-Piece | 128K-Word User Footprint | Max Live 128K Users (40 GB Free) | Side-Memory Read Per New Word (1 User, 128K) |
| :--- | :--- | :--- | :--- | :--- |
| **Standard Multi-Head (40 Layers, 16-Bit)** | 320 KB | 41.9 GB | **0** (Overflows single chip) | 41.9 GB → 12.5 ms/word (80 words/s max) |
| **Grouped Heads (4:1 Sharing, 16-Bit)** | 80 KB | 10.2 GB | **3 users** | 10.2 GB → 3.0 ms/word |
| **DeepSeek MLA (16-Bit Compact Summary)** | ~21 KB eq. | 2.7 GB | **14 users** | 2.7 GB → 0.8 ms/word |
| **DeepSeek MLA + 8-Bit Compact Summary** | ~14 KB eq. | 1.8 GB | **22 users** | 1.8 GB → 0.54 ms/word |

---

## Five Physical and Mathematical Causes Behind the Saved-Notes Memory Crisis

### Why 1: Filling Side Memory With One Long Chat Multiplies Serving Cost Per Word by 15×–20×

Every concurrent user needs dedicated stacked side memory for their saved chat notes. When one 128,000-word session eats 41.9 GB on an 80 GB chip, the server can group only 1 or 2 users instead of 20 to 64. Because fixed chip costs (hardware depreciation, electricity, server chassis, cooling) divide across active users, cutting concurrency by 20× raises cost per generated word by roughly **15× to 20×**.

### Why 2: Writing Each New Word Forces the Chip to Re-Scan Every Single Prior Note Across Copper Wires

To choose word `N+1`, causal self-attention must compare the new word against *every single one* of the `N` prior Key notes and take a weighted sum across all `N` prior Value notes. While reading the initial prompt scales quadratically in math (`O(N^2)`), writing every single output word must drag `O(N)` bytes of saved notes across stacked side-memory wires—repeating that entire scan for every word written.

### Why 3: Streaming Uncompressed Notes Gives the Chip 1–2 Math Steps Per Byte When It Needs 295

Reading saved chat notes during writing performs roughly **1 to 2 math steps per byte loaded** at 16-bit precision. An NVIDIA H100's math-to-wire balance point is **295 math steps per byte** (`989 trillion steps/s ÷ 3.35 TB/s`). Streaming uncompressed notes leaves **over 99% of the chip's math circuits sitting idle** waiting on copper wires, and moving each bit across off-chip wires burns **100× to 1,000× more electricity** than multiplying it inside local registers.

### Why 4: Collapsing to 1 Head or Naive 2-Bit Rounding Breaks Long-Document Recall

Attention heads specialize in distinct grammar, entity-tracking, and position jobs. Collapsing all heads into 1 shared head drops exact needle-in-a-haystack retrieval across long files. Meanwhile, naive 2-bit or 4-bit rounding fails because **fixed Key feature channels carry outlier values 10× to 50× larger** than neighboring channels—rounding across whole words distorts dot products and corrupts word probabilities over 128,000 positions.

### Why 5: Position-Rotation Math Entangled Inside Standard Keys Blocked Weight Absorption Until MLA Separated It

Standard multi-head attention mixes **position-dependent rotation angles** directly into every single Key dimension. Because that rotation depends on exact word position `m`, it sits algebraically right between the Query weights and any compression matrix—making weight absorption mathematically impossible and forcing chips to store full, unmerged Key and Value lists in stacked side memory. DeepSeek's MLA broke that exact algebraic deadlock by **separating the 64-number word-order tag** into its own tiny side channel, leaving the 512-number content summary position-independent so unpacking matrices absorb cleanly into fixed weights.

---

## Six Production Systems (2023–2026) That Shrunk Saved Chat Notes Without Losing Accuracy

| System or Paper | Year | Core Physical Mechanism | Verified Production Impact |
| :--- | :--- | :--- | :--- |
| **vLLM PagedAttention** (Kwon et al., SOSP) | 2023 | Splits saved chat notes into non-contiguous 16–32 word virtual memory pages | Cuts **60%–80%** wasted pre-allocated memory fragmentation; universal serving baseline |
| **Grouped-Query Attention** (Ainslie et al.; Llama-3, Qwen2.5) | 2023–2024 | Shares 1 saved Key/Value head across 4–8 Query heads | **75%–87.5%** smaller saved notes vs. standard multi-head; dense model standard |
| **DeepSeek-V2 MLA** (DeepSeek-AI) | May 2024 | 512-number compact summary + 64-number word-order tag + weight absorption | **93.3% smaller saved notes** with stronger reasoning scores; **5.76×** max writing throughput |
| **DeepSeek-V3 & R1 MLA + 8-Bit** (DeepSeek-AI) | Dec 2024 – Jan 2025 | Scales MLA to 671B sparse-expert model (37B active) with native 8-bit math | **~95%–96% shrinkage**; fits 128K chat in `~1.8–2.0 GB`/user |
| **FlashMLA** (DeepSeek Open Source, Feb 2025) | 2025–2026 | Custom Hopper/Blackwell decoding kernel running absorbed paged MLA inside fast on-chip memory | Sustains **>3,000 GB/s** side-memory wire speed and **>580 trillion math steps/s** on H800/H100 |
| **KIVI / QServe / 8-Bit Note Rounding** (Liu et al., ICML 2024; vLLM, TRT-LLM) | 2024–2026 | Per-channel Key rounding + per-word Value rounding (8-bit or 4-bit) | Extra **2×–4×** memory cut on top of grouped heads or MLA with `<0.5%` quality drift |

### Three Engineering Guardrails Before Deploying Compact or Low-Bit Saved Notes

- **Use separate Reading and Writing kernels:** Run unabsorbed FlashAttention-3 during prompt reading (math-limited) and absorbed FlashMLA during word-by-word writing (wire-limited).
- **Scale Key numbers per feature channel, never per whole word:** Ignoring outlier channels destroys exact retrieval past 64,000 words.
- **Verify 32-bit math parity on 128,000-word needle tests:** Check maximum absolute error against a 32-bit reference run before shipping any custom attention kernel to live users.

---

## Seven Saved-Notes Compression Methods Compared on Footprint, Quality, and Retraining Cost

| Compression Method | Memory Per 128K Chat (70B-Class) | Shrinkage vs. Standard | Answer Quality Impact | Needs Model Retraining? | Main Hardware Payoff |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Standard Multi-Head (16-Bit)** | ~41.9 GB (40L) to 335 GB (80L) | 0% (Baseline) | Reference quality | No | None; stalls at 1–2 live users |
| **Grouped Heads (4:1 / 8:1)** | ~10.2 GB (40L) / 41.9 GB (80L 8:1) | **75% – 87.5%** | Minimal (`<0.3%` drop) | Yes (or short uptraining) | 4×–8× more concurrent users |
| **Single Shared Head (MQA)** | ~1.3 GB (40L) | ~96.8% | Noticeable drop on long-doc recall | Yes | Tiny footprint, weaker complex lookup |
| **DeepSeek MLA (16-Bit Summary)** | **~2.7 GB** (vs. 41.9 GB) | **93.3%** | **Matches or beats standard** | Yes (architecture change) | 15× more live users; no off-chip unpacking |
| **MLA + 8-Bit Summary + Paging** | **~1.6 – 2.0 GB** | **~95% – 96%** | `<0.2%` drift vs. 16-bit MLA | No (post-training 8-bit) | 20×–25× more users; ~20× fewer wire reads |
| **Post-Training 4-Bit Rounding (KIVI)** | ~2.6 GB (on 10.2 GB grouped) | 75% on top of grouped | Small drift on needle recall if `<4-bit` | No (drop-in runtime) | Instant 2×–4× capacity lift on existing models |
| **Hybrid Attention + State-Space (Jamba, MiniMax-01)** | Fixed `O(1)` on state layers | 80%–95% | Weaker on verbatim copy over 100K words | Yes | Flat memory on state layers, softer exact recall |

---

## Four Unsolved Long-Context Compression Problems for 2027–2031

1. **Dual-Path Kernel Maintenance Across Mixed Chip Vendors:** Weight absorption slashes wire reads during Writing, where copper wires are the sole limit. During long-prompt Reading, however, absorbed matrix multiplications require *more* raw math than standard expanded attention. Engines in 2025–2026 must maintain two distinct kernel paths—unabsorbed for Reading and absorbed for Writing—complicating compiler verification across non-NVIDIA silicon (AMD Instinct, d-Matrix, Etched, Tenstorrent).
2. **Retrofitting MLA Onto Existing Grouped-Head Models (TransMLA):** Training every frontier model from scratch to adopt MLA costs tens of millions of dollars. Active research applies mathematical matrix factoring to existing grouped-head weights followed by 5B–20B words of continued training to retrofit MLA onto Llama and Qwen models, though keeping 100% of long-document needle recall after conversion remains unsolved.
3. **Reading Only the Top 5%–10% of Saved Blocks on 10-Million-Word Workspaces (2027–2031):** Even at `2 GB` per 128,000-word chat, a **10-million-word** corporate agent workspace still needs `~156 GB` of MLA notes per person. The 2027–2031 direction pairs MLA compact summaries with **learned block-sparse attention** (DeepSeek Native Sparse Attention and Moonshot MoBA), scanning only the top 5%–10% most relevant memory blocks per word and cutting copper wire reads by another **10×**.
4. **Encrypted and Micro-Packed Latent Notes Inside Stacked Memory (2028–2031):** Because MLA packs every word's saved state into one unified compact summary, future memory controllers can apply per-customer hardware encryption or 2-to-4-bit packing directly inside stacked memory dies—unpacking numbers inside local chip registers so raw chat notes spend minimal electricity crossing copper pins.
