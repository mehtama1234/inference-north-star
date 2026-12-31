# Public Launch Kit — Inference North Star (`v32.0.0`)

Ready-to-publish launch materials for Hacker News (`Show HN`), GitHub Releases (`v32.0.0`), LinkedIn, X, and the First-30-Days Community Onboarding Checklist. Every claim is written in plain everyday English, anchored to everyday units, and explicitly separates **Proven Live Today** software measurements from **Pre-Hardware Estimates**.

---

## 1. Hacker News (`Show HN`) Launch Post

**Title:**  
`Show HN: Inference North Star (v32.0.0) – Open-source chip-neutral AI router & shadow pilot kit`

**Body:**  
Hi HN,

Every time a 70B-parameter language model writes one output word at 16-bit precision, the server has to read roughly 140 GB of saved model weights—about **35 HD movies** of data—across off-chip memory wires just to run a single step of arithmetic. At low concurrency, a $40,000 GPU spends up to 99% of its time waiting on those memory wires.

Meanwhile, two things happened over the past year:
1. Reading a long prompt (like a **300-page book** of ~100,000 words) and writing a reply word-by-word have opposite hardware needs, so mixed-chip clusters (existing GPUs paired with fast memory-bandwidth or SRAM chips like d-Matrix, Positron AI, Etched, or Rebellions) make strong physical sense.
2. Major chipmakers acquired most of the independent cross-chip serving tools, leaving enterprises worried about single-brand lock-in and 6-month software porting projects.

We built **Inference North Star** (`Apache-2.0`), an open-source, chip-neutral control server that sits behind one standard OpenAI-compatible URL (`POST /v1/chat/completions` and `POST /v1/batches`) and handles:
- Splitting prompt-reading and answer-writing across mixed chips, plus 4-bit (FP4) and shared KV-cache planning.
- Automated math-accuracy checks and gradual `5% -> 25% -> 100%` rollouts for low-level chip kernels, with automatic failover to a healthy backup server.
- Hard local privacy locks (`air_gapped` / `NEVER_SPILL_OFF_PREM`), local PII scanning (`pii_guard.py`), `SHA-256` tamper-evident audit chains, and 10-control SOC2/HIPAA/GDPR compliance checks.
- Air-cooled 20 kW rack power modeling and hardware financing stress calculators.

**Try it locally in 60 seconds (no external GPUs required):**
```bash
pip install -e .
python quickstart.py --dry-run
python server.py   # opens 3 live web screens on http://127.0.0.1:8765
```

Repo: `<GITHUB_URL>` | Live Explorer: `<LIVE_DEMO_URL>`

### Honest FAQ: What Is Proven Live Today vs. Pre-Hardware Estimates?

**Q: What is actually measured live on real software right now (`gateway_http_measured_locally: true`)?**  
- **410/410** automated software checks passing (`pytest`).
- **12 ms** local privacy lock and PII scan overhead (one twenty-fifth of a single **300 ms eye blink**).
- **0.28 s** (280 ms) automatic backup server failover (faster than one **300 ms eye blink**).
- **0** private `air_gapped` prompts or outage alerts leaked outside local network walls, verified with `SHA-256` hash-chain checks (`GET /api/audit-verify`).

**Q: What is still a pre-hardware analytical estimate (`measured_on_silicon: false`)?**  
- **−41.8%** modeled serving cost reduction (**41.8 cents saved per $1** of AI serving spend).
- **16.72 kW** modeled air-cooled mixed-chip rack draw (roughly the electricity of **~14 average U.S. homes**, compared to 100+ U.S. homes for a 120 kW liquid-cooled rack).
- **$3.68M** modeled 3-year cluster savings (raising **cents kept per $1 of sales**).
- **$3.92/$1** stress-tested hardware loan cushion (**$3.92 earned per $1 owed**).  
All four numbers come from published hardware datasheets and circuit/rack physics models. We deliberately label them `measured_on_silicon: false` until physical chip lab sign-offs are recorded and published.

**Q: Why not wait until physical silicon benchmarks are done to open-source?**  
Because enterprise teams can run the 30-day shadow-mode control plane on their existing servers today, verify zero leaks and failover reliability on their real prompt mix, and plug Layer 6 evaluation tools (like Collinear AI, Patronus AI, or Lakera) straight above the gateway before spending a dollar on new chips.

Happy to answer any technical questions on the router, failover path, or rack physics math.

---

## 2. GitHub `v32.0.0` Release Notes

### Release `v32.0.0` — Enterprise Shadow-Mode Pilot, Partner Co-Sell & Public Launch Kit

**Summary:**  
`v32.0.0` packages **Inference North Star** for public community adoption, enterprise 30-day shadow-mode evaluations, and joint partner deployments with challenger chipmakers and Layer 6 AI trust providers.

#### What Is New in `v32.0.0`
- **Zero-Risk 30-Day Shadow-Mode Pilot Agreement (`docs/30-DAY-SHADOW-MODE-PILOT-AGREEMENT.md`):** Plain-English 1-page pilot structure for hospitals, banks, and AI teams with zero app rewrite, zero private data egress, Week 1–4 milestones, objective Day-30 graduation criteria, and zero-obligation opt-out.
- **Partner Technical & Co-Sell Briefs (`docs/PARTNER-COSELL-BRIEFS.md`):** Dedicated 1-page technical and co-sell briefs for **Chip Challengers** (d-Matrix, Positron AI, Etched, Rebellions) and **Layer 6 Trust Partners** (Collinear AI / Collinear Labs, Patronus AI, Lakera).
- **Public Launch & Community Onboarding Kit (`docs/PUBLIC-LAUNCH-KIT.md`):** Ready-to-publish Show HN post, v32.0.0 release notes, LinkedIn and X threads, and a 30-day contributor onboarding checklist.
- **Automated GTM & Honesty Guardrails (`tests/test_gtm_and_launch_kit.py`):** Continuous verification enforcing plain everyday English, everyday unit anchors, partner coverage, and strict separation between live local measurements and pre-hardware estimates.

#### Verification Scorecard (`v32.0.0`)

| Status | Metric | Value | Everyday Reference |
| :--- | :--- | :--- | :--- |
| **Proven Live Today** | Automated Test Suite | **410/410** passing | 100% software guardrail pass rate |
| **Proven Live Today** | Local Privacy Lock (`pii_guard.py`) | **12 ms** | 1/25th of one **300 ms eye blink** |
| **Proven Live Today** | Automatic Backup Switch | **0.28 s** | Faster than one **300 ms eye blink** |
| **Proven Live Today** | Off-Premise Private Leaks | **0** | Zero private files leaving local walls |
| **Pre-Hardware Estimate** | Modeled Serving Cost Change | **−41.8%** | **41.8 cents saved per $1** spent |
| **Pre-Hardware Estimate** | Air-Cooled Mixed-Chip Rack Power | **16.72 kW** | Electricity of **~14 average U.S. homes** |
| **Pre-Hardware Estimate** | Modeled 3-Year Cluster Savings | **$3.68M** | Direct lift to **cents kept per $1 of sales** |
| **Pre-Hardware Estimate** | Stress-Tested Loan Cushion | **$3.92/$1** | **$3.92 earned per $1 owed** |

#### Quickstart Commands
```bash
pip install -e .
python quickstart.py --dry-run
python north_star_cli.py verify-all
docker compose -f deploy/docker-compose.yml up
```

---

## 3. LinkedIn & X Plain-English Announcement Threads

### LinkedIn Post

Most enterprise AI teams hit the same wall once their app reaches real users: answering live requests becomes their largest cloud bill, eating directly into **cents kept per $1 of sales**.

The physical cause is straightforward. When a 70B-parameter AI model writes one reply word at 16-bit precision, the server has to move roughly 140 GB of saved numbers—about **35 HD movies** of data—across chip memory wires. Reading a long prompt (like a **300-page book**) needs heavy math; writing the answer word-by-word needs fast memory bandwidth.

New inference chips from teams like **d-Matrix**, **Positron AI**, **Etched**, and **Rebellions** target that memory bottleneck directly. Yet hospitals, banks, and AI engineering leaders still hesitate because nobody wants single-brand lock-in or a 6-month software rewrite.

Today we are publishing **Inference North Star `v32.0.0`** (Apache-2.0): chip-neutral control software that sits behind one OpenAI-compatible URL, splits reading and writing across mixed chips, locks private data inside local walls, and plugs cleanly beneath Layer 6 evaluation and security tools like **Collinear AI (Collinear Labs)**, **Patronus AI**, and **Lakera**.

We keep a strict line between what is **Proven Live Today** and what is a **Pre-Hardware Estimate**:
- **Proven Live Today (`gateway_http_measured_locally: true`):** `410/410` automated software checks passing, `12 ms` local privacy lock (1/25th of a **300 ms eye blink**), `0.28 s` automatic backup switch (faster than one eye blink), and `0` private data leaks.
- **Pre-Hardware Estimates (`measured_on_silicon: false`):** `−41.8%` modeled serving cost, `16.72 kW` air-cooled rack draw (**~14 average U.S. homes**), `$3.68M` modeled 3-year savings, and a `$3.92/$1` stress-tested loan cushion (**$3.92 earned per $1 owed**).

If your team wants to test mixed-chip routing on your own prompts with zero app rewrite and zero private files leaving your network, our 1-page **Zero-Risk 30-Day Shadow-Mode Pilot Agreement** is live in the repo: `<GITHUB_URL>`.

---

### X (Twitter) Thread (7 Posts)

**1/7**  
We just released **Inference North Star `v32.0.0`** (Apache-2.0): open-source, chip-neutral control software for mixed-chip AI serving, plus a 1-page 30-Day Shadow-Mode Pilot kit for hospitals, banks, and AI teams. Here is the plain-English breakdown (and what is live vs. modeled): `<GITHUB_URL>`

**2/7**  
Why mixed chips? Writing one reply word on a 70B model at 16-bit precision moves ~140 GB of saved weights—roughly **35 HD movies**—across memory wires. Reading a **300-page book** prompt needs heavy arithmetic; writing replies needs fast memory reads. One chip type stays idle on half the job.

**3/7**  
Challenger chips (**d-Matrix**, **Positron AI**, **Etched**, **Rebellions**) attack that bottleneck, but enterprise buyers fear single-brand lock-in and 6-month rewrites. Inference North Star sits behind 1 OpenAI-compatible URL (`POST /v1/chat/completions`) so teams can add new chips beside existing GPUs with zero app rewrite.

**4/7**  
What is **Proven Live Today** (`gateway_http_measured_locally: true`):  
- **410/410** automated software checks passing  
- **12 ms** local privacy lock (1/25th of a **300 ms eye blink**)  
- **0.28 s** automatic backup switch (faster than one **300 ms eye blink**)  
- **0** private `air_gapped` prompts or alerts leaked outside local walls

**5/7**  
What is a **Pre-Hardware Estimate** (`measured_on_silicon: false`, awaiting physical lab sign-off):  
- **−41.8%** modeled serving cost (**41.8 cents saved per $1**)  
- **16.72 kW** air-cooled rack draw (**~14 average U.S. homes**)  
- **$3.68M** modeled 3-year savings (higher **cents kept per $1 of sales**)  
- **$3.92/$1** loan cushion (**$3.92 earned per $1 owed**)

**6/7**  
Lower hardware cost only works if answer quality and safety stay verified. Layer 6 trust tools—**Collinear AI (Collinear Labs)** for task grading, **Patronus AI** for hallucination checks, and **Lakera** for prompt defense—plug straight above our gateway to guard every `5% -> 25% -> 100%` rollout.

**7/7**  
Want to test it locally in 60 seconds with zero GPUs?  
`pip install -e .`  
`python quickstart.py --dry-run`  
`python server.py`  
Full 30-day shadow pilot agreement, partner co-sell briefs, and live web console are in the repo: `<GITHUB_URL>`

---

## 4. First-30-Days Community Onboarding Checklist

| Window | Target Audience | Concrete Action Items | Verification Output |
| :--- | :--- | :--- | :--- |
| **Day 1** | New Open-Source Developers | Clone repo, install with `pip install -e .`, run `python quickstart.py --dry-run`, and launch `python server.py` to inspect `/`, `/ops.html`, and `/api-docs.html`. | Local `HTTP 200` on `/api/health` and clean walkthrough output. |
| **Week 1** | Contributors & Reviewers | Run `python -m pytest -q` (confirm **410/410**+ checks pass) and `python north_star_cli.py verify-all`. Review `CONTRIBUTING.md` and `AGENTS.md` for plain-English and honesty rules. | Signed local verification receipt with zero test failures. |
| **Week 2** | Chip-Team & Kernel Engineers | Add a hardware specification profile or upstream connector test for **d-Matrix**, **Positron AI**, **Etched**, or **Rebellions**; verify automatic **0.28 s** failover under simulated stall. | Passing PR with `measured_on_silicon` flag accurately set (`false` for datasheet models, `true` only with attached lab receipt). |
| **Week 3** | Layer 6 Trust & Security Teams | Connect **Collinear AI (Collinear Labs)**, **Patronus AI**, or **Lakera** evaluation hooks in staging; verify `12 ms` local PII lock (`pii_guard.py`), `0` off-premise leaks, and `GET /api/audit-verify`. | Clean `GET /api/compliance-audit` 10-control report and verified `SHA-256` chain. |
| **Week 4** | Enterprise Design Partners | Complete Day-30 Shadow-Mode Pilot scorecard (`docs/30-DAY-SHADOW-MODE-PILOT-AGREEMENT.md`), publish anonymized latency/privacy findings, and decide whether to schedule Phase 2 physical chip lab bring-up. | Signed Day-30 Pilot Scorecard and optional Phase 2 lab plan. |
