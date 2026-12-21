# Inference North Star — Production SRE Runbook

## What This Platform Is and How to Use This Guide

**Inference North Star** is a production software platform that receives text requests from users, sends those requests to specialized computer chips that generate AI text responses, enforces strict privacy and access rules, and writes tamper-evident records of every action.

This guide is written for anyone operating, auditing, or reviewing the system—even if you have never worked with AI hardware or cloud servers before. Each section starts with a plain-English explanation of what the system physically does, followed by the exact terminal commands used in production.

> **Important Measurement Rule (`measured_on_silicon`):** The setting `measured_on_silicon` is a true-or-false label stating whether performance results came from real physical AI computer chips wired up in a lab (`true`) or from software simulations and test drills (`false`). By default, all control-plane simulations, fault drills, and pre-hardware readings stay set to `measured_on_silicon: false`. Changing `measured_on_silicon` to `true` is strictly locked behind the 5-step physical hardware check in Section 4 (`silicon_bringup_gate.py`).

---

## 1. Deployment Modes

This section explains the four ways to run the platform, ranging from a single laptop for testing to a locked-down private cloud environment for enterprise production.

### 1.1 Local Development (`python server.py`)

**What this physically does:** Starts a single program on your local computer that listens on network port `8765` (a numbered communication channel on the machine). This one program serves four things: the web interface, the standard OpenAI-compatible text-generation endpoint (`/v1/chat/completions`), the management endpoints (`/api/*`), and a live counter page (`/metrics`) that monitoring software can read.

Run the server and send a quick test request using `curl` (a command-line tool that fetches a web address) to confirm it responds:

```bash
python server.py
# Verify readiness
curl -sf http://127.0.0.1:8765/api/health
```

### 1.2 Docker Compose (`deploy/docker-compose.yml`)

**What this physically does:** **Docker Compose** is a tool that launches multiple isolated software packages (called containers) together on one machine. This setup starts two containers side by side:
- `north-star-gateway` on port `8765`, which runs the platform and saves audit files from its internal `/app/evidence` folder to the host computer's `../evidence` folder.
- `north-star-prometheus` (`prom/prometheus:v2.55.1`) on port `9090`, which is a monitoring program that automatically reads the `/metrics` counters every few seconds to track speed, memory usage, and errors.

Start both containers in the background, check that they are running, and confirm the health endpoint responds:

```bash
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps
curl -sf http://127.0.0.1:8765/api/health
```

For production Compose deployments, override `NORTH_STAR_REQUIRE_AUTH=1`, `NORTH_STAR_API_KEYS`, and `NORTH_STAR_RATE_LIMIT_RPS` via an environment file (`--env-file .env.prod`) so access checks and request limits are turned on.

### 1.3 Enterprise Kubernetes Helm (`deploy/helm/inference-north-star/`)

**What this physically does:** **Kubernetes** is software that runs multiple copies of a program across a cluster of servers, replacing any copy that crashes. **Helm** is a packaging tool that installs all of those Kubernetes settings in one command.

This configuration runs at least 3 copies (pods) of the gateway and automatically scales from 3 up to 20 copies when request volume rises (using a Horizontal Pod Autoscaler, or HPA). For safety, each copy runs under a restricted, non-administrator user account (`runAsUser: 10001`) with a locked program disk (`readOnlyRootFilesystem: true`) so running code cannot alter its own installed files. It also includes Prometheus monitoring annotations and an **Air-Gapped `NetworkPolicy`** (`templates/networkpolicy.yaml`).

A **`NetworkPolicy`** is a strict network firewall rule inside Kubernetes. When turned on, it physically blocks the gateway from sending any data out to the public internet. Outgoing connections are allowed only to internal private company network address ranges (RFC1918 private CIDRs: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) and to the cluster's internal name-lookup service (`kube-dns` on TCP/UDP port 53).

Install or update the Kubernetes deployment and verify that the air-gapped network rule is active:

```bash
helm upgrade --install north-star deploy/helm/inference-north-star/ \
  --namespace inference-north-star --create-namespace \
  --set auth.requireAuth=true \
  --set auth.existingSecret=north-star-api-keys \
  --set rateLimit.rps=50 \
  --set sovereignty.airGappedNetworkPolicy=true

# Verify Air-Gapped NetworkPolicy is active
kubectl -n inference-north-star get networkpolicy -l sovereignty.northstar/policy=air-gapped-egress
```

### 1.4 Terraform Private VPC (`deploy/terraform/`)

**What this physically does:** **Terraform** is a tool that reads text configuration files and automatically builds cloud networking and security infrastructure on Amazon Web Services (AWS). This module builds:
- An isolated private network called a Virtual Private Cloud (`aws_vpc.north_star`) with no Internet Gateway (IGW), meaning there is no direct path to or from the public internet.
- Two private network zones (`private_a` and `private_b`) spread across two separate physical data-center rooms (Availability Zones) with `map_public_ip_on_launch = false` so no server ever receives a public internet address.
- A customer-managed **KMS** (Key Management Service) encryption key (`aws_kms_key.evidence_store`) that automatically rotates once a year to keep stored audit logs and SQLite database files scrambled on disk.
- An air-gapped Security Group (`aws_security_group.gateway_sg`), which acts as a firewall permitting incoming and outgoing connections on port `8765` strictly within the private network range (`var.vpc_cidr`) and blocking all public internet egress (`0.0.0.0/0`).
- Private VPC Interface Endpoints for AWS container storage (`ECR`) and file storage (`S3`) so servers pull software updates privately inside AWS without crossing the public internet.

Initialize Terraform, preview the exact resources it will build, and apply the configuration:

```bash
cd deploy/terraform
terraform init
terraform plan -var="region=us-east-1" -var="environment=prod" -var="air_gapped_mode=true"
terraform apply -var="region=us-east-1" -var="environment=prod" -var="air_gapped_mode=true"
```

---

## 2. Security & Key Rotation

This section explains how the platform verifies who is calling it, limits how fast callers can send requests, encrypts stored data, signs outgoing alerts, and proves that its audit logs have not been tampered with.

### 2.1 Authentication, RBAC & Rate Limiting

**What this physically does:** Every incoming web request passes through `security_middleware.py`. When `NORTH_STAR_REQUIRE_AUTH=1` is set, the server checks for a secret password-like string (a **Bearer token**) in the request header. It compares the token in constant time (so attackers cannot guess characters by measuring response speed), checks the caller's role under **RBAC** (Role-Based Access Control), and enforces a per-key **rate limit** (`NORTH_STAR_RATE_LIMIT_RPS`), which caps how many requests per second one key may send so no single caller can overwhelm the server.

Set these environment variables before starting the service:

```bash
export NORTH_STAR_REQUIRE_AUTH=1
# Format: comma-separated 'token:tenant_id:role' OR JSON '{"token": ["tenant_id", "role"]}'
export NORTH_STAR_API_KEYS="ns-adm-prod-01:platform:admin,ns-aud-prod-01:secops:auditor,ns-ten-acme-01:acme:tenant"
export NORTH_STAR_RATE_LIMIT_RPS=50
```

- **Role Matrix (what each role is allowed to do):**
  - `admin`: full permissions (`read/write/audit/admin`), including system changes and incident controls.
  - `tenant`: standard customer permissions (`read/write`), isolated strictly to that tenant's own data.
  - `auditor`: read-only inspection permissions (`read/audit`) for verifying logs and compliance.
- **Key Rotation (Zero-Downtime Overlap):** Replacing an API key without disconnecting active users requires a brief overlap window where both old and new keys work:
  1. Add the new token alongside the old token in `NORTH_STAR_API_KEYS` (or in the Kubernetes secret `auth.existingSecret`) and perform a rolling restart (`kubectl rollout restart deploy/north-star-inference-north-star`) so servers reload one by one without stopping service.
  2. Update all client applications to send the new Bearer token and confirm zero requests are still arriving with the retiring token.
  3. Remove the retiring token from `NORTH_STAR_API_KEYS` and restart the pods one more time.

### 2.2 KMS Key Rotation (`aws_kms_key.evidence_store`)

**What this physically does:** **KMS** (AWS Key Management Service) is a managed hardware-backed vault that generates and controls encryption keys. In `deploy/terraform/main.tf`, automatic annual rotation (`enable_key_rotation = true`) is enabled on `aws_kms_key.evidence_store`, which encrypts evidence receipts and SQLite database storage volumes on disk. Each year AWS creates fresh cryptographic key material behind the scenes while still allowing older encrypted files to be decrypted automatically when authorized.

To check whether automatic rotation is active, or to trigger an immediate manual rotation:

```bash
KMS_ARN=$(terraform -chdir=deploy/terraform output -raw kms_key_arn)
aws kms get-key-rotation-status --key-id "$KMS_ARN"
# Optional immediate out-of-band rotation:
aws kms rotate-key-on-demand --key-id "$KMS_ARN"
```

### 2.3 HMAC Webhook Secret Rotation (`incident_notifier.py`)

**What this physically does:** When an incident occurs, `incident_notifier.py` sends an automated HTTP alert (a webhook) to an operations receiver. To prove the alert genuinely came from our platform and was not modified in transit, the sender computes an **`HMAC`** (Hash-based Message Authentication Code, specifically `HMAC-SHA256`) using the exact bytes of the message plus a shared secret key, and attaches the result in the `X-NorthStar-Signature: sha256=<hex>` header. In addition, if an incident involves an **`air_gapped`** workload (a strict privacy tier whose data must never leave private on-premises networks), the sender raises `SovereignWebhookViolationError` and blocks delivery if the destination URL points outside a private or local network.

To rotate the shared webhook secret without missing alerts:
1. Configure the receiving server to accept both the current secret and the new secret when calling `verify_webhook_signature(raw_bytes, secret, header)`.
2. Update the sender's secret in the secret manager or Helm release and perform a rolling restart of the pods.
3. Send a test webhook, confirm an HTTP `2xx` success response and a valid signature match, and then remove the old secret from the receiver.

### 2.4 Tamper-Evident Audit Chain Verification (`GET /api/audit-verify`)

**What this physically does:** Every security and operational event is appended to a line-by-line JSON audit log by `HashChainedAuditLogger`. Each new entry contains a cryptographic fingerprint (`entry_sha256`) calculated from its own text combined with the previous entry's fingerprint, forming an unbroken chain back to `GENESIS_HASH` (64 zeros). If anyone edits, inserts, or deletes even a single character in an earlier line, the recalculated fingerprints no longer match.

Run `verify_chain` through `GET /api/audit-verify` after every deployment, key rotation, or incident:

```bash
curl -sf -H "Authorization: Bearer $NORTH_STAR_AUDITOR_KEY" \
  http://127.0.0.1:8765/api/audit-verify
```

**Expected result:** HTTP `200` with `"valid": true` and unbroken `entry_sha256` linkage all the way back to `GENESIS_HASH`. Any `"valid": false` response is a **SEV-1 security incident**—immediately freeze writes, copy `evidence/` for forensic preservation, and escalate to SecOps.

---

## 3. Incident Response Playbooks

This section lists the automated safety reactions and operator steps for the four most serious failure modes. Automated Prometheus alert rules are defined in `deploy/monitoring/prometheus-alerts.yaml` (`KernelDriftRollbackAlert`, `BanditSiliconThroughputDropAlert`, and `HighInferenceBurnRateAlert`).

### 3.1 `KernelDriftRollbackAlert` (Critical — Kernel Safety)

**What this physically means:** A "kernel" is the low-level math program running directly on the AI chip. When rolling out a new candidate kernel, the system tests it on only 5% of live requests first (a canary test) to check whether its numerical outputs match the proven production kernel (`kimi-k3-mla`). If the numbers drift outside safe bounds, the alert fires.

- **Trigger:** `increase(north_star_kernel_rollbacks_total[5m]) > 0` (`for: 0m`).
- **Automated Behavior:** `canary_engine.py` halts the candidate kernel rollout immediately at the **5% canary stage** (`aborted_at_pct == 5`), quarantines the drifting candidate so it receives no further requests, and locks the proven champion kernel (`kimi-k3-mla`).
- **Operator Action (`POST /api/slo-heal`):** Trigger the formal remediation check and write an audit receipt:
  ```bash
  curl -sf -X POST http://127.0.0.1:8765/api/slo-heal \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d '{"incident_type": "accuracy_drift_alert", "sovereign_tier": "global", "write_receipt": true}'
  ```
- **Verify:** Confirm the JSON response reports `"remediation_status": "HEALED"`, `details.aborted_at_pct == 5`, and `LOCKED_CHAMPION_KERNEL_KIMI_K3_MLA` in `actions_taken`. Inspect `evidence/slo_remediation_receipt.json` before attempting to promote any new candidate kernel.

### 3.2 `H100 ECC Fault / KV Saturation` (High — Hardware & Memory)

**What this physically means:** An NVIDIA H100 is a physical AI processor card plugged into a server. **`ECC`** (Error-Correcting Code) is built-in memory hardware that detects and fixes bit errors caused by electrical noise or failing memory cells; an uncorrectable ECC fault means a memory chip on the card has suffered a real physical error. **HBM KV saturation** means the chip's high-speed working memory (High Bandwidth Memory) is over `88%` full of active conversation state (key-value cache), causing slow first-word response times (`p99 TTFT > 450ms`, meaning the slowest 1% of requests wait more than 450 milliseconds for their first word).

- **Trigger:** H100 PCIe Attention GPU uncorrectable ECC fault, or HBM KV utilization above `88%` / `p99 TTFT > 450ms`.
- **Automated Behavior:** `chaos_failover.py` (`h100_ecc_fault`) and `slo_healer.py` (`hbm_kv_saturation`) route general **`global`** requests to backup cloud servers (`CLOUD_SPILLOVER_ACTIVATED_BY_ROUTER_XRAY`). At the same time, they strictly keep **`air_gapped`** requests pinned on surviving local on-premises H100 hardware (`PINNED_ON_SURVIVING_H100_ON_PREM`, `air_gapped_leaks: 0`) so regulated data never leaves the building.
- **Operator Action (`POST /api/chaos` + `POST /api/slo-heal`):**
  ```bash
  # 1. Execute chaos verification / fault drill
  curl -sf -X POST http://127.0.0.1:8765/api/chaos \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d '{"fault": "h100_ecc_fault", "write_receipt": true}'

  # 2. Trigger closed-loop SLO remediation (use "air_gapped" for regulated pools)
  curl -sf -X POST http://127.0.0.1:8765/api/slo-heal \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d '{"incident_type": "hbm_kv_saturation", "sovereign_tier": "air_gapped", "write_receipt": true}'
  ```
- **Verify:** Confirm `sovereignty_preserved: true` and `air_gapped_leaks: 0`. Mark the faulted H100 server unschedulable (cordon), move remaining work off it (drain), and physically replace the GPU before returning the node to the active pool.

### 3.3 `Interconnect Partition` (Critical — Compute Network Split)

**What this physically means:** Servers inside a data center talk to each other over high-speed physical cables (`PCIe` or `InfiniBand`). An **Interconnect Partition** happens when those links fail and cut off all local on-premises AI compute servers (`active_replicas == 0`, `hbm_kv_utilization_pct == 100%`).

- **Trigger:** Physical PCIe/InfiniBand link failure isolates all local on-premises compute nodes.
- **Automated Behavior:** `chaos_failover.py` (`interconnect_partition`) applies two different rules based on privacy tier:
  - `global` tier -> `CLOUD_FAILOVER_100_PCT` (shifts 100% of general requests to backup cloud servers via `ClusterSpilloverController`).
  - `air_gapped` tier -> `FAIL_CLOSED_HTTP_503_ZERO_OFF_PREM_LEAK` (refuses to send private data off-site and returns HTTP status **`503`** Service Unavailable, guaranteeing zero off-premises data egress).
- **Operator Action (`POST /api/chaos`):**
  ```bash
  curl -sf -X POST http://127.0.0.1:8765/api/chaos \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d '{"fault": "interconnect_partition", "write_receipt": true}'
  ```
- **Verify:** Never override the `air_gapped` fail-closed `503` response to send regulated requests to a public cloud. Repair the physical PCIe/InfiniBand cables, confirm `air_gapped_leaks == 0`, and run `GET /api/audit-verify` to confirm log integrity.

### 3.4 `PII/PHI Auto-Escalation` (`pii_guard.py`)

**What this physically means:** **PII** (Personally Identifiable Information) and **PHI** (Protected Health Information) are sensitive personal details that must not be leaked to external systems or plain log files. Before a prompt is routed or logged, `pii_guard.py` (`scan_and_redact_text`) automatically inspects the text for Social Security Numbers (`SSN`), credit card numbers (verified with the Luhn checksum formula), email addresses (`EMAIL`), phone numbers (`PHONE`), clinical Medical Record Numbers (`MRN`), and secret software keys (`API_KEY`, such as `sk-...` or `AKIA...`).

- **Trigger:** `pii_guard.py` detects any of the sensitive patterns above in an incoming request payload.
- **Automated Behavior:** Automatically forces the request's `recommended_sovereign_tier` to **`air_gapped`** (so it stays strictly on private local hardware), masks the sensitive characters before writing any log entry, and records a tamper-evident fingerprint (`scan_sha256`).
- **Operator Action:**
  1. Do **not** downgrade an auto-escalated `air_gapped` request back to `global`.
  2. Audit the calling tenant via `GET /api/audit-verify` and confirm zero off-premises spillover occurred.
  3. Notify the tenant to remove sensitive fields before sending requests, or permanently bind their API key to an `air_gapped` cluster.

---

## 4. Flipping `measured_on_silicon` to `true`

**What this physically does:** Before any report or dashboard is allowed to claim that performance was measured on real physical AI chips (`measured_on_silicon: true`), `silicon_bringup_gate.py` enforces a strict **5-gate hardware qualification contract**. If **any single gate** fails, the status stays `BLOCKED_PRE_SILICON` and `measured_on_silicon` stays `false`.

### The 5 Mandatory Gates

1. **`physical_board_serial_and_timestamp`:** A real, non-empty physical circuit board serial number (`board_serial_id`) and an ISO-8601 lab measurement timestamp (`lab_timestamp_iso`).
2. **`measured_throughput_positive`:** A positive measured text-generation speed in tokens per second (`measured_tok_s > 0.0`).
3. **`measured_numerical_cosine_gte_0995`:** Proof that the physical chip's numerical outputs match the reference math model with a cosine similarity score of at least `0.995` (`measured_cosine_similarity >= 0.995`, where `1.0` is an exact match).
4. **`measured_power_within_20kw_envelope`:** Real electrical power measurement showing the rack or board draws more than 0 watts and no more than 20,000 watts (`0 < measured_power_watts <= 20000`).
5. **`all_4_specialist_signoffs_present`:** Written electronic approval recorded from all 4 independent specialist roles:
   - `hardware_systems_architect` (verifies physical board, cabling, and power)
   - `kernel_numerical_verifier` (verifies numerical accuracy of chip math)
   - `distributed_inference_lead` (verifies multi-request serving speed and stability)
   - `investor_or_qa_auditor` (independently audits the evidence trail)

### Exact Bring-Up Procedure

**Step 1 — Benchmark Physical Silicon (`live_bench_runner.py`):**
Send 32 live streaming requests (4 at a time) directly to the physical hardware server to measure real speed and generate `evidence/live_sse_benchmark.json` plus a draft attestation (`bringup_attestation_draft`):

```bash
python live_bench_runner.py \
  --url http://<physical-hardware-host>:8765 \
  --model gpt-oss-120b \
  --requests 32 \
  --concurrency 4 \
  --sovereign-tier air_gapped \
  --api-key "$NORTH_STAR_ADMIN_KEY"
```

**Step 2 — Stamp All 4 Specialist Sign-Offs (`POST /api/signoffs`):**
Record each independent engineer's approval in the platform's SQLite database:

```bash
for role in hardware_systems_architect kernel_numerical_verifier distributed_inference_lead investor_or_qa_auditor; do
  curl -sf -X POST http://127.0.0.1:8765/api/signoffs \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d "{\"role\": \"$role\", \"signer_name\": \"<engineer-name>\", \"notes\": \"Verified on physical board <serial>\"}"
done
```

**Step 3 — Evaluate & Seal Qualification Gate (`silicon_bringup_gate.py` / `POST /api/bringup-gate`):**
Submit the physical board serial number, lab timestamp, measured `tok/s`, cosine similarity score, electrical power draw in watts, and all 4 specialist roles to the qualification gate:

```bash
curl -sf -X POST http://127.0.0.1:8765/api/bringup-gate \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
  -d '{
    "target_silicon": "d-Matrix Corsair + H100",
    "board_serial_id": "DMX-CORSAIR-LAB-0042",
    "lab_timestamp_iso": "2026-12-20T20:00:00Z",
    "measured_tok_s": 148.6,
    "measured_cosine_similarity": 0.9982,
    "measured_power_watts": 11400.0,
    "specialist_signoffs": [
      "hardware_systems_architect",
      "kernel_numerical_verifier",
      "distributed_inference_lead",
      "investor_or_qa_auditor"
    ],
    "write_receipt": true
  }'
```

**Step 4 — Verify Signed Receipt:**
Inspect both the HTTP response and the saved receipt file `evidence/silicon_bringup_qualification.json`, and confirm all four fields below match:
- `"status": "QUALIFIED_FOR_MEASURED_SILICON"`
- `"qualified_for_measured_silicon": true`
- `"measured_on_silicon": true`
- A non-empty `"qualification_sha256"` cryptographic fingerprint, and `"missing_specialist_roles": []`.
