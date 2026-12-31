# Volume 3A: Storing Saved Numbers with Fewer Digits (4-Bit to 1.58-Bit)

**Series:** Inference North Star — Volume 3 (Trend 3: Moving Fewer Bytes & Checking Multiple Words at Once)  
**Scope:** Weight and activation quantization physics, outlier channel mechanics, micro-block scaling (`NVFP4` and `MXFP4`), native ternary arithmetic (`BitNet b1.58`), hardware de-quantization limits, and 2027–2031 silicon direction.

---

## In 15 Seconds (Zero Tech Background)

Every time an AI writes a single word, the computer chip must pull tens of billions of fixed saved numbers across copper memory wires, leaving its math circuits sitting idle while waiting for data. Storing each saved number with 4 binary digits instead of 16 cuts the data moved across those copper wires by 4×, and guessing 5 words ahead lets the chip check 5 words during that exact same single wire read—attacking the same copper wire limit from both sides.

---

## 1. What Problem Is Being Solved

During text generation (autoregressive decoding), a dense 70-billion-parameter language model must read all 70 billion of its fixed weights from off-chip High Bandwidth Memory (HBM) across copper package traces to generate **one single token** (roughly three-quarters of an English word). On a standard NVIDIA H100 SXM5 chip, peak 16-bit compute is **989 TFLOPS**, while HBM3 memory bandwidth is **3.35 TB/s** (3,350 GB/s). Because generating one word for one user executes only ~140 billion floating-point operations (`2 × 70B`), the arithmetic intensity is **~1 FLOP per byte moved** against a hardware ridge point of **295 FLOPs per byte** (`989,000 / 3,350`). Over 99% of the chip's math circuits sit idle during every single generated word.

Shrinking the number of binary digits (bits) used to store each weight directly reduces the total bytes transferred per generated word and lowers the number of GPUs required to hold the model:

| Precision Format | Bits / Weight (Effective) | Bytes / Weight | 70B Weight Transfer / Word | Ideal H100 Wire Time (3.35 TB/s) | Wire Reduction vs. 16-Bit | Minimum 80 GB Chips (Weights Only) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **BF16 / FP16 (Baseline)** | 16.00 bits | 2.0000 B | **140.0 GB** | ~41.8 ms (~24 words/s) | 1.0× | 2 chips |
| **FP8 (E4M3)** | 8.00 bits | 1.0000 B | **70.0 GB** | ~20.9 ms (~48 words/s) | 2.0× | 1 chip (tight) |
| **NVIDIA NVFP4 (16-num group)** | 4.50 bits | 0.5625 B | **39.4 GB** | ~11.8 ms (~85 words/s) | 3.55× | 1 chip (40 GB free) |
| **OCP MXFP4 (32-num group)** | 4.25 bits | 0.5313 B | **37.2 GB** | ~11.1 ms (~90 words/s) | 3.76× | 1 chip (42 GB free) |
| **Raw 4-Bit (No scale overhead)** | 4.00 bits | 0.5000 B | **35.0 GB** | ~10.4 ms (~96 words/s) | 4.0× | 1 chip (45 GB free) |
| **BitNet b1.58 (Native Ternary)** | 1.58 bits | ~0.2000 B | **14.0 GB** | ~4.2 ms (~238 words/s) | 10.0× | 1 chip (66 GB free) |

*(Measurement Note: Ideal wire times reflect raw weight-read lower bounds at peak 3.35 TB/s HBM3 bandwidth before KV-cache reads, kernel launch overhead, and typical 15–25% memory controller efficiency losses.)*

### Why Naive 4-Bit Compression Fails: The `+24.0` Outlier Trap

If shrinking from 16 bits to 4 bits cuts wire transfer from **140 GB to 35 GB**, why did early 4-bit quantization schemes produce degraded or incoherent text? The root failure is **outlier distortion under a shared scale**.

Consider a single row of 4,096 numbers inside a transformer linear projection:
- **4,095 ordinary numbers** clustered tightly between `-0.50` and `+0.50`.
- **1 extreme outlier** equal to `+24.0`.

A signed 4-bit integer provides only 15 symmetric quantization levels (`-7` to `+7`). If all 4,096 numbers share one single scale factor sized to avoid clipping the largest value:

$$\text{step size } s = \frac{24.0}{7} \approx 3.43$$

Now divide every ordinary number in `[-0.50, +0.50]` by `3.43`:
- `+0.48 / 3.43 = +0.140` → rounds to **`0`**
- `-0.44 / 3.43 = -0.128` → rounds to **`0`**
- `+0.21 / 3.43 = +0.061` → rounds to **`0`**

Every single ordinary weight in the row collapses to exact `0`. One extreme value out of 4,096 wipes out 99.98% of the numeric signal in that layer, destroying multi-step reasoning, code syntax, and factual recall.

### How Micro-Block Scaling (`NVFP4` and `MXFP4`) Isolates Outliers

Modern 2025–2026 hardware formats solve the outlier trap by replacing one row-wide scale with **micro-block scaling**, assigning a dedicated 8-bit scale multiplier to every tiny group of 16 or 32 consecutive numbers:

1. **NVIDIA NVFP4 (Blackwell B200 / GB200):**
   - **Group Size:** 16 consecutive FP4 (`E2M1`: 1 sign bit, 2 exponent bits, 1 mantissa bit) numbers share one **8-bit floating-point (`E4M3`) scale factor**, backed by a second-level FP32 per-tensor scale.
   - **Storage Overhead:** `8 bits / 16 numbers = +0.50 bits per number`, giving **4.50 effective bits** (0.5625 bytes/weight, 39.4 GB for 70B).
   - **Outlier Containment:** The `+24.0` outlier only widens the step size for its own 16-number group (Group 256). The other 255 groups (4,080 ordinary numbers) keep tight local step sizes near `0.50 / 7 = 0.071`, preserving full local resolution and holding accuracy loss to **0.3%–0.6%** (well under 1%).
2. **OCP MXFP4 (Open Compute Project Standard — Blackwell & AMD MI355X):**
   - **Group Size:** 32 consecutive FP4 (`E2M1`) numbers share one **8-bit power-of-two shared exponent (`E8M0`)**.
   - **Storage Overhead:** `8 bits / 32 numbers = +0.25 bits per number`, giving **4.25 effective bits** (0.53125 bytes/weight, 37.2 GB for 70B).
   - **Outlier Containment:** Isolates extreme values to 32-number blocks with **< 1.0%** accuracy degradation across standard language and coding benchmarks while maintaining an open cross-vendor specification.

### Native 1.58-Bit Ternary (`BitNet b1.58`): Replacing Multipliers with Adders

Pushing below 4 bits alters not only copper wire transfers, but the arithmetic logic unit itself. In **BitNet b1.58** (Microsoft Research, 2024–2025), weights are trained natively from scratch using Straight-Through Estimation (STE) and AbsMean quantization to take strictly three discrete values: `{-1, 0, +1}`. Because $\log_2(3) \approx 1.585$ bits, five ternary weights pack cleanly into a single 8-bit byte (`3^5 = 243 < 256`), shrinking a 70B model to **~14.0 GB**—a **10× wire reduction** versus 16-bit BF16.

### Inside 4-Bit Floating Point (`FP4 E2M1`): Exact Representable Grid

Unlike uniform 4-bit integers (`INT4`), hardware 4-bit floating-point (`E2M1`: 1 sign bit, 2 exponent bits, 1 mantissa bit) allocates denser spacing near zero—matching the bell-shaped distribution of neural network weights. Every 4-bit code represents one of only 16 exact values:

| Sign | Positive Representable Values (`E2M1`) | Negative Representable Values (`E2M1`) | Spacing Property |
| :--- | :--- | :--- | :--- |
| **Subnormal & Small** | `0.0, 0.5, 1.0, 1.5` | `-0.0, -0.5, -1.0, -1.5` | Fine 0.5 step near zero where >70% of weights cluster |
| **Mid-Range** | `2.0, 3.0` | `-2.0, -3.0` | Step size widens to 1.0 |
| **Upper Tail** | `4.0, 6.0` | `-4.0, -6.0` | Step size widens to 2.0 to absorb moderate peaks |

When paired with a 16-number `E4M3` floating-point scale (`NVFP4`), each tiny block rescales its local maximum directly onto `6.0`, maximizing utilization of all 16 `E2M1` levels. In contrast, `MXFP4` uses a power-of-two `E8M0` shared exponent (strictly `2^e`), which is cheaper in silicon area and saves 0.25 bits per weight, but leaves up to 1.99× unused dynamic-range headroom when a block's maximum falls just above a power of two.

### Weight-Only vs. Weight-and-Activation Quantization

Quantizing weights (`W4A16`) reduces off-chip HBM wire reads during low-batch decoding, where weight reads dominate runtime. However, when concurrency climbs to 32–128 users and the chip becomes compute-bound, matrix multiplications still execute at 16-bit speed unless **activations are also quantized** (`W8A8` or `W4A4`):

- **`W4A16` (Weight-Only INT4, e.g., AWQ / GPTQ on H100):** Cuts wire transfers 3.7× for 1–8 users, but forces CUDA/vector cores to de-quantize 4-bit weights to BF16 in registers before Tensor Core execution. Above ~16–32 concurrent users, register unpack overhead caps throughput below native FP8.
- **`W8A8` (FP8 E4M3 on Hopper / MI300X):** Halves wire volume AND doubles Tensor Core peak FLOPS (1,979 TFLOPS on H100), delivering balanced speedups across both low-batch and high-batch regimes.
- **`W4A4` (Native NVFP4 / MXFP4 on Blackwell / MI355X):** Cuts wire volume ~3.6×–3.8× AND raises peak Tensor Core throughput to 4× BF16, eliminating the software unpack wall entirely across all batch sizes.

Crucially, multiplying an activation $x_i$ by `-1`, `0`, or `+1` requires **zero floating-point multipliers**. The inner product collapses into conditional integer additions and subtractions:

$$y = \sum_{w_i = +1} x_i - \sum_{w_j = -1} x_j$$

On standard 7 nm / 4 nm CMOS silicon, an 8-bit or 16-bit integer addition consumes roughly an order of magnitude less energy and transistor area than a 16-bit floating-point multiply-accumulate (MAC) unit. Native ternary weights attack both off-chip wire energy and on-chip compute energy simultaneously.

---

## 2. Why It Is Physically & Economically Hard (Deep 5 Whys)

- **Why 1 — Why can't engineers simply round existing 16-bit models down to 4 bits or 1.58 bits after training?**  
  Because transformer layers systematically concentrate large numeric magnitudes into a tiny fraction (<1%) of channels. Under coarse per-tensor or per-row scales, those extreme values force the quantization grid so wide that ordinary weights and activations round to zero, collapsing reasoning, coding, and math accuracy.

- **Why 2 — Why do transformer architectures generate extreme outlier channels in the first place?**  
  Deep transformer blocks rely on softmax attention and additive residual connections spanning 60 to 128 layers. During gradient descent, a small subset of feature dimensions naturally evolves into high-magnitude variance anchors and attention sinks, growing 20× to 100× larger than neighboring channels. Post-training rounding cannot erase these outliers without re-balancing the mathematical transform between activations and weights.

- **Why 3 — Why doesn't storing weights in 4 bits automatically deliver a 4× speedup on older chips like NVIDIA A100 or H100?**  
  Because silicon without native 4-bit tensor circuits must unpack 4-bit weights back into 16-bit (`BF16`) or 8-bit (`FP8`) inside general-purpose vector/CUDA registers before feeding the matrix array. That software de-quantization burns instruction-issue slots, register file capacity, and ALU cycles. At low batch sizes (1–4 users), wire savings still win; at moderate batch sizes (16–64 users), de-quantization stalls the math array and erases much of the speedup.

- **Why 4 — Why can't chipmakers immediately drop floating-point multipliers and manufacture 1.58-bit add-only chips?**  
  Designing, verifying, taping out, and building a compiler stack for a datacenter AI accelerator requires 24 to 36 months and $300M–$500M+ in upfront capital. Meanwhile, frontier labs still pre-train flagship models in BF16 and FP8 because 1.58-bit training stability, optimizer precision, and scaling laws at 70B–1T+ parameters are not yet proven at parity with full-precision frontier reasoning models. Building single-format 1.58-bit silicon ahead of frontier model adoption creates severe capital stranding risk.

- **Why 5 (Root Physical & Economic Cause) — Why is bit-width reduction unavoidable despite these hardware and training barriers?**  
  Because moving 1 bit from off-chip HBM across copper package traces consumes **20× to 100× more electrical energy** than multiplying that bit inside on-chip logic, while copper pin density around a silicon die perimeter scales far more slowly than transistor count. Every hardware generation must shrink bits per parameter—and pair those bits with native silicon arithmetic circuits—to reduce latency, rack power, and cost per million output tokens.

---

## 3. State of the Art (2024–2026 Research & Industry)

1. **SmoothQuant (Xiao et al., MIT):** Addresses activation outliers for 8-bit weight + 8-bit activation (`W8A8`) serving by mathematically migrating scaling difficulty from activations into weights (`W' = W · diag(s)`, `X' = X · diag(s)^{-1}`). Because the transform is algebraically exact, it eliminates per-token outlier spikes without retraining.
2. **GPTQ (Frantar et al.):** Applies approximate second-order Hessian updates layer-by-layer to quantize weights to 4 bits (and 3 bits), adjusting remaining unquantized weights within each block to absorb rounding error. Widely used in vLLM and TensorRT-LLM for post-training weight-only INT4 serving.
3. **AWQ — Activation-Aware Weight Quantization (Lin et al., MIT):** Demonstrates that weights are not equally important—protecting just the top **0.1%–1%** of salient weight channels (identified by inspecting input activation magnitudes rather than weight norms) preserves 4-bit quality via simple per-channel scaling without mixed-precision hardware complexity.
4. **OCP MXFP4 & NVIDIA NVFP4 (Blackwell B200 / GB200, AMD MI355X, 2024–2026):** Moves micro-block scaling directly into hardware tensor cores. NVIDIA Blackwell executes native FP4 matrix multiplications at **2× the throughput of FP8** and **4× the throughput of BF16**, applying 16-element FP8 (`NVFP4`) or 32-element E8M0 (`MXFP4`) scales in silicon to eliminate software unpack stalls.
5. **Microsoft BitNet b1.58 (2024–2025, BitNet b1.58 2B4T & `bitnet.cpp`):** Proved that a 2-billion-parameter model trained natively on 4 trillion tokens with `{-1, 0, +1}` weights matches full-precision open models of identical size across language, math, and coding benchmarks. The `bitnet.cpp` inference runtime executes lossless lookup-table and add-only kernels on CPUs at **2×–6× lower energy** and **1.4×–6.2× faster decode latency**.

---

## 4. Competing Approaches & Exact Trade-Offs

| Approach | Effective Bits / Weight | 70B Weight Size | Low-Batch Decode Speedup vs. BF16 | Typical Accuracy Drop | Native Silicon Support (2026) | Main Operational Trade-Off |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **BF16 Baseline** | 16.00 | 140.0 GB | 1.0× | 0.0% (Ref) | All modern GPUs & accelerators | Maximum wire transfer; forces 2–4 chips per 70B model |
| **FP8 (E4M3)** | 8.00 | 70.0 GB | 1.8×–2.0× | 0.1%–0.3% | Hopper, Blackwell, MI300X, MI355X | Mature 2025–2026 serving default; still 2× larger than FP4 |
| **INT4 Weight-Only (AWQ / GPTQ)** | ~4.25 | ~37.0 GB | 2.4×–3.2× | 0.5%–1.5% | Software unpack on A100/H100 | Software de-quantization stalls compute above ~16–32 users |
| **OCP MXFP4 (32-num E8M0)** | 4.25 | 37.2 GB | 3.2×–3.7× | 0.5%–1.0% | Blackwell, AMD MI355X | Open cross-vendor standard; slightly coarser 32-num groups |
| **NVIDIA NVFP4 (16-num E4M3)** | 4.50 | 39.4 GB | 3.1×–3.5× | 0.3%–0.6% | NVIDIA Blackwell only | Tightest 4-bit accuracy via 16-num FP8 scales; single-vendor |
| **BitNet b1.58 (Native Ternary)** | 1.58 | ~14.0 GB | 5.0×–8.5× (projected on add-only silicon) | ~0.0% when trained natively (2B) | CPU (`bitnet.cpp`), prototype NPUs | Requires full pre-training from scratch; no 70B+ frontier weights yet |

---

## 5. Open Unsolved Problems & 2027–2031 Direction

1. **Frontier-Scale Native 1-to-2-Bit Training (70B–1T+ Parameters):** BitNet b1.58 established native ternary parity at 2B parameters, but scaling native 1.58-bit or 2-bit pre-training to frontier reasoning models without late-training loss plateaus, coding regressions, or inflated training token budgets remains an open challenge for 2027–2029.
2. **Hardware Integer-Add & Bit-Serial Compute Arrays:** Current datacenter GPUs still devote substantial die area to FP16/FP8/FP4 floating-point multipliers. Between 2027 and 2031, specialized inference accelerators are expected to integrate native ternary (`{-1, 0, +1}`) and bit-serial add-only arrays that slash compute energy alongside memory-wire energy.
3. **Sub-4-Bit KV-Cache Micro-Scaling:** Once model weights shrink from 140 GB to 35 GB or 14 GB, saved attention states (KV cache) for long 100,000-word contexts become the primary HBM bandwidth consumer. Extending 16-number micro-scaling to KV keys and values without degrading long-context retrieval accuracy is a central 2026–2028 engineering focus.
4. **Joint Quantization-Aware Distillation for MoE Models:** Mixture-of-Experts (MoE) architectures activate only a small fraction of weights per word but store hundreds of billions of total parameters. Compressing inactive expert weights to 2-bit or 1.58-bit while keeping router gates and shared layers in FP8/NVFP4 is emerging as a high-leverage hybrid strategy.
5. **Production Quantization Verification Checklist (Before Rollout):**
   - **Per-Task Accuracy Gate:** Measure pass@1 on coding (HumanEval / LiveCodeBench), multi-step math (GSM8K / MATH), and long-context retrieval—never rely on aggregate perplexity alone, as outlier clipping often hides behind <0.2 perplexity drift while breaking strict JSON or code syntax.
   - **Calibration Set Coverage:** For post-training schemes (AWQ, GPTQ, SmoothQuant, NVFP4 calibration), include representative production prompts across code, multilingual text, and tool-calling schemas so activation outlier channels are accurately profiled.
   - **Batch-Sweep Roofline Check:** Benchmark latency (TPOT) and total throughput at `B = 1, 8, 16, 32, 64` users on the exact target GPU to confirm that software de-quantization does not regress high-batch throughput relative to native FP8.
   - **Rollback Guardrail:** Run a 5% shadow or canary comparison against the BF16/FP8 reference before promoting any 4-bit checkpoint to 100% of live production queries.

6. **Measurement Boundary:** Weight footprint arithmetic and H100/Blackwell wire-time lower bounds in this monograph are derived from published hardware specifications and peer-reviewed papers (SmoothQuant, AWQ, GPTQ, OCP MX, NVIDIA Blackwell FP4, Microsoft BitNet b1.58). Actual production speedups depend on live KV-cache length, concurrency, and fused kernel efficiency, and must be verified on target silicon before capacity commitments.
