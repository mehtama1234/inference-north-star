# Inference North Star — Production SRE Runbook

> **Epistemic Boundary:** Control-plane simulations, chaos drills, and pre-silicon telemetry default to `measured_on_silicon: false`. Flipping `measured_on_silicon` to `true` is strictly gated by Section 4 (`silicon_bringup_gate.py`).

---

## 1. Deployment Modes

### 1.1 Local Development (`python server.py`)
Single-process HTTP gateway serving the UI, OpenAI-compatible `/v1/chat/completions`, `/api/*` control plane, and `/metrics` Prometheus exporter on port `8765`.

```bash
python server.py
# Verify readiness
curl -sf http://127.0.0.1:8765/api/health
```

### 1.2 Docker Compose (`deploy/docker-compose.yml`)
Runs `north-star-gateway` (port `8765`, mounting `../evidence:/app/evidence`) alongside `north-star-prometheus` (`prom/prometheus:v2.55.1` on port `9090` scraping `/metrics`).

```bash
docker compose -f deploy/docker-compose.yml up -d --build
docker compose -f deploy/docker-compose.yml ps
curl -sf http://127.0.0.1:8765/api/health
```

For production Compose deployments, override `NORTH_STAR_REQUIRE_AUTH=1`, `NORTH_STAR_API_KEYS`, and `NORTH_STAR_RATE_LIMIT_RPS` via an env file (`--env-file .env.prod`).

### 1.3 Enterprise Kubernetes Helm (`deploy/helm/inference-north-star/`)
Deploys 3+ non-root (`runAsUser: 10001`, `readOnlyRootFilesystem: true`) replicas with HPA (3–20 pods), Prometheus scrape annotations, and the **Air-Gapped NetworkPolicy** (`templates/networkpolicy.yaml`) that restricts egress exclusively to RFC1918 private CIDRs (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`) and cluster DNS (`kube-dns` TCP/UDP 53).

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
Provisions an isolated AWS VPC (`aws_vpc.north_star`, no IGW), two private multi-AZ subnets (`map_public_ip_on_launch = false`), a customer-managed KMS key (`aws_kms_key.evidence_store` with annual rotation), an air-gapped Security Group (`aws_security_group.gateway_sg`, port `8765` ingress/egress restricted strictly to `var.vpc_cidr`, zero `0.0.0.0/0` egress), and private VPC Interface Endpoints for ECR and S3.

```bash
cd deploy/terraform
terraform init
terraform plan -var="region=us-east-1" -var="environment=prod" -var="air_gapped_mode=true"
terraform apply -var="region=us-east-1" -var="environment=prod" -var="air_gapped_mode=true"
```

---

## 2. Security & Key Rotation

### 2.1 Authentication, RBAC & Rate Limiting
`security_middleware.py` enforces constant-time Bearer token RBAC (`admin`, `tenant`, `auditor`) and per-key token-bucket rate limiting:

```bash
export NORTH_STAR_REQUIRE_AUTH=1
# Format: comma-separated 'token:tenant_id:role' OR JSON '{"token": ["tenant_id", "role"]}'
export NORTH_STAR_API_KEYS="ns-adm-prod-01:platform:admin,ns-aud-prod-01:secops:auditor,ns-ten-acme-01:acme:tenant"
export NORTH_STAR_RATE_LIMIT_RPS=50
```

- **Role Matrix:** `admin` (`read/write/audit/admin`), `tenant` (`read/write`, tenant-isolated), `auditor` (`read/audit`).
- **Key Rotation (Zero-Downtime Overlap):**
  1. Add the new token alongside the old token in `NORTH_STAR_API_KEYS` (or Kubernetes `auth.existingSecret`) and perform a rolling restart (`kubectl rollout restart deploy/north-star-inference-north-star`).
  2. Update callers/SDK clients to the new Bearer token and confirm zero traffic on the retiring token.
  3. Remove the retiring token from `NORTH_STAR_API_KEYS` and roll pods again.

### 2.2 KMS Key Rotation (`aws_kms_key.evidence_store`)
`deploy/terraform/main.tf` enables automatic annual AWS KMS key rotation (`enable_key_rotation = true`) for evidence receipts and SQLite state volumes. To verify or trigger an on-demand rotation:

```bash
KMS_ARN=$(terraform -chdir=deploy/terraform output -raw kms_key_arn)
aws kms get-key-rotation-status --key-id "$KMS_ARN"
# Optional immediate out-of-band rotation:
aws kms rotate-key-on-demand --key-id "$KMS_ARN"
```

### 2.3 HMAC Webhook Secret Rotation (`incident_notifier.py`)
Outbound incident webhooks are signed with `HMAC-SHA256` in the `X-NorthStar-Signature: sha256=<hex>` header and enforce `SovereignWebhookViolationError` if an `air_gapped` incident targets any non-private/non-local URL.
1. Configure the webhook receiver to accept both the current and next secret via `verify_webhook_signature(raw_bytes, secret, header)`.
2. Update the dispatcher secret in the secret manager / Helm release and roll pods.
3. Send a test webhook, confirm `2xx` delivery and signature match, then revoke the old secret on the receiver.

### 2.4 Tamper-Evident Audit Chain Verification (`GET /api/audit-verify`)
Verify the SHA-256 hash-chained JSONL audit log (`HashChainedAuditLogger` / `verify_chain`) after every deployment, key rotation, or incident:

```bash
curl -sf -H "Authorization: Bearer $NORTH_STAR_AUDITOR_KEY" \
  http://127.0.0.1:8765/api/audit-verify
```

**Expected:** HTTP `200` with `"valid": true` and intact `entry_sha256` linkage back to `GENESIS_HASH` (`64` zeros). Any `"valid": false` response is a **SEV-1 security incident** — freeze writes, snapshot `evidence/`, and escalate to SecOps.

---

## 3. Incident Response Playbooks

Prometheus alert rules live in `deploy/monitoring/prometheus-alerts.yaml` (`KernelDriftRollbackAlert`, `BanditSiliconThroughputDropAlert`, `HighInferenceBurnRateAlert`).

### 3.1 `KernelDriftRollbackAlert` (Critical — Kernel Safety)
- **Trigger:** `increase(north_star_kernel_rollbacks_total[5m]) > 0` (`for: 0m`).
- **Automated Behavior:** `canary_engine.py` aborts candidate kernel rollout at the **5% canary stage** (`aborted_at_pct == 5`), quarantines the drifting candidate, and locks the champion kernel (`kimi-k3-mla`).
- **Operator Action (`POST /api/slo-heal`):**
  ```bash
  curl -sf -X POST http://127.0.0.1:8765/api/slo-heal \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d '{"incident_type": "accuracy_drift_alert", "sovereign_tier": "global", "write_receipt": true}'
  ```
- **Verify:** Response reports `"remediation_status": "HEALED"`, `details.aborted_at_pct == 5`, and `LOCKED_CHAMPION_KERNEL_KIMI_K3_MLA` in `actions_taken`. Inspect `evidence/slo_remediation_receipt.json` before re-promoting any candidate kernel.

### 3.2 `H100 ECC Fault / KV Saturation` (High — Hardware & Memory)
- **Trigger:** H100 PCIe Attention GPU uncorrectable ECC fault or HBM KV utilization > `88%` / `p99 TTFT > 450ms`.
- **Automated Behavior:** `chaos_failover.py` (`h100_ecc_fault`) and `slo_healer.py` (`hbm_kv_saturation`) activate `CLOUD_SPILLOVER_ACTIVATED_BY_ROUTER_XRAY` for `global` traffic while strictly keeping `air_gapped` pinned on the surviving on-prem H100 (`PINNED_ON_SURVIVING_H100_ON_PREM`, `air_gapped_leaks: 0`).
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
- **Verify:** `sovereignty_preserved: true`, `air_gapped_leaks: 0`. Cordon and drain the faulted H100 node; replace GPU before returning to active pool.

### 3.3 `Interconnect Partition` (Critical — Fabric Split)
- **Trigger:** PCIe/fabric partition isolates on-prem compute (`active_replicas == 0`, `hbm_kv_utilization_pct == 100%`).
- **Automated Behavior:** `chaos_failover.py` (`interconnect_partition`) executes:
  - `global` tier -> `CLOUD_FAILOVER_100_PCT` (100% cloud failover via `ClusterSpilloverController`).
  - `air_gapped` tier -> `FAIL_CLOSED_HTTP_503_ZERO_OFF_PREM_LEAK` (**fail-closed HTTP 503**, zero off-prem data egress).
- **Operator Action (`POST /api/chaos`):**
  ```bash
  curl -sf -X POST http://127.0.0.1:8765/api/chaos \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d '{"fault": "interconnect_partition", "write_receipt": true}'
  ```
- **Verify:** Never override `air_gapped` fail-closed `503` to route to public cloud. Restore physical PCIe/InfiniBand fabric links, confirm `air_gapped_leaks == 0`, and re-verify `/api/audit-verify`.

### 3.4 `PII/PHI Auto-Escalation` (`pii_guard.py`)
- **Trigger:** `pii_guard.py` (`scan_and_redact_text`) detects any sensitive entity (`SSN`, Luhn-validated `CREDIT_CARD`, `EMAIL`, `PHONE`, clinical `MRN`, or `API_KEY` such as `sk-...` / `AKIA...`) in a request payload.
- **Automated Behavior:** Automatically locks the request's `recommended_sovereign_tier` to **`air_gapped`**, redacts sensitive spans before logging, and computes a tamper-evident `scan_sha256`.
- **Operator Action:**
  1. Do **not** downgrade an auto-escalated `air_gapped` request back to `global`.
  2. Audit the calling tenant via `GET /api/audit-verify` and confirm zero off-prem spillover occurred.
  3. Notify the tenant to enforce client-side redaction or permanently bind their API key to an `air_gapped` cluster.

---

## 4. Flipping `measured_on_silicon` to `true`

`silicon_bringup_gate.py` enforces a strict **5-gate hardware qualification contract**. If **any** gate fails, status remains `BLOCKED_PRE_SILICON` and `measured_on_silicon` remains `false`.

### The 5 Mandatory Gates
1. **`physical_board_serial_and_timestamp`:** Non-empty physical `board_serial_id` and ISO-8601 `lab_timestamp_iso`.
2. **`measured_throughput_positive`:** Real measured decode throughput `measured_tok_s > 0.0`.
3. **`measured_numerical_cosine_gte_0995`:** On-silicon numerical parity `measured_cosine_similarity >= 0.995`.
4. **`measured_power_within_20kw_envelope`:** Measured rack/board power `0 < measured_power_watts <= 20000`.
5. **`all_4_specialist_signoffs_present`:** All 4 independent specialist roles attested:
   - `hardware_systems_architect`
   - `kernel_numerical_verifier`
   - `distributed_inference_lead`
   - `investor_or_qa_auditor`

### Exact Bring-Up Procedure

**Step 1 — Benchmark Physical Silicon (`live_bench_runner.py`):**
Run concurrent SSE streaming probes against the physical hardware endpoint to produce `evidence/live_sse_benchmark.json` and `bringup_attestation_draft`:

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
Record each independent engineer's attestation in SQLite state:

```bash
for role in hardware_systems_architect kernel_numerical_verifier distributed_inference_lead investor_or_qa_auditor; do
  curl -sf -X POST http://127.0.0.1:8765/api/signoffs \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $NORTH_STAR_ADMIN_KEY" \
    -d "{\"role\": \"$role\", \"signer_name\": \"<engineer-name>\", \"notes\": \"Verified on physical board <serial>\"}"
done
```

**Step 3 — Evaluate & Seal Qualification Gate (`silicon_bringup_gate.py` / `POST /api/bringup-gate`):**
Submit the physical board serial, lab timestamp, measured `tok/s`, cosine similarity, power draw (W), and all 4 specialist roles:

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
Confirm the response and `evidence/silicon_bringup_qualification.json` report:
- `"status": "QUALIFIED_FOR_MEASURED_SILICON"`
- `"qualified_for_measured_silicon": true`
- `"measured_on_silicon": true`
- Non-empty `"qualification_sha256"` digest, and `"missing_specialist_roles": []`.
