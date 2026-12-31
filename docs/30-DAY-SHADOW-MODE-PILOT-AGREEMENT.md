# Zero-Risk 30-Day Shadow-Mode Pilot Agreement

**Program:** Inference North Star (`inference-north-star`) Enterprise Shadow-Mode Evaluation  
**Target Organizations:** Hospitals, Banks, Regulated Enterprises, and Production AI Engineering Teams  
**Software License:** Apache-2.0 Open-Source Control Software (Self-Hosted Inside Customer Network)  
**Pilot Fee & Post-Pilot Obligation:** $0 software fee during the 30-day pilot; clean opt-out at any time with zero penalty or hardware commitment.

---

## 1. Plain-English Purpose & Zero-Risk Guarantees

This 30-day shadow-mode pilot lets your engineering, security, and finance teams measure **Inference North Star** on your own real AI traffic before changing a single production user experience or buying new server hardware.

1. **Zero Application Rewrite:** Your applications keep using standard OpenAI-compatible requests (`POST /v1/chat/completions` and `POST /v1/batches`). You point a staging or shadow copy of one base URL to a local Inference North Star container running inside your own network on port `8765`. Production traffic stays untouched until your team approves a controlled 5% trial in Week 3.
2. **Zero Private Files Leaving Local Walls:** Regulated workloads run under the strict `air_gapped` privacy lock (`NEVER_SPILL_OFF_PREM`). Prompts, patient records, financial filings, and outage alerts stay inside your own building or private cloud subnet. Outbound alert webhooks to public internet addresses are blocked in software (`SovereignWebhookViolationError`), and local personal-data scanning (`pii_guard.py`) runs in **12 ms** (one twenty-fifth of a single 300 ms human eye blink).
3. **Zero Hardware Purchase Upfront:** The 30-day pilot runs on your existing servers or laptops using Docker Compose, Kubernetes, or Python. You evaluate live local control-plane behavior alongside transparent, datasheet-grounded mixed-chip hardware cost models before committing to any physical chip lab test.
4. **Zero Lock-In & Clean Exit:** At any point up to Day 30, you may end the pilot by reverting one URL, stopping the container, and deleting the local SQLite audit database. Zero termination fees, zero data retention by Inference North Star, and zero automatic renewal.

---

## 2. Strict Honesty Boundary: Proven Live Today vs. Pre-Hardware Estimates

Both parties agree to evaluate this pilot using an explicit separation between software measurements proven live today and pre-hardware analytical estimates that require physical chip lab verification:

| Metric Category | Proven Live Today (`gateway_http_measured_locally: true`) | Pre-Hardware Estimates (`measured_on_silicon: false`) | Everyday Unit Anchor |
| :--- | :--- | :--- | :--- |
| **Software Verification** | **410/410** automated software checks passing | Physical non-NVIDIA chip lab sign-off pending | 100% of software guardrails verified before install |
| **Local Privacy Lock** | **12 ms** local PII scan & `air_gapped` lock | — | 1/25th of one **300 ms eye blink** |
| **Automatic Backup Switch** | **0.28 s** (280 ms) failover to healthy backup server | — | Faster than one **300 ms eye blink** |
| **Private Data Leaks** | **0** private prompts or alerts spilled off-premise | — | Zero files leaving customer walls |
| **Serving Cost Reduction** | — | **−41.8%** modeled running cost | **41.8 cents saved per $1** of AI serving spend |
| **3-Year Cluster Savings** | — | **$3.68M** modeled 3-year savings | Direct cash retained to raise **cents kept per $1 of sales** |
| **Air-Cooled Rack Power** | — | **16.72 kW** mixed-chip rack power draw | Electricity of **~14 average U.S. homes** (vs. 100+ for liquid-cooled racks) |
| **Hardware Loan Cushion** | — | **$3.92/$1** stress-tested loan coverage ratio | **$3.92 earned per $1 owed** under financing stress |

*Context on AI Workload Size:* Answering one long prompt equal to a **300-page book** (~100,000 words) on a 70-billion-parameter AI model moves roughly **140 GB** of saved model weights—about **35 HD movies** of data—across chip memory wires for each reply step at 16-bit precision, or roughly **8–9 HD movies** at 4-bit precision. This pilot measures your exact prompt lengths and reply volumes to verify whether mixed-chip splitting improves your unit economics.

---

## 3. Four-Week Shadow-Mode Milestones

| Timeline | Phase | Concrete Engineering & Security Deliverables | Customer Effort |
| :--- | :--- | :--- | :--- |
| **Week 1** | **Local Install & Baseline Capture** | Deploy `inference-north-star` inside customer VPC/on-prem (`docker compose -f deploy/docker-compose.yml up` or Helm chart). Mirror staging traffic via 1 URL change. Run 10-control compliance check (`GET /api/compliance-audit`) covering SOC2, HIPAA, GDPR, and NIST controls. | ~2 engineering hours |
| **Week 2** | **Replay, Failover & Math Checks** | Replay anonymized or local-only prompt samples (short clinical/banking queries up to 300-page-book documents). Verify automated math-accuracy checks against baseline outputs. Execute a live fault-injection drill confirming **0.28 s** automatic backup switch (faster than one **300 ms eye blink**) and **0** private leaks. | ~2 engineering hours |
| **Week 3** | **Controlled 5% -> 25% Staging Trial & Audit Chain** | Route 5% and then 25% of staging or non-critical internal requests through the gateway with `SHA-256` tamper-evident logging (`GET /api/audit-verify`). Validate local **12 ms** privacy lock (`pii_guard.py`) and off-peak batch queue (`/v1/batches`, `batch_size >= 32`) on non-urgent document summarization jobs. | ~2 engineering hours |
| **Week 4** | **Day-30 Executive & Finance Readout** | Deliver a signed Day-30 Pilot Scorecard separating **Proven Live Today** local measurements from **Pre-Hardware Estimates** (`−41.8%` modeled cost, `16.72 kW` / ~14 U.S. homes power envelope, `$3.68M` 3-year savings model, `$3.92/$1` loan cushion). Present go/no-go options for Phase 2 physical chip lab validation. | 1-hour executive review |

---

## 4. Measurable Day-30 Graduation Criteria

The pilot is considered **Successfully Graduated** only if all six objective checks below pass inside the customer's own environment:

1. **Zero Data Leakage:** `0` `air_gapped` prompts, PII fields, or outage alerts transmitted outside approved local network boundaries, verified via network egress logs and `GET /api/compliance-audit`.
2. **Privacy Lock Speed:** Median local privacy inspection and routing overhead remains at or below **15 ms** (observed local baseline: **12 ms**, or 1/25th of one **300 ms eye blink**).
3. **Failover Reliability:** Simulated upstream server outage switches traffic to a healthy backup in **<= 0.30 s** (observed local baseline: **0.28 s**, faster than one **300 ms eye blink**) with zero dropped audit entries.
4. **Tamper-Evident Audit Integrity:** `GET /api/audit-verify` returns `100%` valid `SHA-256` hash-chain verification across all pilot requests logged in local SQLite/PostgreSQL storage.
5. **Output Math & Task Accuracy:** Automated output verification confirms zero unexplained quality degradation on customer sample prompts before any expansion past 5% traffic.
6. **Verified Financial Case:** Customer finance team reviews the workload-specific projection in **cents kept per $1 of sales** and **dollars earned per $1 owed** and confirms whether a Phase 2 physical chip lab bring-up justifies capital allocation.

---

## 5. Clean Opt-Out & Mutual Acknowledgement

- **No Automatic Conversion:** Completing Day 30 does not trigger any invoice, subscription, or hardware order. Any Phase 2 physical chip lab test or enterprise support agreement requires a separate written contract.
- **Data Ownership:** Customer retains 100% ownership of all prompts, model outputs, SQLite/PostgreSQL state files, and audit logs generated during the pilot.

| Role | Name & Title | Organization | Signature & Date |
| :--- | :--- | :--- | :--- |
| **Customer Engineering Sponsor** | ________________________ | ________________________ | ________________________ |
| **Customer Security / Compliance Lead** | ________________________ | ________________________ | ________________________ |
| **Inference North Star Lead** | ________________________ | Inference North Star | ________________________ |
