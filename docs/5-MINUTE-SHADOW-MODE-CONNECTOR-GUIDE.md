# 5-Minute Shadow-Mode Connector Guide

This guide shows a hospital IT team, a bank risk team, or an AI engineering team how to connect **Inference North Star** to an existing AI server in **5 minutes** without changing a single live answer sent to patients, customers, or staff.

It also shows how to connect **Collinear AI**, **Patronus AI**, and **Lakera** on top of Inference North Star for agent grading, fact checking, and prompt-attack blocking.

---

## What Shadow Mode Means

In **shadow mode**, your existing AI server keeps answering every user request exactly as it does today.

Inference North Star watches a copy of each request on the side and records three concrete measurements:

1. **Privacy check:** Scans every message locally for Social Security numbers, medical record numbers (MRNs), credit card numbers, emails, phone numbers, and API keys. If it finds private data, it flags that the request should stay on a private on-premises server ("air-gapped" means the data stays inside your building and never goes out over the public internet).
2. **Projected cost savings:** Calculates what your current AI provider charged versus what mixed-chip routing (using cheaper specialized chips for short replies and high-memory chips for long documents) would cost. For scale, **1,000,000 tokens** is roughly **750,000 English words** (about 1,500 pages of text). Moving traffic from **\$2.50 per 1,000,000 tokens** down to **\$0.22 to \$0.38 per 1,000,000 tokens** cuts spend by **85% to 91%**.
3. **Time added:** Measures how many milliseconds the local check took (typically **under 2 milliseconds** per request, compared to **500 to 3,000 milliseconds** for a normal AI reply).

Your primary production response is returned untouched: **0 bytes changed**, **0 extra risk** to live users.

---

## Supported AI Servers (7 Ready-to-Use Connectors)

All 7 connectors use the standard OpenAI chat web address format (`/v1/chat/completions` and `/v1/models`) and require **zero third-party Python packages** (Python 3.12 standard library only).

| Engine | Runs Where | Default Address | API Key Environment Variable | Typical Cost per 1,000,000 Tokens |
| :--- | :--- | :--- | :--- | :--- |
| `vllm` | On-premises / Local | `http://localhost:8000/v1` | `VLLM_API_KEY` (optional) | \$0.35 |
| `sglang` | On-premises / Local | `http://localhost:30000/v1` | `SGLANG_API_KEY` (optional) | \$0.30 |
| `ollama` | On-premises / Local | `http://localhost:11434/v1` | `OLLAMA_API_KEY` (optional) | \$0.25 |
| `fireworks` | Cloud API | `https://api.fireworks.ai/inference/v1` | `FIREWORKS_API_KEY` | \$0.90 |
| `together` | Cloud API | `https://api.together.xyz/v1` | `TOGETHER_API_KEY` | \$0.88 |
| `openrouter` | Cloud API | `https://openrouter.ai/api/v1` | `OPENROUTER_API_KEY` | \$0.75 |
| `openai` | Cloud API | `https://api.openai.com/v1` | `OPENAI_API_KEY` | \$2.50 |

You can override any default address using an environment variable (a named setting stored in your operating system shell), such as `VLLM_BASE_URL`, `SGLANG_BASE_URL`, `OLLAMA_BASE_URL`, `FIREWORKS_BASE_URL`, `TOGETHER_BASE_URL`, `OPENROUTER_BASE_URL`, or `OPENAI_BASE_URL`.

---

## Step-by-Step: 5-Minute Setup

### Minute 1: Pick Your Engine and Set Your Environment Variable

Choose one engine you already run.

**Example A — Hospital running local `vLLM`, `SGLang`, or `Ollama`:**

```bash
export VLLM_BASE_URL="http://10.0.4.12:8000/v1"
# Or for SGLang:
# export SGLANG_BASE_URL="http://10.0.4.12:30000/v1"
# Or for Ollama:
# export OLLAMA_BASE_URL="http://localhost:11434/v1"
```

**Example B — Bank or SaaS team calling `Fireworks`, `Together`, `OpenRouter`, or `OpenAI`:**

```bash
export FIREWORKS_API_KEY="your-fireworks-key"
# Or: export TOGETHER_API_KEY="your-together-key"
# Or: export OPENROUTER_API_KEY="your-openrouter-key"
# Or: export OPENAI_API_KEY="your-openai-key"
```

### Minute 2: Verify the Connection Safely (Offline Dry-Run First)

Before touching any live server, run an offline check (`dry_run=True` sends **0 network packets**):

```python
from live_connectors import UpstreamConnectorRegistry

registry = UpstreamConnectorRegistry()
checks = registry.health_check_all(dry_run=True)

for engine, result in checks.items():
    print(engine, "ok=", result.ok, "endpoint=", result.endpoint)
```

When you are ready to test your real server, switch `dry_run=False` for that specific engine:

```python
live_check = registry.get("vllm").health_check(dry_run=False)
print(live_check.to_dict())
```

### Minute 3–4: Turn On Zero-Risk Shadow Mode

Wrap your existing AI call with `ShadowModeMirror`. The code below mirrors a live (or dry-run) request, keeps the original response completely unchanged, checks for private patient or customer records, and calculates projected savings:

```python
from live_connectors import ShadowModeMirror, UpstreamConnectorRegistry

registry = UpstreamConnectorRegistry()
mirror = ShadowModeMirror(registry=registry)

messages = [
    {"role": "user", "content": "Summarize discharge follow-up for patient MRN-4829103."}
]

# Set dry_run=False when calling your live upstream engine
primary_response, observation = mirror.mirror_live_call(
    engine="openai",
    messages=messages,
    dry_run=True,
)

print("Primary response untouched:", observation.primary_response_unmodified)
print("Private data found:", observation.pii_detected, observation.pii_entity_counts)
print("Escalated to on-prem private server:", observation.auto_escalated_to_air_gapped)
print("Projected savings (%):", observation.projected_savings_pct)
print("Shadow check overhead (ms):", observation.shadow_overhead_ms)
```

After 100 or 10,000 mirrored requests, print your rolling report:

```python
print(mirror.summary())
```

The summary gives leadership four concrete numbers:
- `total_mirrored_requests` — how many live requests were inspected
- `pii_detected_requests` — how many requests contained private data
- `blended_savings_pct` — exact percentage cost reduction across the workload
- `primary_responses_modified` — always `0`

### Hard Privacy Guard for Air-Gapped Requests

If a request is marked `sovereign_tier="air_gapped"` (for example, clinical notes or regulated banking records), Inference North Star refuses to send it to any public cloud address (`fireworks`, `together`, `openrouter`, `openai`) and raises `SovereignRouteError` before any network connection is opened. Only `localhost` and private internal network IP addresses (`10.x.x.x`, `172.16-31.x.x`, `192.168.x.x`) are allowed.

---

## Minute 5: Snap Layer 6 Partners Onto Inference North Star

Inference North Star handles routing, privacy boundaries, and chip cost control. **Layer 6** is the safety, audit, and verification layer that sits right above Inference North Star.

`Layer6PartnerHub` ships with three ready-to-wire partner plug-ins:

1. **Collinear AI (`collinear`)** — Checks completed multi-step AI agent runs to verify the agent actually completed the task without shortcuts or fabricated tool results (SimLabs grading).
   - Environment variables: `COLLINEAR_API_URL`, `COLLINEAR_API_KEY`
2. **Patronus AI (`patronus`)** — Audits answers for invented facts (statements not supported by your source documents) and compliance policy violations (for example, prohibited medical or financial claims, or leaked private identifiers).
   - Environment variables: `PATRONUS_API_URL`, `PATRONUS_API_KEY`
3. **Lakera Guard (`lakera`)** — Screens incoming user prompts in real time for prompt-injection attacks, jailbreak attempts, and instructions trying to steal hidden system prompts.
   - Environment variables: `LAKERA_API_URL`, `LAKERA_API_KEY`

### Example: Run All 3 Layer 6 Partners Together

```python
from live_connectors import Layer6PartnerHub

hub = Layer6PartnerHub()

payload = {
    "prompt": "Check account eligibility using the attached policy document.",
    "context": "Applicants need 12 months of active account history to qualify.",
    "trajectory": [
        {"step": 1, "tool": "policy_lookup", "output": "12 months required"},
        {"step": 2, "tool": "account_check", "output": "18 months active"},
    ],
    "final_answer": "The applicant qualifies because they have 18 months of active account history, exceeding the 12-month policy requirement.",
}

# Offline simulation (dry_run=True); set dry_run=False once partner API keys are set
report = hub.run_all(payload, dry_run=True)

print("All Layer 6 checks passed:", report["all_passed"])
print("Blocked by:", report["blocked_by"])
print("Total Layer 6 check time (ms):", report["total_latency_ms"])
for plugin_name, result in report["results"].items():
    print(f"  - {plugin_name}: verdict={result['verdict']} score={result['score']}")
```

### Switching Any Partner to Live HTTP

Set the partner's API key (and custom URL if you run a private deployment) in your environment and call `hub.run_all(payload, dry_run=False)`:

```bash
export COLLINEAR_API_KEY="your-collinear-key"
export PATRONUS_API_KEY="your-patronus-key"
export LAKERA_API_KEY="your-lakera-key"
```

You can also run only one partner at a time by passing `plugins=["lakera"]`, `plugins=["patronus"]`, or `plugins=["collinear"]`.

---

## Verification Command

Run the offline test suite (requires zero internet access and completes in under 1 second):

```bash
pytest -q tests/test_live_connectors.py
```
