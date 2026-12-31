# Seed Investor Data Room & 3-Year Financial Model (`inference-north-star`)

> **Verification & Forecast Boundary:**
> - `model_type: "SEED_OPERATING_PROJECTION"`
> - `measured_on_silicon: false` (all 36-month customer ramps, sales projections, burn rates, and mixed-chip rack hardware savings are pre-hardware operating estimates until real silicon passes all 5 physical lab qualification gates in `silicon_bringup_gate.py`).
> - `gateway_http_measured_locally: true` (local HTTP routing, word-by-word streaming, local privacy lock, tamper-evident SHA-256 audit log, and automated software tests are proven live on local host hardware today).

---

## 1. Plain-English Financial Terms Used in This Data Room

Every financial term in this document is defined directly in everyday language:

| Term | Plain-English Meaning |
| :--- | :--- |
| **ARR (Annual Recurring Revenue)** | The yearly sales rate from active paying contracts at the end of a given month (monthly recurring sales multiplied by 12). |
| **Gross Margin** | Cents kept per \$1 of sales after paying the direct costs required to deliver the software or audit service. Example: `82.0%` gross margin means **82¢ kept per \$1 of sales**. |
| **COGS (Cost of Goods Sold)** | Direct costs required to serve paying customers (dedicated support engineering, telemetry hosting, and lab compute used during chip-code audits). |
| **OpEx (Operating Expenses)** | Monthly company running costs: team payroll (salaries, taxes, benefits), cloud testing servers, security audits, legal fees, and administration. |
| **CapEx (Capital Expenditures)** | Upfront purchases of physical equipment owned by the company—specifically our **\$350,000 dedicated physical lab bench** bought in Year 1. |
| **Gross Burn & Net Burn** | **Gross Burn** is total cash spent per month (COGS + OpEx + CapEx). **Net Burn** is total cash spent minus cash collected from customers in that month. |
| **Cash Runway** | Months of cash in the bank before the \$4.5M seed cash balance reaches \$0 if no additional funding is raised. |
| **EBITDA** | Operating profit or loss before interest, taxes, and non-cash accounting write-downs (`Gross Profit - OpEx`). |
| **SPV (Special Purpose Vehicle)** | A separate legal company set up to own financed server cabinets and hold equipment loans without putting the software company's balance sheet at risk. |
| **DSCR (Debt Service Coverage Ratio)** | Dollars of operating profit earned per \$1 of loan principal and interest owed (`$3.92/$1` means \$3.92 earned for every \$1 owed). |

---

## 2. Proven Live Today vs. Pre-Hardware Estimates

Investors should separate what is already verified in code today from what requires our \$350,000 physical lab bench:

- **Proven Live Today (`gateway_http_measured_locally: true`):**
  - OpenAI-compatible HTTP gateway, multi-chip router, local personal/medical data scanner (`pii_guard.py`), fail-closed `air_gapped` privacy lock (`0` external leaks in local tests), crash-safe SQLite write-ahead log (`state_store.py`), SHA-256 hash-chained audit trail, 10-control SOC2/HIPAA/GDPR/NIST compliance checker, and 25-tool Model Context Protocol (MCP) server.
  - Zero external Python dependencies in the core control plane (built on Python 3.12 standard modules).
- **Pre-Hardware Estimates (`measured_on_silicon: false`):**
  - Physical mixed-chip throughput, 16.72 kW air-cooled 4-server cabinet power draw, \$3.68M 32-server equipment purchase savings, `3.92x` stress-tested equipment loan coverage (`spv_underwriter.py`), and all 36-month customer, revenue, and runway forecasts in `financial_model.py`.

---

## 3. Seed Round Summary (\$4.5M Raise & Use of Funds)

We are raising a **\$4,500,000 Seed Round** to fund 24 to 36 months of engineering, physical hardware qualification, and initial enterprise cluster deployments.

### Exact Use of Funds Breakdown (\$4,500,000 Total)

| Allocation Category | Dollar Amount | Share of Raise | Concrete Deliverable Funded |
| :--- | ---: | ---: | :--- |
| **Core Engineering & Chip-Code Safety Team** | \$2,160,000 | 48.0% | Systems engineers hardening the neutral multi-chip router, automated chip-code verification gate, and local air-gapped privacy lock. |
| **Enterprise Sales & Design-Partner Pilots** | \$945,000 | 21.0% | Founding enterprise account executives and field engineers converting free 30-day shadow-mode trials into paid annual cluster licenses. |
| **Dedicated Physical Lab Bench & Qualification Rig** | \$350,000 | 7.8% | Physical 20 kW air-cooled test cabinet, mixed-chip server nodes, calibrated power meters, and thermal probes required to pass all 5 hardware gates in `silicon_bringup_gate.py`. |
| **Security Audits, Compliance & Legal** | \$405,000 | 9.0% | Independent SOC2 Type II audit, HIPAA security validation, Apache-2.0 and enterprise contract counsel, and IP filings. |
| **Cloud CI Infrastructure, Operations & Cash Reserve** | \$640,000 | 14.2% | Continuous automated test runners, customer demo environments, accounting, insurance, and operating cash buffer. |
| **Total Seed Round** | **\$4,500,000** | **100.0%** | **100.0% allocated; 36 months of modeled Base Case runway.** |

The **\$350,000 dedicated physical lab bench** is deployed across Months 2 through 8 (\$50,000/month) so the company converts pre-hardware estimates into real measured silicon receipts (`measured_on_silicon: true`) during Year 1.

---

## 4. Three Revenue Engines & Pricing / Unit Economics Calculator

All revenue projections are generated deterministically by [`financial_model.py`](../financial_model.py) and saved to [`evidence/seed_financial_model.json`](../evidence/seed_financial_model.json).

### The Three Revenue Engines

1. **Engine 1 — Open-Source Core (Apache-2.0, \$0/year):**
   - Free, self-hosted control plane that plugs directly into existing OpenAI and vLLM client code.
   - Drives free 30-day shadow-mode trials (`shadow_audit.py`), allowing enterprise IT teams to verify projected serving-cost reductions on their own server logs before buying.
2. **Engine 2 — Enterprise Neutral Control & Privacy License (\$60,000/year per cluster):**
   - Priced at **\$60,000/year** (\$5,000/month) per managed server cabinet or cluster.
   - Includes hardware-neutral multi-chip routing, local air-gapped privacy enforcement, tamper-evident SHA-256 audit logging, OIDC/JWT identity isolation, and 24/7 enterprise support.
   - Target Gross Margin: **75%–85%** (**75¢–85¢ kept per \$1 of sales**; Base Case modeled at **82.0%** / 82¢ kept per \$1).
3. **Engine 3 — Automated Chip-Code Safety Auditing & Lender Telemetry:**
   - **Per-Chip Safety Audit Fee:** **\$25,000 per audit** to verify custom low-level chip math programs for numerical accuracy (`cosine_similarity >= 0.995`) and staged `5% -> 25% -> 100%` rollout safety before production use.
   - **Ongoing Rack-Health & Lender Telemetry Feed:** **\$18,000/year** (\$1,500/month) per financed cluster (modeled at a **60% attach rate** on paid enterprise clusters), delivering live power, thermal, and loan-covenant DSCR feeds to operators and equipment lenders.
   - Target Gross Margin: **70%–88%** (**70¢–88¢ kept per \$1 of sales**; Base Case modeled at **78.0%** / 78¢ kept per \$1).

### Unit Economics Calculator (Base Case Single Enterprise Cluster)

| Metric | Formula / Calculation | Base Case Value |
| :--- | :--- | ---: |
| Annual License Revenue (Engine 2) | 1 managed cluster × \$60,000/year | \$60,000 / year |
| Expected Telemetry Revenue (Engine 3, 60% attach) | 0.60 × \$18,000/year | \$10,800 / year |
| **Blended Annual Recurring Revenue per Cluster** | \$60,000 + \$10,800 | **\$70,800 / year** |
| Direct Service Delivery Cost (COGS) | (\$60,000 × 18%) + (\$10,800 × 22%) | \$13,176 / year |
| **Annual Gross Profit per Cluster** | \$70,800 - \$13,176 (**81.4¢ kept per \$1**) | **\$57,624 / year** |
| Estimated Sales & Pilot Onboarding Cost (CAC) | 30-day shadow trial + field engineering + sales commission | ~\$28,000 one-time |
| **Gross-Margin Payback Period** | \$28,000 / (\$57,624 ÷ 12 months) | **5.8 months** |
| **3-Year Gross Profit per Cluster (3-Yr LTV)** | 3 years × \$57,624 | **\$172,872** |
| **3-Year LTV-to-CAC Ratio** | \$172,872 / \$28,000 | **6.2x** |

---

## 5. 3-Year Operating & P&L Tables (Conservative / Base / Upside)

All figures below come directly from running `python financial_model.py` (`evidence/seed_financial_model.json`).

### Cross-Scenario Executive Comparison

| Metric | Conservative | Base Case | Upside |
| :--- | ---: | ---: | ---: |
| **Paid Clusters (Y1 / Y2 / Y3 EOY)** | 2 / 10 / 28 | 3 / 18 / 50 | 5 / 28 / 75 |
| **Chip-Code Safety Audits (Y1 / Y2 / Y3)** | 2 / 6 / 14 | 4 / 12 / 28 | 6 / 18 / 40 |
| **Free Apache-2.0 Installs (Y1 / Y2 / Y3)** | 140 / 520 / 1,350 | 250 / 1,000 / 2,800 | 400 / 1,650 / 4,500 |
| **Ending Headcount (Y1 / Y2 / Y3)** | 6 / 9 / 11 | 8 / 10 / 14 | 9 / 13 / 18 |
| **Year 1 Ending ARR** | \$204,667 | \$349,333 | \$554,000 |
| **Year 2 Ending ARR** | \$858,000 | \$1,578,000 | \$2,436,000 |
| **Year 3 Ending ARR** | \$2,336,000 | \$4,240,000 | \$6,310,000 |
| **Year 3 Blended Gross Margin (¢ kept per \$1)** | 76.7% (76.7¢) | 80.7% (80.7¢) | 83.7% (83.7¢) |
| **Cash Runway (Months of Cash in Bank)** | 32 months | 36 months (full 3-yr horizon) | 36 months (cash-flow positive M35) |
| **Ending Cash at Month 24 (End of Year 2)** | \$1,076,120 | \$918,200 | \$733,345 |
| **Ending Cash at Month 36 (End of Year 3)** | -\$288,960 | \$55,780 | \$347,070 |

### Base Case Detailed 3-Year P&L & Cash Flow

| Line Item | Year 1 | Year 2 | Year 3 |
| :--- | ---: | ---: | ---: |
| Paid Enterprise Clusters (EOY) | 3 | 18 | 50 |
| Rack-Health Telemetry Feeds (EOY) | 2 | 11 | 30 |
| Chip-Code Safety Audits Completed | 4 | 12 | 28 |
| Headcount (Eng / HW Bench / Sales = Total) | 5 / 2 / 1 = 8 | 6 / 2 / 2 = 10 | 8 / 2 / 4 = 14 |
| Engine 2 Revenue (Enterprise Control License) | \$100,000 | \$650,000 | \$2,060,000 |
| Engine 3 Revenue (Chip Audits + Lender Telemetry) | \$90,000 | \$440,000 | \$1,141,000 |
| **Total Recognized Revenue** | **\$190,000** | **\$1,090,000** | **\$3,201,000** |
| Direct Service Delivery Cost (COGS) | \$38,800 | \$213,000 | \$619,420 |
| **Gross Profit** | **\$151,200** | **\$877,000** | **\$2,581,580** |
| **Blended Gross Margin (¢ kept per \$1)** | **79.6% (79.6¢)** | **80.5% (80.5¢)** | **80.7% (80.7¢)** |
| Operating Expenses (Payroll + Non-Payroll OpEx) | \$1,776,000 | \$2,484,000 | \$3,444,000 |
| **Operating Profit / Loss (EBITDA)** | **-\$1,624,800** | **-\$1,607,000** | **-\$862,420** |
| Dedicated Physical Lab Bench CapEx | \$350,000 | \$0 | \$0 |
| Average Monthly Gross Burn | \$180,400 | \$224,750 | \$338,618 |
| Average Monthly Net Burn | \$164,567 | \$133,917 | \$71,868 |
| **Ending Cash Balance (Starts at \$4,500,000)** | **\$2,525,200** | **\$918,200** | **\$55,780** |
| **Ending Annual Recurring Revenue (ARR)** | **\$349,333** | **\$1,578,000** | **\$4,240,000** |

### Conservative vs. Upside 3-Year P&L Summary

| Scenario & Line Item | Year 1 | Year 2 | Year 3 |
| :--- | ---: | ---: | ---: |
| **Conservative — Total Revenue** | \$110,500 | \$597,500 | \$1,748,000 |
| **Conservative — Gross Profit (Blended GM)** | \$83,770 (75.8%) | \$457,350 (76.5%) | \$1,340,920 (76.7%) |
| **Conservative — OpEx + Lab CapEx** | \$1,751,000 | \$2,214,000 | \$2,706,000 |
| **Conservative — Ending Cash / Ending ARR** | \$2,832,770 / \$204,667 | \$1,076,120 / \$858,000 | -\$288,960 / \$2,336,000 |
| **Upside — Total Revenue** | \$297,500 | \$1,684,000 | \$4,787,500 |
| **Upside — Gross Profit (Blended GM)** | \$248,175 (83.4%) | \$1,408,170 (83.6%) | \$4,005,725 (83.7%) |
| **Upside — OpEx + Lab CapEx** | \$2,249,000 | \$3,174,000 | \$4,392,000 |
| **Upside — Ending Cash / Ending ARR** | \$2,499,175 / \$554,000 | \$733,345 / \$2,436,000 | \$347,070 / \$6,310,000 |

---

## 6. Sensitivity Analysis (What If Sales Are Slower or Deals Are Smaller?)

To test downside resilience without cutting engineering headcount, we stress-test the **Base Case** against two common enterprise risks: (1) sales cycles taking **3 months longer**, (2) average contract prices coming in **25% smaller**, and (3) **both happening at the same time**.

| Stress Case | Sales Delay | Deal Size | Year 1 ARR | Year 2 ARR | Year 3 ARR | Delta vs. Base Y3 ARR | Ending Cash (Y2) | Cash Runway |
| :--- | :---: | :---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Base Case (Baseline)** | 0 mo | 1.00x | \$349,333 | \$1,578,000 | \$4,240,000 | \$0 | \$918,200 | **36 months** |
| **Sales Take 3 Months Longer** | +3 mo | 1.00x | \$204,667 | \$1,274,000 | \$3,670,000 | -\$570,000 | \$671,360 | **27 months** |
| **Average Deal Size 25% Smaller** | 0 mo | 0.75x | \$262,000 | \$1,183,500 | \$3,180,000 | -\$1,060,000 | \$661,150 | **28 months** |
| **Combined Stress (+3 mo AND -25%)** | +3 mo | 0.75x | \$153,500 | \$955,500 | \$2,752,500 | -\$1,487,500 | \$476,020 | **26 months** |

**Key Takeaway:** Even if enterprise procurement takes 3 months longer **and** average deal sizes are 25% smaller simultaneously, the company still retains **26 months of cash runway** (leaving **\$476,020** in the bank at the end of Year 2)—comfortably above an 18-month Series A milestone window while keeping the full \$350,000 physical lab bench intact.

---

## 7. Seed Investor Data Room Index

Every claim, calculation, and software control in this data room links directly to runnable code, automated tests, and published evidence in this repository:

### Financial & Commercial Artifacts
- **Executable 3-Year Financial Model:** [`financial_model.py`](../financial_model.py) (`python financial_model.py`)
- **Generated Financial Model JSON Receipt:** [`evidence/seed_financial_model.json`](../evidence/seed_financial_model.json)
- **Financial Model Automated Invariant Tests:** [`tests/test_financial_model.py`](../tests/test_financial_model.py) (`pytest -q tests/test_financial_model.py`)
- **32-Node Equipment SPV Underwriting & `-50%` Price-Stress Engine:** [`spv_underwriter.py`](../spv_underwriter.py) · [`evidence/spv_credit_underwriting.json`](../evidence/spv_credit_underwriting.json)
- **30-Day Shadow-Mode Pilot Agreement:** [`docs/30-DAY-SHADOW-MODE-PILOT-AGREEMENT.md`](30-DAY-SHADOW-MODE-PILOT-AGREEMENT.md)
- **Partner Co-Sell Briefs & Public Launch Kit:** [`docs/PARTNER-COSELL-BRIEFS.md`](PARTNER-COSELL-BRIEFS.md) · [`docs/PUBLIC-LAUNCH-KIT.md`](PUBLIC-LAUNCH-KIT.md)
- **Eastlink Capital Pitch Deck & Executive One-Pager:** [`evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html`](../evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html) · [`evidence/Eastlink-Capital-Executive-One-Pager.html`](../evidence/Eastlink-Capital-Executive-One-Pager.html)

### Product, Architecture & Technical Diligence
- **Enterprise Vision & 3-Stage Technical Plan:** [`docs/ENTERPRISE-VISION-AND-PLAN.md`](ENTERPRISE-VISION-AND-PLAN.md)
- **Plain-English Repository Map & Architecture Patterns:** [`docs/REPO-MAP.md`](REPO-MAP.md) · [`docs/ARCHITECTURE-AND-DESIGN-PATTERNS.md`](ARCHITECTURE-AND-DESIGN-PATTERNS.md)
- **8-Chapter First-Principles Whitepaper:** [`course/First-Principles-AI-Inference-Whitepaper.md`](../course/First-Principles-AI-Inference-Whitepaper.md) · [`course/First-Principles-AI-Inference-Whitepaper.html`](../course/First-Principles-AI-Inference-Whitepaper.html)
- **Conference & Visionary Keynote Decks:** [`course/Conference-Keynote-Slide-Deck.html`](../course/Conference-Keynote-Slide-Deck.html) · [`course/Visionary-Master-Keynote-Deck.html`](../course/Visionary-Master-Keynote-Deck.html) · [`course/System-Architecture-and-Design-Deck.html`](../course/System-Architecture-and-Design-Deck.html)

### Security, Compliance & Hardware Qualification Gates
- **5-Gate Physical Hardware Qualification Engine:** [`silicon_bringup_gate.py`](../silicon_bringup_gate.py)
- **20 kW Air-Cooled Cabinet Thermal & Power Auditor:** [`rack_physics.py`](../rack_physics.py)
- **Local Privacy Lock & Personal Data Scanner:** [`pii_guard.py`](../pii_guard.py) · [`upstream_connector.py`](../upstream_connector.py) · [`incident_notifier.py`](../incident_notifier.py)
- **10-Control SOC2 / HIPAA / GDPR / NIST Compliance Checker:** [`compliance_auditor.py`](../compliance_auditor.py) · [`evidence/Enterprise-Security-Compliance-Brief.html`](../evidence/Enterprise-Security-Compliance-Brief.html)
- **Production Operations Runbook:** [`docs/PRODUCTION-RUNBOOK.md`](PRODUCTION-RUNBOOK.md)
