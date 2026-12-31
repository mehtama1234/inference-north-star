# Inference North Star — Mixed-Chip AI Control Server

> One local control server splits AI math across mixed computer chips, checks low-level chip code before rollout, and locks private customer data inside your own building.

## Why It Exists

> > > Running modern AI models on a single brand of expensive graphics chips wastes power and locks private data into outside clouds; splitting reading, memory, and word-by-word writing across mixed chips cuts rack power and hardware cost.

Unbounded complexity without explicit checks.

Explicit plain-word architecture and verification.

## Physical Limits & Architecture

> Every number below is a planning estimate bounded by memory, power, and response time before silicon bring-up.

- **Architecture class:** Analytical Platform
- **Memory budget (planning estimate):** 256 MB
- **Power ceiling (planning estimate):** 15 W
- **Estimated end-to-end latency (planning estimate):** 10 ms
- **Hardware lab status:** `physical_lab_airlock = "notrun"` (`eligible_for_measured = False`) — not run on real hardware yet.

## Core Strengths

> Focused engineering trade-offs that hold under tight power and memory ceilings.

- Measured local web server: handles live word-by-word streaming, per-customer access keys, per-second request caps, crash-safe local SQLite storage, and tamper-evident cryptographic SHA-256 activity logs on port 8765.
- Fail-closed private data lock: routes public traffic across shared pools while blocking regulated on-site workloads and signed outage alerts from ever spilling onto the public internet.
- Staged chip-code safety: checks low-level chip math programs against accuracy baselines and shifts live traffic gradually (5%, 25%, 100%) with automatic rollback if errors or slowdowns appear.
- Built-in operations and economics: ships three live web screens, 25 automated tool actions, zero-dependency Python and Node.js clients, 10-control privacy and security checks, and 20-kilowatt rack power and hardware-loan calculators.

## Open Engineering Limits

> Known risks and unverified assumptions that remain open until physical bench testing begins.

- Local web server behavior is measured live on a host computer, but chip speeds, 20-kilowatt rack power savings, off-peak batch discounts, and pre-manufacturing circuit checks are analytical planning models and have not run on real non-NVIDIA hardware yet.
- Physical lab sign-off on real mixed-chip server nodes is required before claiming measured hardware speed, thermal safety, or production rack savings.
- Connected companion memory, spillover, and pre-manufacturing hardware ledger repositories supply advisory planning models until paired with signed physical bench telemetry.

**Pre-lab boundary:** This design has not run on real hardware yet. No figure in this brief is a measured silicon result until the physical lab airlock is cleared with signed bench telemetry.

## 90-Day Hardware & Software Plan

> Three concrete 30-day gates moving from analytical model to reproducible bench bring-up readiness.

1. **Days 1–30:** Validate engineering milestones with plain-word evidence.
2. **Days 31–60:** Validate engineering milestones with plain-word evidence.
3. **Days 61–90:** Validate engineering milestones with plain-word evidence.
