# Volume 3A: Why Storing Saved Numbers with Fewer Digits Cuts Chip Wire Traffic by 4× to 10×

**Series:** Inference North Star — Volume 3 (Trend 3: Moving Fewer Bytes & Checking Multiple Words at Once)  
**Scope:** How shrinking saved numbers from 16 bits to 4 bits and 1.58 bits relieves the copper wire limit, why one giant number ruins naive compression, how 16-number and 32-number local scales fix it (`NVFP4` and `MXFP4`), how 1.58-bit ternary math (`BitNet b1.58`) removes multipliers altogether, and what changes between 2027 and 2031.

---

## In 15 Seconds: Smaller Numbers Fix the Copper Wire Bottleneck

Every time an AI writes a single word, the computer chip must pull tens of billions of fixed saved numbers across copper memory wires, leaving its math circuits sitting idle while waiting for data. Storing each saved number with 4 binary digits instead of 16 cuts the data moved across those copper wires by nearly 4×—and guessing 5 words ahead (Volume 3B) lets the chip check 5 words during that exact same single wire read, attacking the same copper wire limit from both sides.

---

## 1. Why Moving 140 GB for Every Single Word Leaves 99% of the Chip Idle

When a standard 70-billion-parameter language model writes **one single token** (about three-quarters of an English word), the chip must read all 70 billion of its fixed saved numbers (weights) from off-chip side memory (High Bandwidth Memory, or HBM) across copper package wires.

On an NVIDIA H100 SXM5 chip, the math circuits can run **989 trillion 16-bit math operations per second**, while the copper wires from side memory can carry **3.35 terabytes per second** (3,350 GB/s). Writing one word for one user requires only about 140 billion math operations (`2 × 70 billion`), which works out to roughly **1 math operation per byte moved across the wires**. Yet the chip's math circuits need **295 math operations per byte moved** (`989,000 / 3,350`) just to stay busy. As a result, more than **99% of the chip's math circuits sit idle** during every single generated word.

Using fewer binary digits (bits) to store each saved number directly shrinks the bytes pulled across those wires for every word—and cuts the number of 80 GB chips needed to hold the model:

| Number Format | Effective Bits per Saved Number | Bytes per Saved Number | Data Pulled per Word (70B Model) | Best-Case H100 Wire Time (3.35 TB/s) | Wire Traffic Reduction vs. 16-Bit | Minimum 80 GB Chips (Weights Only) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **16-Bit Baseline (`BF16` / `FP16`)** | 16.00 bits | 2.0000 B | **140.0 GB** | ~41.8 ms (~24 words/s) | 1.0× | 2 chips |
| **8-Bit Floating-Point (`FP8`)** | 8.00 bits | 1.0000 B | **70.0 GB** | ~20.9 ms (~48 words/s) | 2.0× | 1 chip (tight) |
| **NVIDIA `NVFP4` (16-number groups)** | 4.50 bits | 0.5625 B | **39.4 GB** | ~11.8 ms (~85 words/s) | 3.55× | 1 chip (40 GB free) |
| **OCP `MXFP4` (32-number groups)** | 4.25 bits | 0.5313 B | **37.2 GB** | ~11.1 ms (~90 words/s) | 3.76× | 1 chip (42 GB free) |
| **Raw 4-Bit (No group scales)** | 4.00 bits | 0.5000 B | **35.0 GB** | ~10.4 ms (~96 words/s) | 4.0× | 1 chip (45 GB free) |
| **Microsoft `BitNet b1.58` (`-1, 0, +1`)** | 1.58 bits | ~0.2000 B | **14.0 GB** | ~4.2 ms (~238 words/s) | 10.0× | 1 chip (66 GB free) |

*(Measurement Note: Best-case wire times reflect the raw lower bound for reading weights at 3.35 TB/s before adding saved chat-note reads, launch overhead, and typical 15%–25% memory controller losses.)*

### Why One Giant Number (+24.0) Ruined 4,095 Normal Numbers—and How 16-Number Local Scales Fixed It

If shrinking from 16 bits to 4 bits cuts wire traffic from **140 GB down to 35 GB**, why did early 4-bit compression produce broken code and confused answers? The physical culprit is **one giant outlier number stretching a single shared scale across thousands of normal numbers**.

Take a single row of 4,096 saved numbers inside a transformer layer:
- **4,095 normal numbers** sit tightly between `-0.50` and `+0.50`.
- **1 giant outlier** equals `+24.0`.

A signed 4-bit integer only has 15 evenly spaced tick marks (`-7` to `+7`). If all 4,096 numbers must share one single step size wide enough to fit `+24.0` without cutting it off:

$$\text{step size } s = \frac{24.0}{7} \approx 3.43$$

Now divide every normal number between `-0.50` and `+0.50` by `3.43` and round to the nearest tick mark:
- `+0.48 / 3.43 = +0.140` → rounds to **`0`**
- `-0.44 / 3.43 = -0.128` → rounds to **`0`**
- `+0.21 / 3.43 = +0.061` → rounds to **`0`**

Every single normal number in the row collapses to exact `0`. One extreme number out of 4,096 erases **99.98%** of the information in that row, breaking multi-step reasoning, code syntax, and factual recall.

Modern 2025–2026 chips fix this trap with **micro-block scaling**: instead of forcing 4,096 numbers to share one scale, the chip assigns a dedicated 8-bit local scale to every tiny group of **16 or 32 consecutive numbers**:

1. **NVIDIA `NVFP4` (Blackwell B200 / GB200):**
   - **16-Number Scaling Groups:** Every 16 consecutive 4-bit floating-point numbers share one **8-bit floating-point local scale**, backed by one 32-bit scale for the whole matrix.
   - **Tiny Overhead:** `8 bits / 16 numbers = +0.50 bits per number`, giving **4.50 effective bits** (0.5625 bytes per number, 39.4 GB for a 70B model).
   - **Outlier Containment:** The giant `+24.0` number only stretches the step size for its own 16-number group (Group 256). The other **255 groups (4,080 normal numbers)** keep tight local step sizes near `0.50 / 7 = 0.071`, holding accuracy loss to just **0.3%–0.6%** (well below 1%).
2. **OCP `MXFP4` (Open Compute Project Standard — NVIDIA Blackwell & AMD MI355X):**
   - **32-Number Scaling Groups:** Every 32 consecutive 4-bit floating-point numbers share one **8-bit power-of-two shared exponent** (strictly powers of 2 like `2, 4, 8, 16`).
   - **Even Smaller Overhead:** `8 bits / 32 numbers = +0.25 bits per number`, giving **4.25 effective bits** (0.5313 bytes per number, 37.2 GB for a 70B model).
   - **Cross-Vendor Standard:** Isolates outliers inside 32-number blocks with **under 1.0%** accuracy loss across language and coding benchmarks while working across both NVIDIA and AMD silicon.

### Why 4-Bit Floating-Point Packs Finer Steps Near Zero Where Most Saved Numbers Live

Unlike uniform 4-bit integers (which space every tick mark the exact same distance apart), hardware **4-bit floating-point** (1 sign bit, 2 exponent bits, 1 precision bit) puts finer steps near zero—matching the bell-shaped curve of neural network weights. Every 4-bit code maps to one of exactly 16 values:

| Value Zone | Positive 4-Bit Floating-Point Values | Negative 4-Bit Floating-Point Values | Why This Spacing Helps |
| :--- | :--- | :--- | :--- |
| **Small Numbers Near Zero** | `0.0, 0.5, 1.0, 1.5` | `-0.0, -0.5, -1.0, -1.5` | Tight `0.5` step size where >70% of saved numbers cluster |
| **Mid-Range Numbers** | `2.0, 3.0` | `-2.0, -3.0` | Step size widens to `1.0` |
| **Upper Peaks** | `4.0, 6.0` | `-4.0, -6.0` | Step size widens to `2.0` to absorb moderate spikes |

Because `NVFP4` uses a flexible 8-bit floating-point scale for every 16 numbers, each tiny group scales its local maximum directly onto `6.0`, using all 16 levels cleanly. By contrast, `MXFP4` uses a cheaper power-of-two scale (`2^e`), saving silicon area and 0.25 bits per weight, but leaving up to 1.99× unused headroom whenever a group's maximum sits just above a power of two.

### Why Older Chips Stall When Unpacking 4-Bit Numbers—and Why Native 4-Bit Circuits Fix It

Shrinking only the saved weights to 4 bits while keeping live per-word math in 16 bits cuts wire reads when 1 to 8 users are active. But as 16 to 64 users arrive at once, the chip runs out of math speed unless **both the saved weights and the live word numbers run natively at low precision**:

- **4-Bit Saved Weights + 16-Bit Live Math (Software Unpack on A100 / H100, e.g., `AWQ` / `GPTQ`):** Cuts wire traffic 3.7× for 1–8 users, but because A100 and H100 lack native 4-bit matrix circuits, general-purpose chip cores must unpack every 4-bit number back into 16 bits before multiplying. Above ~16–32 concurrent users, that extra unpack work clogs the chip and caps speed below native 8-bit.
- **8-Bit Saved Weights + 8-Bit Live Math (Native `FP8` on H100 / AMD MI300X):** Cuts wire traffic in half **and** doubles peak matrix math speed (1,979 trillion operations/s on H100), staying fast across both low and high user counts.
- **4-Bit Saved Weights + 4-Bit Live Math (Native `NVFP4` / `MXFP4` on Blackwell / AMD MI355X):** Cuts wire traffic 3.6×–3.8× **and** quadruples peak matrix math speed versus 16-bit, removing the software unpack wall at every batch size.

### Why Using Only `-1`, `0`, and `+1` (`BitNet b1.58`) Removes Multipliers From Silicon

Pushing below 4 bits changes both the copper wires and the math circuits themselves. In **BitNet b1.58** (Microsoft Research, 2024–2025), models are trained from scratch so every saved weight takes strictly one of three values: **`{-1, 0, +1}`**. Because storing three choices takes $\log_2(3) \approx 1.585$ bits, five saved weights pack cleanly into a single 8-bit byte (`3^5 = 243 < 256`), shrinking a 70B model from 140 GB down to **~14.0 GB**—a **10× wire reduction**.

Even more importantly, multiplying any live number $x_i$ by `-1`, `0`, or `+1` needs **zero floating-point multipliers**. Every matrix dot product turns into simple integer additions and subtractions:

$$y = \sum_{w_i = +1} x_i - \sum_{w_j = -1} x_j$$

On standard 7 nm and 4 nm silicon, an 8-bit or 16-bit integer adder uses roughly **10× less electrical energy and transistor area** than a 16-bit floating-point multiplier. Native 1.58-bit weights cut wire energy and math-circuit energy at the exact same time.

---

## 2. Five Whys: The Physical & Economic Root Cause Behind Smaller Numbers

- **Why 1 — Why can't engineers simply round an existing 16-bit model down to 4 bits or 1.58 bits after training?**  
  Because transformer layers concentrate huge numeric values into fewer than 1% of their channels. When thousands of numbers share one coarse scale, those rare spikes stretch the step size so wide that ordinary numbers round to exact zero, breaking coding, math, and multi-step reasoning.

- **Why 2 — Why do transformer models create those extreme outlier channels in the first place?**  
  Deep transformers stack 60 to 128 layers of attention and additive residual connections. During training, a tiny subset of dimensions naturally grows 20× to 100× larger than neighboring channels to act as variance anchors and attention sinks. Simple post-training rounding cannot erase those spikes without rebalancing the math between saved weights and live activations.

- **Why 3 — Why doesn't storing 4-bit weights automatically give a 4× speedup on older chips like NVIDIA A100 or H100?**  
  Because older silicon has no native 4-bit matrix circuits. The chip has to spend extra instruction cycles and fast register slots unpacking 4-bit numbers back into 16-bit or 8-bit numbers before feeding the matrix array. For 1–4 users, smaller wire reads still win; for 16–64 users, the unpack overhead stalls the math array and wipes out much of the gain.

- **Why 4 — Why don't chipmakers immediately stop building floating-point multipliers and manufacture 1.58-bit add-only chips?**  
  Designing, testing, taping out, and writing compilers for a datacenter AI chip takes **24 to 36 months** and **\$300M–\$500M+** in upfront capital. Meanwhile, frontier labs still train flagship 70B–1T+ reasoning models in 16-bit and 8-bit because 1.58-bit training stability and scaling at frontier sizes are not yet proven at full parity. Building single-format 1.58-bit silicon too early risks stranding half a billion dollars of hardware.

- **Why 5 (Root Physical & Economic Cause) — Why is shrinking bit width unavoidable despite these silicon and training hurdles?**  
  Because moving 1 bit from off-chip side memory across copper package wires burns **20× to 100× more electrical energy** than multiplying that bit inside on-chip transistors, and the number of copper pins around a chip's perimeter grows far more slowly than transistor count. Every hardware generation must store each parameter in fewer bits—and add native silicon circuits for those formats—to lower response time, rack power, and cost per million output words.

---

## 3. Proven Research & Production Silicon (2024–2026)

1. **`SmoothQuant` (Xiao et al., MIT):** Solves live activation outliers for 8-bit weights + 8-bit live numbers by shifting scaling difficulty algebraically from activations into weights (`W' = W · diag(s)`, `X' = X · diag(s)^{-1}`). Because the math is algebraically exact, it removes outlier spikes without retraining.
2. **`GPTQ` (Frantar et al.):** Uses second-order curvature estimates layer by layer to compress weights to 4 bits (and 3 bits), nudging the remaining unrounded weights in each block to cancel out rounding error. Widely deployed in `vLLM` and `TensorRT-LLM` for 4-bit weight-only serving.
3. **`AWQ` — Activation-Aware Weight Quantization (Lin et al., MIT):** Proved that protecting just the top **0.1%–1%** of important weight channels—found by looking at live input magnitudes rather than weight sizes—preserves 4-bit accuracy using simple per-channel scaling.
4. **OCP `MXFP4` & NVIDIA `NVFP4` (Blackwell B200 / GB200, AMD MI355X, 2024–2026):** Moves 16-number and 32-number local scaling directly into hardware matrix circuits. NVIDIA Blackwell runs native 4-bit matrix math at **2× the speed of 8-bit** and **4× the speed of 16-bit**, eliminating software unpack stalls.
5. **Microsoft `BitNet b1.58` (2024–2025, `BitNet b1.58 2B4T` & `bitnet.cpp`):** Proved that a 2-billion-parameter model trained natively on 4 trillion tokens with `{-1, 0, +1}` weights matches full-precision 2B open models on language, math, and coding benchmarks. Its `bitnet.cpp` CPU runtime runs add-only kernels at **2×–6× lower energy** and **1.4×–6.2× faster decode speed**.

---

## 4. Comparing Every Number Format: Speed, Accuracy Loss, and Hardware Trade-Offs

| Approach | Effective Bits / Weight | 70B Model Size | Low-User Decode Speedup vs. 16-Bit | Typical Accuracy Drop | Native Silicon Support (2026) | Main Operational Trade-Off |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **16-Bit Baseline (`BF16`)** | 16.00 | 140.0 GB | 1.0× | 0.0% (Ref) | All modern GPUs & accelerators | Maximum wire transfer; forces 2–4 chips per 70B model |
| **8-Bit (`FP8`)** | 8.00 | 70.0 GB | 1.8×–2.0× | 0.1%–0.3% | Hopper, Blackwell, MI300X, MI355X | Mature 2025–2026 serving default; still 2× larger than 4-bit |
| **4-Bit Weight-Only (`AWQ` / `GPTQ`)** | ~4.25 | ~37.0 GB | 2.4×–3.2× | 0.5%–1.5% | Software unpack on A100 / H100 | Software unpacking stalls math above ~16–32 concurrent users |
| **OCP `MXFP4` (32-num power-of-two scale)** | 4.25 | 37.2 GB | 3.2×–3.7× | 0.5%–1.0% | Blackwell, AMD MI355X | Open cross-vendor format; slightly coarser 32-number groups |
| **NVIDIA `NVFP4` (16-num 8-bit scale)** | 4.50 | 39.4 GB | 3.1×–3.5× | 0.3%–0.6% | NVIDIA Blackwell only | Tightest 4-bit accuracy via 16-number scales; single-vendor |
| **`BitNet b1.58` (Native `-1, 0, +1`)** | 1.58 | ~14.0 GB | 5.0×–8.5× (projected on add-only silicon) | ~0.0% when trained natively (2B) | CPU (`bitnet.cpp`), prototype NPUs | Must be pre-trained from scratch; no 70B+ frontier weights yet |

---

## 5. Open Problems for 2027–2031 & Production Rollout Rules

1. **Proving Native 1-to-2-Bit Pre-Training at 70B–1T+ Scale:** `BitNet b1.58` matched full precision at 2B parameters, but scaling native 1.58-bit or 2-bit pre-training to frontier reasoning models without late-training stalls, coding regressions, or inflated token budgets remains unsolved for 2027–2029.
2. **Dedicated Integer-Add Silicon Arrays:** Today's datacenter GPUs still devote large die area to floating-point multipliers. Between 2027 and 2031, specialized inference chips are expected to add native `{-1, 0, +1}` add-only circuits that cut compute energy right alongside copper wire energy.
3. **Sub-4-Bit Local Scaling for Saved Chat Notes (KV Cache):** Once saved weights drop from 140 GB to 35 GB or 14 GB, saved attention notes for 100,000-word conversations become the main side-memory wire load. Extending 16-number local scaling to saved chat notes without hurting long-context retrieval is a core 2026–2028 target.
4. **Hybrid 2-Bit Experts + 4-Bit/8-Bit Routers for Mixture-of-Experts:** Mixture-of-Experts models store hundreds of billions of total weights while activating only a small slice per word. Compressing inactive expert weights to 2-bit or 1.58-bit while keeping router gates and shared layers in 8-bit or `NVFP4` offers large memory savings with minimal quality drift.
5. **Four Mandatory Checks Before Shipping 4-Bit Weights to Live Users:**
   - **Task-Specific Accuracy Gate:** Measure pass@1 on coding (`HumanEval` / `LiveCodeBench`), multi-step math (`GSM8K` / `MATH`), and long-context retrieval—never rely on average word-prediction score alone, because outlier clipping can hide behind tiny average drift while breaking strict JSON or code syntax.
   - **Real Production Calibration Prompts:** For post-training compression (`AWQ`, `GPTQ`, `SmoothQuant`, `NVFP4` calibration), feed representative production prompts covering code, multilingual text, and tool-calling schemas so real outlier channels are captured.
   - **Multi-User Speed Sweep:** Measure word-generation latency and total throughput at `1, 8, 16, 32, and 64` simultaneous users on the exact target GPU to verify that unpacking does not lose to native 8-bit at busy hours.
   - **5% Live Trial Guardrail:** Run a 5% live shadow or canary trial against the 16-bit or 8-bit reference before moving 100% of production traffic onto a 4-bit checkpoint.
6. **Measurement Boundary:** Weight sizes and H100/Blackwell wire-time lower bounds in this monograph are derived from published chip specifications and peer-reviewed papers (`SmoothQuant`, `AWQ`, `GPTQ`, `OCP MX`, NVIDIA Blackwell `FP4`, Microsoft `BitNet b1.58`). Real production speedups depend on live conversation length, concurrent user count, and kernel efficiency, and must be measured on target silicon before capacity commitments.
