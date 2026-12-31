# Volume 3B: Why Checking 5 Guessed Words Is Free for 1–8 Users—and Slows Everyone Down at 32–64 Users

**Series:** Inference North Star — Volume 3 (Trend 3: Moving Fewer Bytes & Checking Multiple Words at Once)  
**Scope:** Why verifying 5 guessed words takes the same ~42 ms copper wire read as writing 1 word, mathematically exact rejection checks, why 32–64 simultaneous users trigger the Busy-Chip Cliff, built-in multi-word guessers (`EAGLE-3` and `DeepSeek MTP`), and dynamic load-aware controllers.

---

## In 15 Seconds: Idle Math Circuits Check 5 Words During One Wire Read

Every time an AI writes a single word, the chip must pull tens of billions of saved numbers across copper wires while more than 99% of its math circuits sit idle. Guessing 5 words ahead lets the chip check all 5 guessed words during that exact same single wire read—producing mathematically identical answers 2.5× to 3.1× faster for 1–8 users, as long as an automatic controller switches guessing off when 32–64 busy users fill up the math circuits.

---

## 1. Why Checking 5 Guessed Words Takes the Exact Same ~42 ms as Writing 1 Word

In standard text generation, a model produces **one token per pass**. On an NVIDIA H100 SXM5 (**989 trillion 16-bit math operations/s**, **3.35 TB/s** side-memory bandwidth), generating 1 word from a dense 70B 16-bit model pulls **140 GB** of fixed saved numbers across copper memory wires (~41.8 ms at peak wire speed) while running only ~140 billion math operations. That equals **~1 math operation per byte moved**, far below the chip's **295 operations per byte** ceiling (`989,000 / 3,350`). Over 99% of the chip's math circuits sit idle during every word.

**Speculative decoding** puts those 99% idle math circuits to work without changing a single probability in the model's answer:

1. **Fast 5-Word Guess (~2–4 ms):** A lightweight guesser (either a tiny companion model or a built-in multi-word prediction head like **EAGLE-3** or **DeepSeek MTP**) rapidly drafts $k = 5$ sequential candidate words $x_1, x_2, x_3, x_4, x_5$ along with its own confidence scores $q(x_t)$.
2. **One Shared Wire Read to Check All 5 Words (~42 ms):** The full 70B model checks all 5 guessed words—plus 1 bonus next word—in **one single batched pass**. Because all 6 word positions multiply against the exact same 70 billion saved numbers as they stream across the copper wires once, total wire traffic stays **140 GB (~42 ms)**. Math work rises from ~1 to ~6 operations per byte moved—still nearly 50× below H100's 295 operations-per-byte ceiling—so checking 5 words takes virtually the exact same clock time as writing 1 word.
3. **Mathematically Exact Acceptance Check:** Using modified rejection sampling (Leviathan et al.; Chen et al.), the full 70B model checks each guessed word $x_t$ in order against its own exact probability $p(x_t)$:
   - If the full model agrees or likes the word even more ($p(x_t) \ge q(x_t)$), **keep $x_t$ immediately**.
   - If the full model likes the word less ($p(x_t) < q(x_t)$), **keep $x_t$ with probability $p(x_t) / q(x_t)$**.
   - At the first rejected word, **throw away all remaining guesses** and draw one corrected word from the exact leftover probability $\text{norm}\big(\max(0, p - q)\big)$.
   - If all 5 guessed words pass, **also emit the 6th bonus word** the full model already computed for free.

This rule guarantees mathematically that every emitted word follows the **exact probability distribution $p(x)$** of the full 70B model—zero quality loss and statistically identical answers to 1-word decoding.

### Worked 5-Word Check: How One 45 ms Pass Produces 4 Exact Words (3.7× Faster)

Watch a 5-word guess from an `EAGLE-3` head (`k = 5`) checked in one 42 ms pass by a 70B model:

| Word Slot | Guessed Word ($x_t$) | Guesser Score $q(x_t)$ | Full 70B Score $p(x_t)$ | Ratio $p / q$ | Exact Check Decision | Final Emitted Word |
| :---: | :--- | :---: | :---: | :---: | :--- | :--- |
| **1** | `"copper"` | 0.88 | 0.91 | 1.03 ≥ 1.0 | **Keep** | `"copper"` |
| **2** | `"wires"` | 0.84 | 0.86 | 1.02 ≥ 1.0 | **Keep** | `"wires"` |
| **3** | `"limit"` | 0.79 | 0.80 | 1.01 ≥ 1.0 | **Keep** | `"limit"` |
| **4** | `"clock"` | 0.51 | 0.22 | 0.43 < 1.0 | **Reject** (random draw `0.61 > 0.43`) | Draw corrected word from $\text{norm}(\max(0, p - q))$ → `"decode"` |
| **5** | `"speed"` | 0.45 | *(not kept)* | — | **Discard** | *(stopped at slot 4)* |

In **45 ms total** (3 ms to guess + 42 ms for one wire read), the chip emits **4 mathematically exact words** (`"copper wires limit decode"`). Writing those exact 4 words one by one would require 4 separate 140 GB wire reads totaling **168 ms**—a **3.7× speedup** on that pass.

### How Guess Accuracy Turns Into 2.5×–3.1× Real Speedup for 1–8 Users

If each guessed word has acceptance probability $\alpha$ and the guesser proposes $k$ words ahead, the average number of exact words emitted per wire read follows:

$$E[\text{words}] = \frac{1 - \alpha^{k+1}}{1 - \alpha}$$

- At $\alpha = 0.72$, $k = 5$: $E[\text{words}] = \frac{1 - 0.72^6}{1 - 0.72} = \mathbf{3.07}$ words per wire read.
- At $\alpha = 0.75$, $k = 5$: $E[\text{words}] = \frac{1 - 0.75^6}{1 - 0.75} = \mathbf{3.29}$ words per wire read.
- At $\alpha = 0.80$, $k = 5$: $E[\text{words}] = \frac{1 - 0.80^6}{1 - 0.80} = \mathbf{3.69}$ words per wire read.

After paying ~8%–12% overhead to run the lightweight guesser, serving **1 to 8 simultaneous users** runs **2.5× to 3.1× faster** in wall-clock time with mathematically identical output.

### Why 32–64 Simultaneous Users Trigger the Busy-Chip Cliff (0.70×–0.82× Slower)

That 2.5×–3.1× gain only holds while the chip's math circuits have spare idle capacity. As simultaneous users $B$ increase, the full model must check $B \times (k + 1)$ candidate word slots on every step:

| Simultaneous Users ($B$) | Guessed Words ($B \times 5$) | Total Checked Slots ($B \times 6$) | Chip Math Load | Net Speed vs. No Guessing | Automatic Controller Action |
| :---: | :---: | :---: | :--- | :---: | :--- |
| **1 user** | 5 words | 6 slots | Heavily wire-bound (~2% math load) | **2.7× – 3.1× faster** | Keep 5-word guessing ON ($k = 5$) |
| **8 users** | 40 words | 48 slots | Wire-bound (~16% math load) | **2.4× – 2.7× faster** | Keep 5-word guessing ON ($k = 5$) |
| **16 users** | 80 words | 96 slots | Approaching busy zone (~33% math load) | **1.6× – 2.0× faster** | Trim guess depth ($k = 3$) |
| **24 users** | 120 words | 144 slots | Near math ceiling | **1.1× – 1.3× faster** | Trim guess depth ($k = 2$) |
| **32 users** | **160 words** | 192 slots | Math circuits full — cliff crossed | **0.82× (SLOWER)** | **Switch guessing OFF ($k = 0$)** |
| **64 users** | **320 words** | 384 slots | Completely math-saturated | **0.70× (SLOWER)** | **Keep guessing OFF ($k = 0$)** |

Once 32 to 64 users run at once (`32 × 5 = 160` guessed words; `64 × 5 = 320` guessed words), the chip crosses from waiting on copper wires to **running out of math circuits** (especially under 8-bit or 4-bit weights where saved-chat-note attention overhead pulls the saturation point even lower). Now every rejected guess steals real math cycles from paying users. Leaving guessing turned on at 32–64 users slows the entire cluster down to **0.70×–0.82×**—the **Busy-Chip Cliff**.

---

## 2. Five Whys: Why Static Multi-Word Guessing Breaks Under Live Traffic

- **Why 1 — Why does 5-word guessing flip from a 3× speedup into a 0.70×–0.82× slowdown at 32–64 users?**  
  Because checking extra guessed words is only free while the chip's math units are sitting idle waiting on copper memory wires. Once 160–320 guessed words fill up the math circuits and saved-chat-note bandwidth, every wrong guess burns real math cycles instead of idle ones—directly delaying every user in the batch.

- **Why 2 — Why does guess accuracy ($\alpha$) drop sharply on hard coding, math, and multi-step reasoning prompts?**  
  Predictable prose, JSON formatting, and boilerplate code have very few plausible next words ($\alpha \approx 0.82\text{--}0.90$), so a small guesser nails 4–5 words in a row. Novel variable names, tricky algorithms, and dense math proofs have many sharp branches; acceptance drops to **0.35–0.50**, yielding only 1.5–1.9 kept words per pass while still paying the full guessing and checking cost.

- **Why 3 — Why can't teams simply attach a bigger, smarter 7B or 8B guesser to keep accuracy above 85% on hard prompts?**  
  Because the guesser itself has to write $k$ words one by one *before* the full 70B model can check them. A 7B or 8B guesser pulls tens of gigabytes across its own memory wires; if guessing 5 words takes 18–25 ms, the guessing step eats half of the 42 ms checking budget and erases the net latency win even when acceptance stays high.

- **Why 4 — Why do branching tree guessers (checking 16–64 possible word paths at once) strain GPU memory and lower the cliff?**  
  Checking a tree of competing word branches requires custom sparse attention masks so each candidate branch only sees its own parent words and ignores sibling branches. Those custom masks consume extra fast on-chip memory, fragment saved-chat-note rollback writes, and multiply total checked slots per user—pulling the Busy-Chip Cliff down to as few as 8–16 simultaneous users.

- **Why 5 (Root Physical & Economic Cause) — Why is a fixed guessing setting fundamentally fragile in production datacenters?**  
  Because real serving traffic swings second by second between 1 user (latency-critical, wire-bound) and 64+ users (throughput-critical, math-bound), while prompt predictability swings wildly across tasks. Speculative decoding trades spare math cycles for copper wire bandwidth; without a **dynamic load-aware controller** that changes guess depth $k$ in real time by batch size and live acceptance rate, a fixed setting either throws away 65% of low-traffic speed or loses 20%–30% of peak-hour cluster throughput.

---

## 3. Proven Research & Production Systems (2024–2026)

1. **Lossless Speculative Decoding (Leviathan et al., Google; Chen et al., DeepMind):** Defined the exact rejection-sampling check proving that parallel verification of guessed words produces the exact same mathematical probability distribution as 1-word decoding.
2. **`Medusa` (Cai et al., 2024):** Eliminated the separate companion draft model by bolting lightweight parallel prediction heads directly onto the target model's final layer to guess slots $t+2, t+3, t+4$ at once. Easy to adopt, though parallel heads cannot see each other's guesses, lowering acceptance on complex reasoning.
3. **DeepSeek Multi-Token Prediction — `MTP` (`DeepSeek-V3` & `R1`, 2024–2025):** Trains lightweight sequential next-word prediction heads right inside the main model's pre-training run. During training, `MTP` improves base model quality; during live serving, those built-in heads act as native guessers with minimal memory overhead (~8% draft time, $\alpha \approx 0.68\text{--}0.85$).
4. **`EAGLE` / `EAGLE-2` / `EAGLE-3` (Li et al., 2024–2026):** Instead of guessing from plain word IDs alone, `EAGLE` predicts directly from the full model's internal hidden features using one tiny transformer layer. **`EAGLE-3` (2025–2026)** fuses low-, middle-, and high-layer internal features directly into the guesser, reaching **2.8×–4.5×** low-user speedups on Llama-3 and reasoning models at ~10%–12% draft overhead.
5. **Dynamic Load-Aware Controllers (`vLLM`, `SGLang`, `TensorRT-LLM`, 2025–2026):** Production serving engines now pair `EAGLE-3` or `MTP` with live batch-size cutoffs (typically switching guessing off around **24–32 simultaneous requests** on Hopper/Blackwell) and rolling acceptance-rate tracking so clusters keep low-traffic speed without falling off the Busy-Chip Cliff at peak hours.

---

## 4. Comparing Multi-Word Guessing Designs: Memory, Speed, and Peak-Hour Behavior

| Method | Extra Memory Needed | Low-Traffic Speedup (1–8 Users) | Busy-Hour Behavior (32–64 Users) | Answer Equivalence | Main Operational Trade-Off |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Standard 1-Word Decoding** | 0% | 1.0× (Baseline) | 1.0× (Peak throughput) | Exact | Leaves math circuits 99% idle at low user counts |
| **Separate Small Draft Model** | +5% to +15% | 1.8× – 2.5× | 0.65× – 0.80× (if left ON) | Mathematically exact | Must host, batch, and match vocabularies of two separate models |
| **`Medusa` (Parallel Heads)** | +2% to +5% | 1.9× – 2.4× | 0.70× – 0.82× (if left ON) | Exact (with rejection) | Parallel heads cannot condition on each other, lowering $\alpha$ on code/math |
| **DeepSeek Native `MTP`** | +3% to +6% | 2.2× – 2.9× | 0.75× – 0.85× (if left ON) | Mathematically exact | Cleanest native fit, but must be trained into the model from scratch |
| **`EAGLE-3` (Multi-Layer Feature Guesser)** | +3% to +6% | **2.8× – 4.5×** | 0.70× – 0.82× (if left ON) | Mathematically exact | Highest low-user speedup; requires training a target-specific head |
| **Adaptive Load-Aware `EAGLE-3` / `MTP`** | +3% to +6% | **2.5× – 3.8×** | **1.0× (Auto-OFF above 24–32 users)** | Mathematically exact | Captures full low-traffic speed while eliminating the Busy-Chip Cliff |

---

## 5. Open Problems for 2027–2031 & Production Controller Rules

1. **Per-User Self-Tuning Guess Depth Every 10 ms:** Today's servers use one coarse cutoff for the whole batch (turning guessing off when total users exceed 24). Next-generation 2027–2029 schedulers will tune guess depth $k_i \in \{0..8\}$ and branch width **per individual user** every 10 ms—giving $k = 6$ to predictable code-completion streams while setting $k = 0$ for dense math proofs inside the exact same batch.
2. **Stacking 4-Bit Numbers + 5-Word Guessing for ~10× Faster Single-User Replies:** Combining Volume 3A (`NVFP4` shrinking wire reads ~3.6×) with Volume 3B (`EAGLE-3` checking 5 words per read for ~2.8×) compounds single-user 70B decode speed to **~10×** over 16-bit baseline (cutting best-case wire time from 41.8 ms down toward ~4.2 ms/word). Because native 4-bit math also shifts the chip's math-to-wire balance, the Busy-Chip Cliff moves with precision and conversation length, requiring joint precision-and-guessing planners.
3. **On-Die Hardware Guessers Running During Memory Fetches:** Upcoming 2028–2031 inference chips are exploring built-in hardware support for sparse tree-attention masks and tiny on-chip fast-memory guesser blocks that run in parallel with side-memory weight fetches, cutting draft overhead from ~10% down toward <2%.
4. **Four Mandatory Production Controller Rules:**
   - **Live Batch-Size Cutoff:** Check active user count $B$ on every scheduler tick. Run full guessing ($k = 4\text{--}5$) for $B \le 8$, step down to $k = 2\text{--}3$ for $9 \le B \le 24$, and switch guessing **OFF ($k = 0$)** for $B > 24\text{--}32$ (calibrated per chip model and number precision).
   - **Per-Request Acceptance Guardrail:** Track rolling acceptance rate $\hat{\alpha}$ per request or workload class. If $\hat{\alpha} < 0.45$ over the last 16 steps (common in hard math proofs or high-randomness creative writing), automatically turn guessing off for that request so it stops wasting draft time.
   - **Immediate Saved-Note Cleanup:** Ensure memory allocators (`PagedAttention` / `FlashAttention`) immediately reclaim saved-chat-note slots written by rejected guesses so busy servers never fragment memory.
   - **Re-Measure the Cliff After Any Precision Change:** Whenever a cluster moves from 16-bit to 8-bit or `NVFP4`, re-sweep the user curve (`B = 1..64`) because native 4-bit changes both wire time and math saturation thresholds.
5. **Measurement Boundary:** The 2.5×–3.1× low-traffic speedups, 0.70×–0.82× peak-hour slowdowns, and 24–32 user cutoffs in this monograph come from analytical hardware modeling and published `EAGLE-3`, `DeepSeek MTP`, and `vLLM` benchmarks. Exact cliff points depend on model geometry, conversation length, and chip math-to-wire balance, and must be measured on live target silicon.
