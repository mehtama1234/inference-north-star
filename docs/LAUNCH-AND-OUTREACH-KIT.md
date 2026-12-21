# Launch & Outreach Kit — Inference North Star (`v19.0.0`)

Ready-to-paste outreach and launch copy written in plain everyday English (zero analogies, zero hype, honest pre-hardware boundaries). Replace `<GITHUB_URL>` and `<LIVE_DEMO_URL>` once you push and deploy.

---

## 1. Eastlink Capital — Intro Email

**Subject:** Neutral control software for mixed AI chips (28-hour setup, 42% lower estimated cost)

Hi [Name],

Steven Xi backed Databricks early because company data was splitting across competing clouds and needed one neutral software layer. The exact same split is now happening in AI computer chips:

- **One chip type cannot stay busy on both jobs:** Reading a long prompt needs big memory (NVIDIA H100/B200); writing replies word-by-word waits up to 99% idle on copper memory wires and runs 2× faster on fast on-chip memory cards (d-Matrix, Etched, Cerebras).
- **The 15-year software lock-in just shrank:** AI coding tools now write fast step-by-step chip instructions in 28 hours instead of 6 months—making automated math-accuracy checks and 5% live safety trials the real bottleneck.
- **Chipmakers bought the independent tools:** NVIDIA (Groq \$20B, Run:ai, Lepton, CentML, Deci, OctoAI) and Qualcomm (Modular \$3.9B) removed neutral cross-chip software.

We built **Inference North Star**: chip-neutral control software that plugs into any existing OpenAI-compatible app with 1 URL change, splits reading and writing across mixed chips, verifies every chip-code update against exact math before rollout, and locks private customer data strictly inside company walls.

- **Working code today:** 391 passing automated tests, drop-in `/v1/chat/completions` gateway, live control room, Python/Node SDKs, and Docker/Kubernetes/Terraform configs.
- **Honest boundary:** Local HTTP speed is measured live (`gateway_http_measured_locally: true`); our 41.8% lower running cost, 16.72 kW air-cooled rack draw, and 3.92× stress loan cushion are datasheet/simulation estimates (`measured_on_silicon: false`) ready for our 90-day physical hardware bring-up.

Attached: our 10-slide deck and 1-page diligence brief. Live interactive demo: `<LIVE_DEMO_URL>`.

Would love 20 minutes next week to walk through the architecture and 90-day hardware bring-up plan.

Best,
[Your Name]

---

## 2. Design Partner Outreach Email (7-Day Zero-Risk Shadow Pilot)

**Subject:** Cut your live AI serving bill 25–42% with a 1-URL, 7-day shadow test

Hi [Name],

If answering live user requests is now your largest cloud bill, we built an open-source, chip-neutral router (**Inference North Star**) that lets you test mixed-chip savings on your own real prompts with zero code rewrite:

1. Point a staging copy of your app's OpenAI-compatible base URL to our gateway (`POST /v1/chat/completions`).
2. Keep 100% of regulated or private prompts strictly inside your own network (`air_gapped` lock — zero public-cloud spillover).
3. After 7 days, get a signed cost, speed, and math-accuracy comparison report across your real request mix.

No hardware purchase required upfront—just a 1-command Docker run (`<GITHUB_URL>`). Open to a 15-minute setup call this week?

Best,
[Your Name]

---

## 3. Hacker News (`Show HN`) Launch Post

**Title:** Show HN: Inference North Star – Chip-neutral mixed-silicon AI router + 5-Whys course

**Body:**
Hi HN,

Every time an LLM writes one output word, a \$40,000 GPU has to read 70B–400B saved numbers across off-chip memory wires just to run a single step of math—leaving up to 99% of its math circuits idle at low concurrency.

In late 2026, three shifts changed the trade-off:
1. Pairing big-memory GPUs (for prompt reading + saved chat notes) with fast on-chip memory cards (for word-by-word math) runs ~2× faster than 8 identical GPUs.
2. AI coding tools now generate chip-specific kernels hitting ~97% of the hardware speed limit in 28 hours instead of 6 months.
3. Chipmakers acquired nearly every independent compiler/scheduler (Modular, CentML, Deci, OctoAI, Run:ai, Lepton, Groq license), leaving a gap for neutral cross-chip software.

So I built **Inference North Star** (Apache-2.0, zero-dependency Python 3.12 stdlib core + optional Postgres/Redis/OIDC/ASGI 3.0 scale pack, 391 passing tests):
- **Drop-in gateway:** `/v1/chat/completions` + SSE streaming + `model="auto"` cost/latency router + automatic failover.
- **Safety & privacy gates:** Exact-math verification gate, 5% live canary rollout with automatic rollback, private `air_gapped` egress block, and a tamper-evident SHA-256 audit log.
- **Ground-zero course & whitepaper:** A 6-module interactive simulator + 7-chapter first-principles 5-Whys whitepaper explaining the hardware physics from scratch (no analogies, no jargon).

**Important honesty note:** Local HTTP gateway throughput and all 391 software/safety tests are measured live (`gateway_http_measured_locally: true`). Mixed-chip rack power (`16.72 kW` air-cooled vs `28.8 kW` liquid) and `41.8%` cost savings are simulation/datasheet estimates (`measured_on_silicon: false`) until verified on physical mixed-chip racks.

Repo: `<GITHUB_URL>`
Live interactive demo: `<LIVE_DEMO_URL>`
60-second local test: `python quickstart.py --dry-run`

Would love blunt feedback from anyone running vLLM, SGLang, AMD, or custom silicon in production.

---

## 4. X / Twitter Launch Thread (5 Posts)

**1/5**
A \$40,000 AI chip sits up to 99% idle while writing your reply.

Not because the math circuits are slow—because every single word forces the chip to move billions of saved numbers across copper memory wires.

I built **Inference North Star** (open-source, Apache-2.0): chip-neutral control software + a ground-zero first-principles course. `<GITHUB_URL>`

**2/5**
Reading a long prompt and writing a reply are physically opposite jobs:
- Reading: math-limited (fits big-memory NVIDIA chips)
- Writing: wire-limited (runs 2× faster on fast on-chip memory cards like d-Matrix)

Our router splits the two jobs automatically behind a single drop-in `/v1/chat/completions` URL.

**3/5**
AI tools now write step-by-step chip instructions hitting 97% of the chip's speed limit in 28 hours instead of months.

That moves the bottleneck to verification:
- Exact 32-digit math accuracy checks
- 5% live user trials with <2s auto-undo
- Zero cross-customer chat-note leaks

**4/5**
Also included inside the repo (zero tech background needed):
- 6-module interactive hardware simulator (`course/course.html`)
- 7-chapter 5-Whys whitepaper (HTML + MD + 2.1 MB PDF)
- 16-slide conference keynote (with a toggleable plain-English guide on every slide)

**5/5**
Full honesty boundary: local gateway speed and 391 tests are measured live; mixed-chip rack power (16.72 kW air-cooled) and 41.8% cost savings are datasheet estimates (`measured_on_silicon: false`) pending physical rack bring-up.

Try it locally in 60 seconds: `python quickstart.py --dry-run`
Live demo: `<LIVE_DEMO_URL>`

---

## 5. LinkedIn Launch Post

**Most AI companies spend 80–90% of their lifetime chip budget answering live users—not training models.**

The root cause is simple wire physics: modern AI chips multiply numbers 295× faster than their off-chip copper memory wires can carry billions of saved numbers. When answering one user, up to 99% of a \$40,000 chip's math circuits sit idle waiting on wires.

Today I'm open-sourcing **Inference North Star** (Apache-2.0) — a chip-neutral control platform and first-principles engineering suite built to let teams safely mix standard big-memory chips (NVIDIA) with faster specialized challenger chips (d-Matrix, AMD, Etched):

- **Drop-in gateway:** 1 URL change (`/v1/chat/completions`) with automatic cost routing, failover, and strict on-site privacy locks (`air_gapped`).
- **Automated safety gates:** Verifies AI-written chip instructions against exact math, tests on 5% of live requests first, and logs every action in a tamper-evident SHA-256 chain.
- **Enterprise & cloud ready:** 391 passing tests, optional PostgreSQL/Redis/OIDC/ASGI 3.0 scale pack, Docker/Helm/Terraform configs, and 1-command Fly.io / Render deploy.
- **Zero-background learning suite:** A 6-module interactive simulator, 7-chapter 5-Whys whitepaper, and 16-slide keynote deck written in plain everyday English.

*(Honest engineering boundary: local gateway speed and all 391 software tests are measured live; mixed-chip rack power and 41.8% cost savings are simulation estimates — `measured_on_silicon: false` — until verified on physical mixed-chip hardware.)*

Repo: `<GITHUB_URL>`
Live interactive demo: `<LIVE_DEMO_URL>`
