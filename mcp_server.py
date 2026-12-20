"""Native MCP JSON-RPC 2.0 Server for Inference North Star.

Zero-dependency Python 3.12 stdlib implementation supporting both:
  - stdio transport (`python mcp_server.py`)
  - HTTP JSON-RPC transport (`POST /mcp` via server.py)

Exposes 5 live tools:
  1. north_star_doctor
  2. north_star_simulate_afd
  3. north_star_compile_kernel
  4. north_star_run_replay
  5. north_star_verify_bundle
"""

from __future__ import annotations

import json
import sys
from typing import Any

from afd_compiler import compile_and_verify
from autonomous_loop import run_autonomous_replay
from batch_queue import GLOBAL_BATCH_QUEUE
from bridge_engine import get_ecosystem_health, run_unified_simulation
from canary_engine import run_canary_rollout
from chaos_failover import run_chaos_drill
from compliance_auditor import run_compliance_audit
from deploy_manifest import generate_deploy_pack
from eval_harness import run_partner_eval
from fleet_federator import build_default_fleet
from hardware_probe import probe_host_hardware
from kv_tier_planner import plan_kv_tiering
from load_benchmark import run_concurrent_load_benchmark
from north_star_cli import cmd_verify_bundle
from pii_guard import scan_and_redact_text
from pilot_kit_generator import generate_customer_pilot_kit
from precision_spec_planner import optimize_serving_plan
from prefix_cache_router import build_default_prefix_router
from rack_physics import audit_rack_physics
from shadow_audit import run_customer_shadow_audit
from silicon_bringup_gate import evaluate_silicon_bringup_gate
from slo_healer import heal_slo_incident
from spv_underwriter import underwrite_spv_facility
from telemetry_bandit import GLOBAL_TELEMETRY

MCP_PROTOCOL_VERSION = "2024-11-05"

TOOLS_SPEC: list[dict[str, Any]] = [
    {
        "name": "north_star_doctor",
        "description": "Check live connectivity across inferlens-bench, llm-router-xray, and Sense-to-Silicon (52 packs / 18,201 runs).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "north_star_simulate_afd",
        "description": "Run live Attention-FFN Disaggregation vs. 8x H100 SXM roofline, KV-cache, and sovereignty spillover simulation.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "model_params_b": {"type": "number", "default": 120.0},
                "context_k": {"type": "integer", "default": 4},
                "batch_size": {"type": "integer", "default": 4},
                "roofline_pct": {"type": "number", "default": 97.0},
                "failure_mode": {"type": ["string", "null"], "default": None},
            },
        },
    },
    {
        "name": "north_star_compile_kernel",
        "description": "Partition Attention vs. FFN across mixed silicon, run FP32-vs-FP8 numerical verification, and sign a SHA-256 receipt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "preset_key": {"type": "string", "default": "kimi-k3-mla"},
                "batch_size": {"type": "integer", "default": 4},
                "inject_drift": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "north_star_run_replay",
        "description": "Execute 24-tick multi-tenant traffic replay, enforce air-gapped sovereignty, and compute Eastlink Capital CapEx underwriting.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "ticks": {"type": "integer", "default": 24},
                "model_params_b": {"type": "number", "default": 120.0},
                "api_price_per_1m_usd": {"type": "number", "default": 0.60},
            },
        },
    },
    {
        "name": "north_star_verify_bundle",
        "description": "Independently recompute and verify the SHA-256 cryptographic integrity and honesty invariants of eastlink_release_bundle.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_path": {"type": ["string", "null"], "default": None},
            },
        },
    },
    {
        "name": "north_star_underwrite_spv",
        "description": "Underwrite a Senior Secured GPU-SPV Private Credit facility comparing Monolithic 8x H100 SXM vs. Heterogeneous AFD on DSCR, Equity MOIC, and -50% API price stress.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "nodes": {"type": "integer", "default": 32},
                "ltv": {"type": "number", "default": 0.65},
                "annual_coupon": {"type": "number", "default": 0.09},
                "stress_price_cut_pct": {"type": "number", "default": 0.50},
            },
        },
    },
    {
        "name": "north_star_audit_rack",
        "description": "Audit physical rack power (kW vs. 20kW air-cooled breaker), PUE electricity OPEX, Tokens/Watt, and 38C thermal junction margin.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "nodes_per_rack": {"type": "integer", "default": 4},
                "rack_breaker_kw": {"type": "number", "default": 20.0},
                "kwh_usd": {"type": "number", "default": 0.10},
            },
        },
    },
    {
        "name": "north_star_telemetry_snapshot",
        "description": "Return live multi-tenant FinOps ledger, Thompson-Sampling silicon bandit posteriors, and cumulative gateway metrics.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "north_star_run_canary",
        "description": "Run staged 5%->25%->100% shadow/canary kernel promotion with numerical equivalence and P99 TTFT gates; auto-aborts at 5% on drift.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "preset_key": {"type": "string", "default": "kimi-k3-mla"},
                "inject_drift": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "north_star_generate_deploy_pack",
        "description": "Generate and validate production Policy-as-Code, Dockerfile, Kubernetes Deployment, and Prometheus scrape manifests.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "namespace": {"type": "string", "default": "inference-north-star"},
                "replicas": {"type": "integer", "default": 3},
            },
        },
    },
    {
        "name": "north_star_run_load_bench",
        "description": "Execute a real concurrent multi-threaded HTTP load benchmark against the gateway and reconcile live Prometheus /metrics counters.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "total_requests": {"type": "integer", "default": 16},
                "concurrent_workers": {"type": "integer", "default": 4},
            },
        },
    },
    {
        "name": "north_star_run_chaos",
        "description": "Run a hardware fault-injection chaos drill (sram_card_drop, h100_ecc_fault, interconnect_partition) verifying MTTR and zero air-gapped leaks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "fault": {"type": "string", "default": "sram_card_drop"},
            },
        },
    },
    {
        "name": "north_star_run_shadow_audit",
        "description": "Replay anonymized customer prompt logs through AFD + sovereignty pipeline and evaluate 3-gate LOI conversion eligibility.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "customer_name": {"type": "string", "default": "DesignPartner-Alpha"},
                "preset_key": {"type": "string", "default": "gpt-oss-120b"},
            },
        },
    },
    {
        "name": "north_star_eval_bringup_gate",
        "description": "Evaluate physical hardware lab attestation against 5 strict qualification gates required to flip measured_on_silicon to true.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "north_star_fleet_route",
        "description": "Route a request across multi-region clusters enforcing eu_sovereign GDPR and air_gapped on-prem residency invariants.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "sovereign_tier": {"type": "string", "default": "global"},
                "prefer": {"type": "string", "default": "latency"},
            },
        },
    },
    {
        "name": "north_star_run_eval",
        "description": "Run the 12-task Partner Accuracy Eval Harness (Math, Code, Clinical, JSON Schema) enforcing <=1.0% accuracy delta and 100% JSON schema compliance.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "preset_key": {"type": "string", "default": "kimi-k3-mla"},
                "inject_drift": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "north_star_generate_pilot_kit",
        "description": "Generate a personalized Customer Pilot Proposal and 3-Gate LOI packet backed by live shadow audit, eval harness, and geo-sovereign routing.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "customer_name": {"type": "string", "default": "AcmeAI"},
                "monthly_spend_usd": {"type": "number", "default": 120000.0},
                "sovereign_tier": {"type": "string", "default": "air_gapped"},
            },
        },
    },
    {
        "name": "north_star_optimize_precision_spec",
        "description": "Optimize BF16/FP8/NVFP4/MXFP4 precision and adaptive EAGLE-3/MTP speculative decoding depth with automatic compute-bound batch cutoff.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "model_params_b": {"type": "number", "default": 120.0},
                "batch_size": {"type": "integer", "default": 1},
                "target_tpot_ms": {"type": "number", "default": 15.0},
                "max_accuracy_delta_pct": {"type": "number", "default": 1.0},
            },
        },
    },
    {
        "name": "north_star_heal_slo",
        "description": "Run closed-loop autonomous SLO remediation for p99_tpot_spike, hbm_kv_saturation, accuracy_drift_alert, or region_outage with zero sovereignty leaks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "incident_type": {"type": "string", "default": "p99_tpot_spike"},
                "sovereign_tier": {"type": "string", "default": "global"},
                "batch_size": {"type": "integer", "default": 4},
            },
        },
    },
    {
        "name": "north_star_plan_kv_tier",
        "description": "Plan Mooncake/RadixAttention/LMCache KV-cache tiering (HBM -> CPU DRAM -> NVMe/RDMA) and compute exact Recompute-vs-Fetch crossover.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "model_params_b": {"type": "number", "default": 120.0},
                "attention": {"type": "string", "default": "mla"},
                "context_tokens": {"type": "integer", "default": 32768},
                "prefix_hit_rate": {"type": "number", "default": 0.75},
                "tier": {"type": "string", "default": "cpu_dram"},
            },
        },
    },
    {
        "name": "north_star_probe_hardware",
        "description": "Probe local host CPU/OS and safely detect NVIDIA/AMD accelerators to recommend the optimal serving preset.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "north_star_run_compliance_audit",
        "description": "Run the live 10-control SOC2 / HIPAA / GDPR / NIST AI RMF compliance audit across the North Star platform.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "north_star_prefix_route",
        "description": "Route a prompt with SHA-256 prefix-hash session affinity preserving 90% warm prompt-cache discounts while enforcing air_gapped on-prem residency.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prefix_text": {"type": "string", "default": "system: autonomous agent"},
                "prompt_tokens": {"type": "integer", "default": 8192},
                "sovereign_tier": {"type": "string", "default": "global"},
            },
        },
    },
    {
        "name": "north_star_submit_batch",
        "description": "Submit an OpenAI-compatible offline batch job (50% off-peak discount, automatic COMPUTE_BOUND_BATCH_CUTOFF, air_gapped lock).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "tenant_id": {"type": "string", "default": "mcp-batch-tenant"},
                "model": {"type": "string", "default": "gpt-oss-120b"},
                "sovereign_tier": {"type": "string", "default": "global"},
                "requests": {"type": "array"},
            },
        },
    },
    {
        "name": "north_star_scan_pii",
        "description": "Scan text locally for PII/PHI (SSN, Luhn credit card, MRN, API keys, email, phone), optionally redact, and return recommended sovereign tier.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
                "redact": {"type": "boolean", "default": True},
            },
        },
    },
]


def _dispatch_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "north_star_doctor":
        return get_ecosystem_health()
    if name == "north_star_simulate_afd":
        return run_unified_simulation(
            model_params_b=float(args.get("model_params_b", 120.0)),
            context_k=int(args.get("context_k", 4)),
            batch_size=int(args.get("batch_size", 4)),
            roofline_pct=float(args.get("roofline_pct", 97.0)),
            failure_mode=args.get("failure_mode"),
        )
    if name == "north_star_compile_kernel":
        return compile_and_verify(
            preset_key=str(args.get("preset_key", "kimi-k3-mla")),
            batch_size=int(args.get("batch_size", 4)),
            inject_drift=bool(args.get("inject_drift", False)),
            write_receipt=False,
        )
    if name == "north_star_run_replay":
        return run_autonomous_replay(
            ticks=int(args.get("ticks", 24)),
            model_params_b=float(args.get("model_params_b", 120.0)),
            api_price_per_1m_usd=float(args.get("api_price_per_1m_usd", 0.60)),
            write_dossier=False,
        )
    if name == "north_star_verify_bundle":
        return cmd_verify_bundle(bundle_path=args.get("bundle_path"))
    if name == "north_star_underwrite_spv":
        return underwrite_spv_facility(
            nodes=int(args.get("nodes", 32)),
            ltv=float(args.get("ltv", 0.65)),
            annual_coupon=float(args.get("annual_coupon", 0.09)),
            stress_price_cut_pct=float(args.get("stress_price_cut_pct", 0.50)),
            write_receipt=False,
        )
    if name == "north_star_audit_rack":
        return audit_rack_physics(
            nodes_per_rack=int(args.get("nodes_per_rack", 4)),
            rack_breaker_kw=float(args.get("rack_breaker_kw", 20.0)),
            kwh_usd=float(args.get("kwh_usd", 0.10)),
            write_receipt=False,
        )
    if name == "north_star_telemetry_snapshot":
        return GLOBAL_TELEMETRY.snapshot()
    if name == "north_star_run_canary":
        return run_canary_rollout(
            preset_key=str(args.get("preset_key", "kimi-k3-mla")),
            inject_drift=bool(args.get("inject_drift", False)),
            write_receipt=False,
        )
    if name == "north_star_generate_deploy_pack":
        return generate_deploy_pack(
            namespace=str(args.get("namespace", "inference-north-star")),
            replicas=int(args.get("replicas", 3)),
            write_disk=False,
        )
    if name == "north_star_run_load_bench":
        return run_concurrent_load_benchmark(
            total_requests=int(args.get("total_requests", 16)),
            concurrent_workers=int(args.get("concurrent_workers", 4)),
            write_receipt=False,
        )
    if name == "north_star_run_chaos":
        return run_chaos_drill(
            fault=str(args.get("fault", "sram_card_drop")),
            write_receipt=False,
        )
    if name == "north_star_run_shadow_audit":
        return run_customer_shadow_audit(
            customer_name=str(args.get("customer_name", "DesignPartner-Alpha")),
            records=args.get("records"),
            preset_key=str(args.get("preset_key", "gpt-oss-120b")),
            write_receipt=False,
        )
    if name == "north_star_eval_bringup_gate":
        return evaluate_silicon_bringup_gate(args, write_receipt=False)
    if name == "north_star_fleet_route":
        return build_default_fleet().route_request(
            sovereign_tier=str(args.get("sovereign_tier", "global")),
            prefer=str(args.get("prefer", "latency")),
        )
    if name == "north_star_run_eval":
        return run_partner_eval(
            preset_key=str(args.get("preset_key", "kimi-k3-mla")),
            inject_drift=bool(args.get("inject_drift", False)),
            write_receipt=False,
        )
    if name == "north_star_generate_pilot_kit":
        return generate_customer_pilot_kit(
            customer_name=str(args.get("customer_name", "AcmeAI")),
            monthly_spend_usd=float(args.get("monthly_spend_usd", 120000.0)),
            sovereign_tier=str(args.get("sovereign_tier", "air_gapped")),
            write_disk=False,
        )
    if name == "north_star_optimize_precision_spec":
        return optimize_serving_plan(
            model_params_b=float(args.get("model_params_b", 120.0)),
            batch_size=int(args.get("batch_size", 1)),
            target_tpot_ms=float(args.get("target_tpot_ms", 15.0)),
            max_accuracy_delta_pct=float(args.get("max_accuracy_delta_pct", 1.0)),
        )
    if name == "north_star_heal_slo":
        return heal_slo_incident(
            incident_type=str(args.get("incident_type", "p99_tpot_spike")),
            sovereign_tier=str(args.get("sovereign_tier", "global")),
            batch_size=int(args.get("batch_size", 4)),
            write_receipt=False,
        )
    if name == "north_star_plan_kv_tier":
        return plan_kv_tiering(
            model_params_b=float(args.get("model_params_b", 120.0)),
            attention=str(args.get("attention", "mla")),
            context_tokens=int(args.get("context_tokens", 32768)),
            prefix_hit_rate=float(args.get("prefix_hit_rate", 0.75)),
            tier=str(args.get("tier", "cpu_dram")),
        )
    if name == "north_star_probe_hardware":
        return probe_host_hardware(write_receipt=False)
    if name == "north_star_run_compliance_audit":
        return run_compliance_audit(write_artifacts=False)
    if name == "north_star_prefix_route":
        return build_default_prefix_router().route_prefix(
            prefix_text=str(args.get("prefix_text", "system: autonomous agent")),
            prompt_tokens=int(args.get("prompt_tokens", 8192)),
            sovereign_tier=str(args.get("sovereign_tier", "global")),
        )
    if name == "north_star_submit_batch":
        reqs = args.get("requests") or [{"prompt_tokens": 2048, "completion_tokens": 512}]
        return GLOBAL_BATCH_QUEUE.submit_batch(
            tenant_id=str(args.get("tenant_id", "mcp-batch-tenant")),
            model=str(args.get("model", "gpt-oss-120b")),
            requests=reqs,
            sovereign_tier=str(args.get("sovereign_tier", "global")),
        )
    if name == "north_star_scan_pii":
        return scan_and_redact_text(
            str(args.get("text", "")),
            redact=bool(args.get("redact", True)),
        )
    raise ValueError(f"Unknown MCP tool: {name}")


def handle_mcp_request(req: dict[str, Any]) -> dict[str, Any]:
    """Handle a single JSON-RPC 2.0 MCP request."""
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    try:
        if method == "initialize":
            result = {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "serverInfo": {"name": "inference-north-star-mcp", "version": "1.0.0"},
                "capabilities": {"tools": {}},
            }
        elif method == "tools/list":
            result = {"tools": TOOLS_SPEC}
        elif method == "tools/call":
            tool_name = str(params.get("name", ""))
            tool_args = params.get("arguments") or {}
            payload = _dispatch_tool(tool_name, tool_args)
            result = {
                "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                "structuredContent": payload,
                "isError": False,
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        return {"jsonrpc": "2.0", "id": req_id, "result": result}
    except Exception as exc:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32603, "message": str(exc)},
        }


def run_stdio() -> None:  # pragma: no cover
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = handle_mcp_request(json.loads(line))
        sys.stdout.write(json.dumps(resp) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":  # pragma: no cover
    run_stdio()
