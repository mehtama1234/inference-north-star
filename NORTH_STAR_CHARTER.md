# North Star Charter: Independent Control Software for Mixed-Chip AI

> **Plain Summary:** Run any AI model at the lowest cost and highest speed across any combination of computer chips—automatically, privately, and without being locked into NVIDIA or any single chipmaker.
>
> **Investor Summary:** Independent control and verification software for mixed-chip AI computing—filling the gap left after Qualcomm bought Modular ($3.9B), AMD bought Taalas (~$2.9B), and NVIDIA bought or struck deals with CentML, Deci, OctoAI, Run:ai, Lepton AI, Groq ($20B), and Hugging Face (~$12.9B).

---

## 1. What Problem This Solves (Starting from Zero)

When a person types a question into an AI assistant, computer chips inside a data center read a very large table of stored numbers (called **model weights**) from memory and perform billions of arithmetic calculations to generate the reply.

- The system breaks text into small word-pieces called **tokens** (one token is roughly three-quarters of an English word).
- Running a trained AI model to answer a question is called **inference**.
- Running that model for thousands of people at the same time over a network is called **serving**.

Today, most companies buy both their computer chips and their low-level chip programming software (**CUDA**) from one company: NVIDIA. Newer chipmakers build specialized chips that use less electricity and cost less money for specific parts of AI math. However, companies struggle to use those newer chips for two physical reasons:

1. **Software lock-in:** Low-level math programs written for NVIDIA chips (called **kernels**) do not run on other companies' chips without being rewritten and tested.
2. **Mismatched math stages:** Answering one AI question requires two very different kinds of computer work:
   - **Reading the user's prompt all at once (prefill):** This demands heavy arithmetic speed.
   - **Writing the answer one word-piece at a time (decode):** This requires reading the stored model numbers and conversation memory over and over, which demands fast memory transfer speed rather than raw arithmetic.
   - Inside each step, the math also splits into **Attention** (comparing the new word-piece against earlier word-pieces stored in a temporary memory table called the **Key-Value cache**, or **KV cache**) and the **Feed-Forward Network (FFN)** (multiplying numbers against the main model weights).

Putting all of these stages on one expensive general-purpose chip leaves part of the chip sitting idle while the other part runs at its limit. **Inference North Star** solves this by splitting the work across different chip types automatically, verifying low-level chip math programs before customers use them, and keeping private company data strictly inside the customer's own servers.

---

## 2. Why an Independent Provider Is Needed Now

Between 2024 and 2026, major chipmakers bought nearly every independent AI software and compiler company:

| Acquirer | Acquired Company | Reported Deal Size | Why This Leaves a Gap |
| :--- | :--- | :--- | :--- |
| **Qualcomm** | Modular | **$3.9B** | Formerly independent cross-chip compiler is now owned by one chipmaker. |
| **NVIDIA** | Groq (licensing & talent) | **$20B** | Removes an independent ultra-fast chip competitor and its software team. |
| **NVIDIA** | Hugging Face (pending) | **~$12.9B** | Places the primary open-weight model hub under the dominant chip vendor. |
| **NVIDIA** | CentML, Deci, OctoAI, Run:ai, Lepton AI | Multi-deal roll-up | Pulls independent model-compression and server-scheduling tools into NVIDIA. |
| **AMD** | Taalas | **~$2.9B** | Ties fixed-model silicon software to AMD. |

Once a chipmaker owns a software tool, its business incentive is to sell more of its own chips. Large AI buyers and challenger chipmakers need neutral control software that has no financial bias toward any single hardware vendor.

---

## 3. Core Technical Capabilities

1. **Splitting AI Math Across Mixed Chips (Prefill-Decode and Attention-FFN Disaggregation, or AFD):** Sends prompt-reading and weight-multiplication stages to high-arithmetic chips, while sending word-by-word generation and conversation-memory lookups to high-memory-speed chips.
2. **Automated Math-Program Verification and Gradual Rollout (`5% → 25% → 100%`):** Automated tools can now write custom low-level chip math programs (**kernels**) in hours instead of months—for example, OpenAI and Etched generated chip code in **28 hours** that reached **97%** of the chip's theoretical maximum speed (its **roofline** limit). Before any machine-written code serves paying users, Inference North Star checks its numerical accuracy against trusted reference outputs and shifts live requests gradually—first **5%**, then **25%**, then **100%**—reversing automatically if accuracy slips or response time degrades.
3. **Strict On-Premises Privacy:** Regulated organizations (hospitals, banks, government agencies) can lock sensitive workloads to **air-gapped** local servers, guaranteeing zero requests or alerts ever leave their private network.

---

## 4. Three-Phase Roadmap (Months 1 to 36+)

| Phase | Timeline | Product & Business Model | Key Physical & Financial Metrics |
| :--- | :--- | :--- | :--- |
| **Phase 1: Software-Only First Product** | Days 1–90 through Month 12 | **Track A (AI startups & regulated enterprises):** Drop-in routing software compatible with standard OpenAI and vLLM request formats to cut serving bills.<br>**Track B (challenger chipmakers):** Automated kernel accuracy checker and `5% → 25% → 100%` rollout gate. | **≥25% reduction** in direct serving cost (**Cost of Goods Sold**, or **COGS**); **0** private-data leaks. |
| **Phase 2: Managed Mixed-Chip Server Racks** | Months 12–24 | Standard **20-kilowatt (20 kW)** air-cooled server racks combining complementary chips, funded through a dedicated hardware-owning legal entity (a **Special Purpose Vehicle**, or **SPV**) backed by senior secured private credit. | **$3.68M** saved in upfront equipment purchase cost (**Capital Expenditure**, or **CapEx**) per 32-server SPV; **3.92× vs. 1.26× Debt Service Coverage Ratio (DSCR)** under a 50% revenue drop; **4.64×** more word-pieces generated per watt of electricity (**Tok/W**). |
| **Phase 3: Co-Designed Custom Chiplets (`Sense-to-Silicon`)** | Months 24–36+ | Manufacture small modular silicon pieces (**chiplets**) tailored to the exact math patterns measured from real Phase 1 and Phase 2 customer usage. | Hardware design risk reduced by designing directly from live production usage data rather than estimates. |

### Plain-English Guide to the Phase 2 Financial Numbers
- **Upfront Hardware Savings ($3.68M CapEx saved per 32-server SPV):** Mixing lower-cost specialized chips with general-purpose chips reduces the upfront purchase price of a 32-server cluster by $3.68 million compared to an all-NVIDIA cluster of equal serving capacity.
- **Loan Safety Under Stress (3.92× vs. 1.26× DSCR at -50% revenue):** **Debt Service Coverage Ratio (DSCR)** is annual operating cash divided by annual loan payments. If customer revenue drops by half, a traditional all-NVIDIA financed cluster drops to **1.26×** (barely covering its loan), whereas the lower-cost mixed-chip cluster stays at **3.92×** (earning nearly four times its required loan payment).
- **Electricity Efficiency (4.64× Tok/W in 20 kW air-cooled racks):** Producing **4.64 times** more output word-pieces per watt of electricity allows the racks to run inside standard 20 kW air-cooled data centers without expensive liquid-cooling retrofits.

---

## 5. Measurable 90-Day Milestones

| Target Date | Gate | Concrete Success Criteria | Verification Script |
| :--- | :--- | :--- | :--- |
| **Day 30** | Customer Shadow Pilots | Complete 2–3 Track A shadow pilots (measuring live customer requests side-by-side without disrupting production) proving **≥25% direct cost (COGS) reduction** and **0 data leaks** outside private servers. | `shadow_audit.py` |
| **Day 60** | Real-Hardware Lab Verification | Change the honesty flag `measured_on_silicon` from `false` to `true` on 1–2 real non-NVIDIA chip servers after passing all **5 physical lab checks**. | `silicon_bringup_gate.py` |
| **Day 90** | Commercial & Seed Close | Secure **3 signed design-partner letters of intent** and close an institutional seed funding round with **Eastlink Capital**. | Signed partner agreements |

---

*For the full technical research breakdown and company-by-company market map, see [docs/SOTA-Research-and-Startups-Landscape-2026.md](docs/SOTA-Research-and-Startups-Landscape-2026.md). For software setup and local verification commands, see [README.md](README.md).*
