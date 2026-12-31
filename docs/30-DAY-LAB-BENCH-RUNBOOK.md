# 30-Day Physical Lab Bring-Up Runbook

This runbook explains how to assemble, wire, measure, and verify one physical mixed-chip server rack over 30 calendar days. Every step uses plain measurements taken from wall-plug power meters, server sensors, and live word-generation tests.

Until all three physical gates below pass and four independent specialists sign off, every software report must stay marked `measured_on_silicon: false` and `evidence_status: "PRE_HARDWARE_DRY_RUN"`.

## What This Rack Is Being Measured Against

We compare two 4-server cabinets running the same 120-billion-parameter language model:

1. **All-Big-Memory Baseline (8x H100 per server, 4 servers per cabinet)**
   - Server hardware power: `28.80 kW` (`7.20 kW` per server), which exceeds a standard `20.0 kW` air-cooled data-center breaker and requires liquid cooling.
   - Total wall-plug power including building cooling overhead (`1.28x`): `36.86 kW`, equal to the average continuous electricity draw of `30.72` U.S. homes (at `1.2 kW` per home).
   - Reference output speed before physical testing: `1,260 words/sec` (`0.7937 milliseconds per word`, where one human eye blink takes `300 milliseconds`).
   - Reference hardware price: `$310,000` per server (`$1,240,000` per 4-server cabinet).

2. **Mixed-Chip Reading and Writing Cabinet (2x H100 + 24x fast-memory cards per server, 4 servers per cabinet)**
   - Server hardware power: `16.72 kW` (`4.18 kW` per server), which fits inside a standard `20.0 kW` air-cooled data-center breaker with `3.28 kW` of safety margin.
   - Total wall-plug power including building cooling overhead (`1.32x`): `22.07 kW`, equal to the average continuous electricity draw of `18.39` U.S. homes — `12.33` fewer U.S. homes than the all-big-memory cabinet.
   - Reference output speed before physical testing: `4,440 words/sec` (`0.2252 milliseconds per word` — over `1,330` words written in the time of a single `300-millisecond` eye blink).
   - Memory transfer rate of the fast-memory cards: designed to move the equivalent of dozens of `4 GB` two-hour HD movies every second across the chip memory so word generation does not stall waiting for data.
   - Reference hardware price: `$195,000` per server (`$780,000` per 4-server cabinet).

## The Three Physical Gates Required to Flip `measured_on_silicon` to `true`

1. **Real wall-plug power telemetry**: Calibrated rack power distribution unit (PDU) or built-in server power sensor (IPMI) readings logged during sustained load.
2. **Live silicon endpoints**: Both the 8x H100 baseline server and the mixed-chip server responding with real measured words/sec and milliseconds per word.
3. **Four specialist sign-offs**: Written attestation from all four independent roles:
   - `hardware_systems_architect`
   - `kernel_numerical_verifier`
   - `distributed_inference_lead`
   - `investor_or_qa_auditor`

---

## Week 1 (Days 1–7): Rack Wiring, Breaker Checks, and Wall-Plug Power Meters

**Goal:** Mount the 4-server mixed-chip cabinet and the comparison server in a standard air-cooled colocation cage, attach calibrated wall-plug power meters, and verify software tooling in dry-run mode.

- [ ] **Day 1–2 (Physical Mounting and Airflow):** Bolt all four mixed-chip servers into a standard 42U air-cooled cabinet. Confirm cold-aisle intake temperature is between `20 C` and `24 C` and install blanking panels in all empty rack slots so hot exhaust air cannot loop back to the intake.
- [ ] **Day 3–4 (Breaker and Power Meter Installation):** Connect dual A/B power whips to a standard `20.0 kW` air-cooled breaker pair. Install inline calibrated rack PDU wall-plug meters on both feeds and verify that the server management controller (IPMI) reports instantaneous wattage within `2%` of the inline wall-plug meter.
- [ ] **Day 5 (Baseline Dry-Run Receipt):** Run the benchmark harness before enabling live endpoints to verify that the safety gates stay locked:
  ```bash
  python hardware_bench_harness.py --dry-run --write-receipt
  ```
  Confirm `evidence/hardware_bench_receipt.json` shows `"measured_on_silicon": false` and `"evidence_status": "PRE_HARDWARE_DRY_RUN"`.
- [ ] **Day 6–7 (Idle Thermal and Power Check):** Power on all four servers at idle. Record idle wall-plug watts (`kW` and equivalent U.S. homes at `1.2 kW` per home) and confirm every chip junction temperature stays below `55 C` at idle.

---

## Week 2 (Days 8–14): Live Silicon Bring-Up and Wall-Plug Benchmark Runs

**Goal:** Run identical 120-billion-parameter word-generation workloads on both the 8x H100 baseline server and the mixed-chip Reading+Writing server while recording wall-plug watts and cost per million words.

- [ ] **Day 8–9 (Reading and Writing Chip Driver Verification):** Confirm `nvidia-smi` lists the `2x H100` Reading cards per server and the vendor runtime lists all `24x` fast-memory Writing cards per server. Verify zero PCIe link-width downgrades and zero uncorrectable memory errors.
- [ ] **Day 10–11 (Sustained 4-Hour Load Test):** Stream continuous multi-user prompts for `4` consecutive hours on both cabinets. Record:
  - Sustained `words_per_sec`
  - Sustained `ms_per_word` (compare against one `300 ms` eye blink)
  - Sustained wall-plug cabinet power in `kW` and equivalent U.S. homes (`wall_plug_cabinet_kw / 1.2`)
  - Peak chip junction temperature (must stay at least `5 C` below the `85 C` maximum limit)
- [ ] **Day 12–13 (Unit Economics and Loan Coverage Check):** Feed the measured wall-plug power and measured `words_per_sec` into `hardware_bench_harness.py` (without `--dry-run`). Verify:
  - Measured `cost_per_million_words_usd` on the mixed-chip cabinet is lower than on the 8x H100 baseline.
  - Measured `loan_coverage_ratio` (dollars earned per `$1` owed on a 36-month equipment loan at `65%` debt and `9%` annual interest) meets or exceeds the `1.25` dollars earned per `$1` owed lender floor.
- [ ] **Day 14 (Week 2 Checkpoint):** Save raw PDU CSV logs and `nvidia-smi` / IPMI logs into `evidence/` alongside the intermediate receipt. Note that `measured_on_silicon` still remains `false` until Week 3 proofs and Week 4 sign-offs complete.

---

## Week 3 (Days 15–21): 5-Gate Math Proof and `0.28 s` Backup Failover Drill

**Goal:** Prove that the mixed-chip cabinet produces the exact same mathematical answers as the 8x H100 baseline and recovers from a physical card failure in `0.28` seconds (less than one `300-millisecond` eye blink).

- [ ] **Day 15–16 (5-Gate Math Proof on Real Hardware):** Run `silicon_bringup_gate.py` against live outputs from the mixed-chip cabinet and verify all five gates:
  1. Physical board serial number and lab timestamp recorded from hardware.
  2. Measured decode speed is strictly positive (`measured_tok_s > 0`).
  3. Output vector agreement (cosine similarity) between the mixed-chip cabinet and the 8x H100 baseline is at least `0.995` across `1,000` test prompts.
  4. Measured rack IT power stays within the `20.0 kW` air-cooled breaker limit (`0 < measured_power_watts <= 20000`).
  5. Cryptographic SHA-256 hash matches the recorded log file without modification.
- [ ] **Day 17–18 (Physical Fast-Memory Card Drop Drill — `0.28 s` Failover):** Under active load, cleanly disable or pull `1` of the `24` fast-memory Writing cards on a live server. Measure:
  - Time to re-balance active model weights across the remaining `23` cards: target `<= 0.28 seconds` (`280 milliseconds`, shorter than one `300-millisecond` eye blink).
  - Retained word output rate: target `>= 95%` of full speed (`23 / 24 = 95.8%`).
  - Zero dropped user sessions.
- [ ] **Day 19–20 (Air-Gapped Data Boundary Drill):** Disconnect the external cloud uplink during a simulated Reading-chip fault. Verify that regulated air-gapped workloads fail closed with HTTP `503` and record `0` bytes sent outside the physical building.
- [ ] **Day 21 (Heat-Wave Intake Stress Test):** Raise cold-aisle intake air to `35 C`–`38 C` for `60` minutes while monitoring rack power and chip temperatures. Confirm no breaker trip and no unrecovered throttling.

---

## Week 4 (Days 22–30): Independent Audit, 4-Specialist Sign-Offs, and Final Receipt

**Goal:** Have four independent specialists inspect the raw physical logs, sign off, and generate the final verified silicon receipt.

- [ ] **Day 22–24 (Raw Log Audit):** Deliver the unedited PDU power CSVs, IPMI logs, board serial photos, `1,000`-prompt numerical comparison table, and `0.28 s` failover packet captures to the four reviewers:
  1. `hardware_systems_architect` — verifies physical wiring, `20.0 kW` breaker compliance, wall-plug watts, and thermal margin.
  2. `kernel_numerical_verifier` — verifies `>= 0.995` mathematical agreement against the 8x H100 baseline.
  3. `distributed_inference_lead` — verifies sustained `words/sec`, `ms/word`, `<= 0.28 s` card-drop failover, and zero air-gapped leaks.
  4. `investor_or_qa_auditor` — verifies hardware invoices, electricity tariff (`$0.10/kWh`), `cost_per_million_words_usd`, and `loan_coverage_ratio` (`$ earned per $1 owed`).
- [ ] **Day 25–27 (Resolve Any Discrepancies):** If any single gate fails or any reviewer requests a re-test, re-run the affected Week 2 or Week 3 procedure and re-hash the logs. Do not override any gate manually.
- [ ] **Day 28–29 (Generate Final Verified Receipt):** Once all four specialists submit signed attestations, run the final verification with real wall-plug telemetry, verified live endpoints, and all four sign-offs:
  ```bash
  python hardware_bench_harness.py \
    --wall-plug-watts <MEASURED_WATTS> \
    --signoff hardware_systems_architect \
    --signoff kernel_numerical_verifier \
    --signoff distributed_inference_lead \
    --signoff investor_or_qa_auditor \
    --write-receipt
  ```
  Confirm `evidence/hardware_bench_receipt.json` transitions to:
  - `"measured_on_silicon": true`
  - `"evidence_status": "VERIFIED_ON_SILICON"`
- [ ] **Day 30 (Archive and Sign-Off):** Store the final `evidence/hardware_bench_receipt.json`, its `receipt_sha256` digest, and the four signed PDF attestations in read-only audit storage.
