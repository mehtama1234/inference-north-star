"""OpenAPI 3.1.0 Specification & Deep-Tech Meta-Hub (:8300) Federation Contract.

Milestone 16:
  - Generates a complete OpenAPI 3.1.0 JSON spec (`GET /openapi.json`) covering all
    Inference North Star HTTP endpoints, OpenAI SSE gateway, Prometheus `/metrics`,
    and Native MCP `/mcp`.
  - Emits a `deep-tech-meta-hub` (`:8300`) compatible federation descriptor
    (`GET /api/federation`) honoring `ADVISORY_SHADOW_ONLY` (`measured_verified: false`).
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any

from bridge_engine import get_ecosystem_health
from mcp_server import TOOLS_SPEC

APP_DIR = Path(__file__).resolve().parent
EVIDENCE_DIR = APP_DIR / "evidence"


def build_openapi_spec(base_url: str = "http://127.0.0.1:8765") -> dict[str, Any]:
    """Return a valid OpenAPI 3.1.0 document for the entire Inference North Star API."""
    return {
        "openapi": "3.1.0",
        "info": {
            "title": "Inference North Star — Autonomous Heterogeneous Inference Fabric API",
            "version": "1.0.0",
            "description": (
                "Unified AFD Layer-Partitioning Compiler, OpenAI-compatible SSE Gateway, "
                "GPU-SPV Private Credit Underwriter, Rack Thermal/Power Auditor, Canary/Chaos "
                "Engines, Policy-as-Code Deploy Pack, and Native MCP JSON-RPC 2.0 Server."
            ),
        },
        "servers": [{"url": base_url}],
        "paths": {
            "/api/health": {"get": {"summary": "Cross-repo health (inferlens-bench, llm-router-xray, Sense-to-Silicon)"}},
            "/api/presets": {"get": {"summary": "List 4 mixed-silicon presets"}},
            "/api/telemetry": {"get": {"summary": "Live multi-tenant FinOps ledger & Thompson-Sampling bandit posteriors"}},
            "/api/federation": {"get": {"summary": "Deep-Tech Meta-Hub (:8300) federation descriptor"}},
            "/openapi.json": {"get": {"summary": "OpenAPI 3.1.0 specification"}},
            "/metrics": {"get": {"summary": "Prometheus exposition format metrics"}},
            "/api/simulate": {"post": {"summary": "Run live AFD vs. 8x H100 roofline & spillover simulation"}},
            "/api/compile": {"post": {"summary": "Compile AFD layer partition + FP32-vs-FP8 numerical verification"}},
            "/api/replay": {"post": {"summary": "Run 24-tick autonomous traffic replay & Eastlink CapEx underwriting"}},
            "/api/spv": {"post": {"summary": "Underwrite 32-node Senior Secured GPU-SPV facility + -50% price stress"}},
            "/api/rack": {"post": {"summary": "Audit 4-node rack power (kW vs. 20kW air-cooled), PUE & 38C thermal stress"}},
            "/api/canary": {"post": {"summary": "Run staged 5%->25%->100% canary kernel promotion with drift abort"}},
            "/api/chaos": {"post": {"summary": "Inject hardware faults (SRAM drop, H100 ECC, partition) & verify MTTR"}},
            "/api/deploy-pack": {"post": {"summary": "Generate & validate K8s, Docker, Prometheus, and Policy-as-Code pack"}},
            "/api/load-bench": {"post": {"summary": "Run live concurrent HTTP load test & Prometheus reconciliation"}},
            "/v1/chat/completions": {"post": {"summary": "OpenAI-compatible disaggregated gateway (stream=true SSE + model=auto)"}},
            "/mcp": {"post": {"summary": "Native MCP JSON-RPC 2.0 endpoint (12 live tools)"}},
        },
    }


def build_federation_descriptor(write_disk: bool = True) -> dict[str, Any]:
    """Emit a Deep-Tech Meta-Hub (:8300) federation contract descriptor."""
    health = get_ecosystem_health()
    s2s = health["repos"]["ai_hardware_analysis"]

    descriptor: dict[str, Any] = {
        "schema": "deep_tech_meta_hub.federated_service.v1",
        "generated_unix_ts": int(time.time()),
        "slug": "inference-north-star",
        "display_name": "Autonomous Heterogeneous Inference Fabric",
        "default_port": 8765,
        "meta_hub_gateway": "http://127.0.0.1:8300",
        "operating_mode": "ADVISORY_SHADOW_ONLY",
        "measured_verified": False,
        "epistemic_boundary": {
            "checked_in_simulation": True,
            "measured_on_silicon": False,
            "sense_to_silicon_packs": s2s.get("pack_count", 0),
            "sense_to_silicon_runs": s2s.get("grand_total_signed_runs", 0),
        },
        "connected_sibling_repos": [
            "inferlens-bench",
            "llm-router-xray",
            "ai-hardware-analysis",
        ],
        "protocols": {
            "openapi": "/openapi.json",
            "openai_gateway": "/v1/chat/completions",
            "prometheus": "/metrics",
            "mcp_http": "/mcp",
            "mcp_tool_count": len(TOOLS_SPEC),
            "mcp_tools": [t["name"] for t in TOOLS_SPEC],
        },
    }

    canonical = json.dumps(descriptor, sort_keys=True, separators=(",", ":")).encode("utf-8")
    descriptor["federation_sha256"] = hashlib.sha256(canonical).hexdigest()

    if write_disk:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        (EVIDENCE_DIR / "meta_hub_federation.json").write_text(json.dumps(descriptor, indent=2), encoding="utf-8")
        (EVIDENCE_DIR / "openapi_v31.json").write_text(json.dumps(build_openapi_spec(), indent=2), encoding="utf-8")

    return descriptor


if __name__ == "__main__":
    d = build_federation_descriptor(write_disk=True)
    print(
        f"Federation Descriptor Exported | Mode: {d['operating_mode']} | "
        f"MCP Tools: {d['protocols']['mcp_tool_count']} | SHA256: {d['federation_sha256'][:16]}..."
    )
