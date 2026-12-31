"""Zero-dependency HTTP server for the Inference North Star live unified console.

Serves:
  - Static UI: index.html, styles.css, app.js
  - GET  /api/health    -> Live connection status for inferlens-bench, llm-router-xray, Drawing Set
  - POST /api/simulate  -> Runs bridge_engine.run_unified_simulation() across all connected repos
"""

from __future__ import annotations

import json
import math
import os
import uuid
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from afd_compiler import TARGET_PRESETS, compile_and_verify
from autonomous_loop import run_autonomous_replay
from batch_queue import GLOBAL_BATCH_QUEUE
from bridge_engine import get_ecosystem_health, run_unified_simulation
from canary_engine import run_canary_rollout
from chaos_failover import run_chaos_drill
from compliance_auditor import run_compliance_audit
from deploy_manifest import generate_deploy_pack
from eval_harness import run_partner_eval
from federation_contract import build_federation_descriptor, build_openapi_spec
from financial_model import generate_seed_financial_model
from fleet_federator import build_default_fleet
from gateway_proxy import format_sse_stream, handle_chat_completion
from hardware_bench_harness import run_hardware_benchmark
from hardware_probe import probe_host_hardware
from incident_notifier import SovereignWebhookViolationError, dispatch_incident_webhook
from kv_tier_planner import plan_kv_tiering
from live_connectors import Layer6PartnerHub, UpstreamConnectorRegistry
from load_benchmark import run_concurrent_load_benchmark
from mcp_server import handle_mcp_request
from oidc_auth import AuthError, OIDCConfig, issue_hs256_jwt, verify_hs256_jwt
from openai_compat_extra import handle_embeddings, list_openai_models
from pii_guard import scan_and_redact_text
from pilot_kit_generator import generate_customer_pilot_kit
from precision_spec_planner import optimize_serving_plan
from prefix_cache_router import build_default_prefix_router
from rack_physics import audit_rack_physics
from security_middleware import (
    SECURITY_HEADERS,
    APIKeyAuth,
    HashChainedAuditLogger,
    TokenBucketRateLimiter,
    verify_chain,
)
from shadow_audit import run_customer_shadow_audit
from silicon_bringup_gate import evaluate_silicon_bringup_gate
from slo_healer import heal_slo_incident
from spv_underwriter import underwrite_spv_facility
from state_store import NorthStarStateStore
from telemetry_bandit import GLOBAL_TELEMETRY, TenantBudgetExceededError
from upstream_connector import UpstreamPool, UpstreamTarget

APP_DIR = Path(__file__).resolve().parent
AUDIT_LOGGER = HashChainedAuditLogger()
AUTH_GUARD = APIKeyAuth()
_RATE_LIMIT_RPS = os.environ.get("NORTH_STAR_RATE_LIMIT_RPS", "").strip()
RATE_LIMITER: TokenBucketRateLimiter | None = (
    TokenBucketRateLimiter(
        rate_per_sec=float(_RATE_LIMIT_RPS),
        burst=float(os.environ.get("NORTH_STAR_RATE_LIMIT_BURST", _RATE_LIMIT_RPS)),
    )
    if _RATE_LIMIT_RPS
    else None
)
_GUARD_EXEMPT_PATHS: frozenset[str] = frozenset(
    {
        "/api/health",
        "/api/auth/session",
        "/metrics",
        "/",
        "/index.html",
        "/ops.html",
        "/styles.css",
        "/app.js",
        "styles.css",
        "app.js",
    }
)
_LOCAL_DEMO_JWT_SECRET = "north-star-local-demo-hs256-secret"
_ALLOWED_DEMO_ROLES: frozenset[str] = frozenset(
    {"admin", "operator", "auditor", "viewer", "tenant"}
)


def _mask_jwt(token: str) -> str:
    if len(token) <= 28:
        return token
    return f"{token[:14]}...{token[-10:]}"


def _handle_auth_session(req: dict) -> tuple[dict, HTTPStatus]:
    oidc_cfg = OIDCConfig.from_env()
    require_auth = os.environ.get("NORTH_STAR_REQUIRE_AUTH", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    raw_token = req.get("token")
    if raw_token is not None and str(raw_token).strip():
        token_str = str(raw_token).strip()
        if token_str.lower().startswith("bearer "):
            token_str = token_str[7:].strip()

        if oidc_cfg.jwt_secret:
            verify_secret = oidc_cfg.jwt_secret
            mode = oidc_cfg.mode
        elif not require_auth:
            verify_secret = _LOCAL_DEMO_JWT_SECRET
            mode = "local_demo_hs256"
        else:
            return (
                {
                    "authenticated": False,
                    "error": "AUTH_NOT_CONFIGURED",
                    "detail": "NORTH_STAR_JWT_SECRET is not configured for HS256 token verification.",
                },
                HTTPStatus.UNAUTHORIZED,
            )

        try:
            ctx = verify_hs256_jwt(
                token_str,
                verify_secret,
                expected_issuer=oidc_cfg.issuer or None,
                expected_audience=oidc_cfg.audience or None,
                clock_skew_sec=oidc_cfg.clock_skew_sec,
            )
        except AuthError as exc:
            return (
                {
                    "authenticated": False,
                    "error": "INVALID_TOKEN",
                    "detail": str(exc),
                },
                HTTPStatus.UNAUTHORIZED,
            )

        return (
            {
                "authenticated": True,
                "subject": ctx.subject,
                "tenant_id": ctx.tenant_id,
                "role": ctx.role,
                "issuer": ctx.issuer or oidc_cfg.issuer or "urn:inference-north-star:local-oidc",
                "token_preview": _mask_jwt(token_str),
                "mode": mode,
            },
            HTTPStatus.OK,
        )

    demo_tenant_raw = req.get("demo_tenant")
    if demo_tenant_raw is not None and str(demo_tenant_raw).strip():
        if require_auth:
            return (
                {
                    "authenticated": False,
                    "error": "DEMO_AUTH_DISABLED",
                    "detail": "Demo SSO session issuance is disabled when NORTH_STAR_REQUIRE_AUTH is enabled.",
                },
                HTTPStatus.FORBIDDEN,
            )

        demo_tenant = str(demo_tenant_raw).strip()
        demo_role = str(req.get("demo_role") or "admin").strip() or "admin"
        if demo_role not in _ALLOWED_DEMO_ROLES:
            return (
                {
                    "authenticated": False,
                    "error": "INVALID_ROLE",
                    "detail": f"Unsupported demo_role {demo_role!r}; expected one of {sorted(_ALLOWED_DEMO_ROLES)}.",
                },
                HTTPStatus.BAD_REQUEST,
            )

        signing_secret = oidc_cfg.jwt_secret or _LOCAL_DEMO_JWT_SECRET
        mode = oidc_cfg.mode if oidc_cfg.jwt_secret else "local_demo_hs256"
        issuer = oidc_cfg.issuer or "urn:inference-north-star:local-oidc"
        claims: dict[str, object] = {
            "sub": f"{demo_role}@{demo_tenant}",
            "tenant_id": demo_tenant,
            "role": demo_role,
            "iss": issuer,
        }
        if oidc_cfg.audience:
            claims["aud"] = oidc_cfg.audience

        issued_jwt = issue_hs256_jwt(claims, signing_secret, ttl_sec=3600)
        ctx = verify_hs256_jwt(
            issued_jwt,
            signing_secret,
            expected_issuer=oidc_cfg.issuer or None,
            expected_audience=oidc_cfg.audience or None,
            clock_skew_sec=oidc_cfg.clock_skew_sec,
        )
        return (
            {
                "authenticated": True,
                "subject": ctx.subject,
                "tenant_id": ctx.tenant_id,
                "role": ctx.role,
                "issuer": ctx.issuer,
                "token": issued_jwt,
                "token_preview": _mask_jwt(issued_jwt),
                "mode": mode,
            },
            HTTPStatus.OK,
        )

    return (
        {
            "authenticated": False,
            "error": "MISSING_AUTH_INPUT",
            "detail": "Provide either 'token' (HS256 JWT) or 'demo_tenant'.",
        },
        HTTPStatus.BAD_REQUEST,
    )
STATE_STORE = NorthStarStateStore()
FLEET_ROUTER = build_default_fleet()
PREFIX_ROUTER = build_default_prefix_router()
UPSTREAM_POOL = UpstreamPool(
    targets=[
        UpstreamTarget("local-h100-vllm", "http://127.0.0.1:8000", "h100_gpu", is_on_prem=True),
        UpstreamTarget("local-corsair-afd", "http://127.0.0.1:8001", "corsair_sram", is_on_prem=True),
    ]
)


class NorthStarHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(APP_DIR), **kwargs)

    def _send_json(
        self,
        payload: dict,
        status: int = HTTPStatus.OK,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        raw = json.dumps(payload, indent=2).encode("utf-8")
        req_id = f"req-{uuid.uuid4().hex[:12]}"
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Request-ID", req_id)
        for sk, sv in SECURITY_HEADERS.items():
            self.send_header(sk, sv)
        if extra_headers:
            for k, v in extra_headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(raw)
        try:
            AUDIT_LOGGER.log(
                request_id=req_id,
                tenant_id=getattr(self, "_tenant_id", None) or self.headers.get("X-Tenant-ID", "anonymous"),
                method=self.command,
                path=self.path.split("?")[0],
                status=int(status),
            )
        except Exception:
            pass

    def _enforce_request_guards(self) -> tuple[bool, str]:
        path = self.path.split("?")[0]
        tenant_id = self.headers.get("X-Tenant-ID", "anonymous")
        if path in _GUARD_EXEMPT_PATHS:
            self._tenant_id = tenant_id
            return (True, tenant_id)

        if AUTH_GUARD is not None and AUTH_GUARD.enabled:
            identity = AUTH_GUARD.authenticate(self.headers.get("Authorization"))
            if identity is None:
                self._tenant_id = "anonymous"
                self._send_json({"error": "UNAUTHORIZED"}, status=HTTPStatus.UNAUTHORIZED)
                return (False, "anonymous")
            tenant_id = identity[0]

        self._tenant_id = tenant_id
        if RATE_LIMITER is not None:
            allowed, retry_after = RATE_LIMITER.allow(tenant_id)
            if not allowed:
                self._send_json(
                    {"error": "RATE_LIMIT_EXCEEDED", "retry_after_s": retry_after},
                    status=HTTPStatus.TOO_MANY_REQUESTS,
                    extra_headers={"Retry-After": str(max(1, math.ceil(retry_after)))},
                )
                return (False, tenant_id)

        return (True, tenant_id)

    SHORTCUT_REDIRECTS: dict[str, str] = {
        "/tech-deck": "/course/System-Architecture-and-Design-Deck.html",
        "/architecture": "/course/System-Architecture-and-Design-Deck.html",
        "/vision": "/course/Visionary-Master-Keynote-Deck.html",
        "/landscape": "/research-series/07-full-startup-landscape-and-lean-canvas/Startup-Landscape-Lean-Canvas-Keynote-Deck.html",
        "/keynote": "/course/Conference-Keynote-Slide-Deck.html",
        "/whitepaper": "/course/First-Principles-AI-Inference-Whitepaper.html",
        "/course": "/course/course.html",
        "/pitch": "/evidence/Eastlink-Capital-10-Slide-Pitch-Deck.html",
        "/favicon.ico": "/assets/favicon.svg",
    }

    def do_GET(self) -> None:
        path = self.path.split("?")[0]
        if path in self.SHORTCUT_REDIRECTS:
            target = self.SHORTCUT_REDIRECTS[path]
            self.send_response(HTTPStatus.FOUND)
            self.send_header("Location", target)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            for sk, sv in SECURITY_HEADERS.items():
                self.send_header(sk, sv)
            self.end_headers()
            return
        allowed, _tenant_id = self._enforce_request_guards()
        if not allowed:
            return
        if path == "/api/health":
            self._send_json(get_ecosystem_health())
            return
        if path == "/api/audit-verify":
            self._send_json(verify_chain(AUDIT_LOGGER.path))
            return
        if path == "/api/signoffs":
            self._send_json({"signoffs": STATE_STORE.list_specialist_signoffs()})
            return
        if path == "/api/upstreams":
            self._send_json({"upstreams": UPSTREAM_POOL.status()})
            return
        if path == "/api/hardware-probe":
            self._send_json(probe_host_hardware(write_receipt=False))
            return
        if path == "/api/hardware-bench":
            self._send_json(run_hardware_benchmark(dry_run=True, write_receipt=False))
            return
        if path == "/api/connectors":
            reg = UpstreamConnectorRegistry()
            hub = Layer6PartnerHub()
            self._send_json(
                {
                    "upstreams": reg.health_check_all(dry_run=True),
                    "layer6_partners": [p.name for p in hub.plugins] if hasattr(hub, "plugins") else ["collinear", "patronus", "lakera"],
                }
            )
            return
        if path == "/api/financial-model":
            self._send_json(generate_seed_financial_model(write_json=False))
            return
        if path == "/api/compliance-audit":
            self._send_json(run_compliance_audit(write_artifacts=False))
            return
        if path == "/v1/batches":
            self._send_json({"object": "list", "data": GLOBAL_BATCH_QUEUE.list_batches()})
            return
        if path == "/v1/models":
            self._send_json(list_openai_models())
            return
        if path.startswith("/v1/batches/"):
            batch_id = path.split("/v1/batches/", 1)[1]
            batch = GLOBAL_BATCH_QUEUE.get_batch(batch_id)
            if batch is None:
                self._send_json({"error": "BATCH_NOT_FOUND"}, status=HTTPStatus.NOT_FOUND)
                return
            self._send_json(batch)
            return
        if path == "/api/federation":
            self._send_json(build_federation_descriptor(write_disk=False))
            return
        if path == "/openapi.json":
            self._send_json(build_openapi_spec())
            return
        if path == "/api/telemetry":
            self._send_json(GLOBAL_TELEMETRY.snapshot())
            return
        if path == "/metrics":
            prom = GLOBAL_TELEMETRY.render_prometheus().encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(prom)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(prom)
            return
        if path == "/api/presets":
            self._send_json(
                {
                    "presets": [
                        {"key": p.key, "label": p.label, "target_roofline_pct": p.target_roofline_pct}
                        for p in TARGET_PRESETS.values()
                    ]
                }
            )
            return
        super().do_GET()

    def do_POST(self) -> None:
        allowed, _tenant_id = self._enforce_request_guards()
        if not allowed:
            return
        path = self.path.split("?")[0]
        if path in (
            "/api/simulate",
            "/api/compile",
            "/api/replay",
            "/api/spv",
            "/api/rack",
            "/api/canary",
            "/api/deploy-pack",
            "/api/load-bench",
            "/api/chaos",
            "/api/shadow-audit",
            "/api/bringup-gate",
            "/api/signoffs",
            "/api/fleet-route",
            "/api/eval-harness",
            "/api/pilot-kit",
            "/api/precision-plan",
            "/api/slo-heal",
            "/api/kv-tier",
            "/api/prefix-route",
            "/api/notify-incident",
            "/api/pii-scan",
            "/api/auth/session",
            "/v1/batches",
            "/v1/embeddings",
            "/v1/chat/completions",
            "/mcp",
        ):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                req = json.loads(body.decode("utf-8"))
                if path == "/mcp":
                    self._send_json(handle_mcp_request(req))
                    return
                if path == "/v1/embeddings":
                    self._send_json(handle_embeddings(req))
                    return
                if path == "/api/auth/session":
                    auth_payload, auth_status = _handle_auth_session(req)
                    self._send_json(auth_payload, status=auth_status)
                    return
                if path == "/api/pii-scan":
                    self._send_json(
                        scan_and_redact_text(
                            str(req.get("text", "")),
                            redact=bool(req.get("redact", True)),
                        )
                    )
                    return
                if path == "/v1/batches":
                    batch_obj = GLOBAL_BATCH_QUEUE.submit_batch(
                        tenant_id=str(req.get("tenant_id", tenant_id)),
                        model=str(req.get("model", "gpt-oss-120b")),
                        requests=req.get("requests") or [],
                        sovereign_tier=str(req.get("sovereign_tier", "global")),
                    )
                    self._send_json(batch_obj)
                    return
                if path == "/api/notify-incident":
                    try:
                        notif = dispatch_incident_webhook(
                            webhook_url=str(req.get("webhook_url", "")),
                            incident=req.get("incident") or {"type": "test"},
                            secret=str(req.get("secret", "north-star-webhook-secret")),
                            sovereign_tier=str(req.get("sovereign_tier", "global")),
                            max_retries=int(req.get("max_retries", 1)),
                        )
                        self._send_json(notif)
                    except SovereignWebhookViolationError as exc:
                        self._send_json({"error": "SOVEREIGN_WEBHOOK_VIOLATION", "detail": str(exc)}, status=HTTPStatus.FORBIDDEN)
                    return
                if path == "/api/prefix-route":
                    routed_p = PREFIX_ROUTER.route_prefix(
                        prefix_text=str(req.get("prefix_text", "system: default")),
                        prompt_tokens=int(req.get("prompt_tokens", 8192)),
                        sovereign_tier=str(req.get("sovereign_tier", "global")),
                    )
                    self._send_json(routed_p)
                    return
                if path == "/api/slo-heal":
                    healed = heal_slo_incident(
                        incident_type=str(req.get("incident_type", "p99_tpot_spike")),
                        sovereign_tier=str(req.get("sovereign_tier", "global")),
                        batch_size=int(req.get("batch_size", 4)),
                        write_receipt=bool(req.get("write_receipt", False)),
                    )
                    self._send_json(healed)
                    return
                if path == "/api/kv-tier":
                    kv_plan = plan_kv_tiering(
                        model_params_b=float(req.get("model_params_b", 120.0)),
                        attention=str(req.get("attention", "mla")),
                        context_tokens=int(req.get("context_tokens", 32768)),
                        prefix_hit_rate=float(req.get("prefix_hit_rate", 0.75)),
                        tier=str(req.get("tier", "cpu_dram")),
                    )
                    self._send_json(kv_plan)
                    return
                if path == "/api/pilot-kit":
                    kit = generate_customer_pilot_kit(
                        customer_name=str(req.get("customer_name", "AcmeAI")),
                        monthly_spend_usd=float(req.get("monthly_spend_usd", 120000.0)),
                        sovereign_tier=str(req.get("sovereign_tier", "air_gapped")),
                        preset_key=str(req.get("preset_key", "gpt-oss-120b")),
                        write_disk=bool(req.get("write_disk", False)),
                    )
                    self._send_json(kit)
                    return
                if path == "/api/precision-plan":
                    plan = optimize_serving_plan(
                        model_params_b=float(req.get("model_params_b", 120.0)),
                        batch_size=int(req.get("batch_size", 1)),
                        target_tpot_ms=float(req.get("target_tpot_ms", 15.0)),
                        max_accuracy_delta_pct=float(req.get("max_accuracy_delta_pct", 1.0)),
                    )
                    self._send_json(plan)
                    return
                if path == "/api/fleet-route":
                    routed = FLEET_ROUTER.route_request(
                        sovereign_tier=str(req.get("sovereign_tier", "global")),
                        prefer=str(req.get("prefer", "latency")),
                    )
                    self._send_json(routed)
                    return
                if path == "/api/eval-harness":
                    ev = run_partner_eval(
                        preset_key=str(req.get("preset_key", "kimi-k3-mla")),
                        inject_drift=bool(req.get("inject_drift", False)),
                        write_receipt=bool(req.get("write_receipt", False)),
                    )
                    self._send_json(ev)
                    return
                if path == "/api/signoffs":
                    rec = STATE_STORE.record_specialist_signoff(
                        role=str(req.get("role", "")),
                        signer_name=str(req.get("signer_name", "")),
                        notes=str(req.get("notes", "")),
                    )
                    self._send_json(rec)
                    return
                if path == "/api/shadow-audit":
                    result = run_customer_shadow_audit(
                        customer_name=str(req.get("customer_name", "DesignPartner-Alpha")),
                        records=req.get("records"),
                        preset_key=str(req.get("preset_key", "gpt-oss-120b")),
                        write_receipt=bool(req.get("write_receipt", True)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/bringup-gate":
                    result = evaluate_silicon_bringup_gate(
                        req,
                        write_receipt=bool(req.get("write_receipt", False)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/chaos":
                    result = run_chaos_drill(
                        fault=str(req.get("fault", "sram_card_drop")),
                        write_receipt=bool(req.get("write_receipt", True)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/load-bench":
                    result = run_concurrent_load_benchmark(
                        total_requests=int(req.get("total_requests", 16)),
                        concurrent_workers=int(req.get("concurrent_workers", 4)),
                        write_receipt=bool(req.get("write_receipt", False)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/deploy-pack":
                    result = generate_deploy_pack(
                        namespace=str(req.get("namespace", "inference-north-star")),
                        replicas=int(req.get("replicas", 3)),
                        port=int(req.get("port", 8765)),
                        write_disk=bool(req.get("write_disk", True)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/canary":
                    result = run_canary_rollout(
                        preset_key=str(req.get("preset_key", "kimi-k3-mla")),
                        champion_roofline_pct=float(req.get("champion_roofline_pct", 89.0)),
                        candidate_roofline_pct=float(req.get("candidate_roofline_pct", 97.1)),
                        inject_drift=bool(req.get("inject_drift", False)),
                        write_receipt=bool(req.get("write_receipt", True)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/rack":
                    result = audit_rack_physics(
                        nodes_per_rack=int(req.get("nodes_per_rack", 4)),
                        rack_breaker_kw=float(req.get("rack_breaker_kw", 20.0)),
                        kwh_usd=float(req.get("kwh_usd", 0.10)),
                        ambient_c=float(req.get("ambient_c", 24.0)),
                        stress_ambient_c=float(req.get("stress_ambient_c", 38.0)),
                        write_receipt=bool(req.get("write_receipt", True)),
                    )
                    self._send_json(result)
                    return
                if path == "/api/spv":
                    result = underwrite_spv_facility(
                        nodes=int(req.get("nodes", 32)),
                        ltv=float(req.get("ltv", 0.65)),
                        annual_coupon=float(req.get("annual_coupon", 0.09)),
                        term_months=int(req.get("term_months", 36)),
                        base_api_price_per_1m=float(req.get("base_api_price_per_1m", 0.60)),
                        stress_price_cut_pct=float(req.get("stress_price_cut_pct", 0.50)),
                        write_receipt=bool(req.get("write_receipt", True)),
                    )
                    self._send_json(result)
                    return
                if path == "/v1/chat/completions":
                    resp_body, extra_hdrs = handle_chat_completion(req)
                    if bool(req.get("stream", False)):
                        sse_bytes = format_sse_stream(resp_body)
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                        self.send_header("Content-Length", str(len(sse_bytes)))
                        self.send_header("Cache-Control", "no-cache")
                        for k, v in extra_hdrs.items():
                            self.send_header(k, v)
                        self.end_headers()
                        self.wfile.write(sse_bytes)
                        return
                    self._send_json(resp_body, extra_headers=extra_hdrs)
                    return
                if path == "/api/simulate":
                    result = run_unified_simulation(
                        model_params_b=float(req.get("model_params_b", 120.0)),
                        context_k=int(req.get("context_k", 4)),
                        batch_size=int(req.get("batch_size", 4)),
                        roofline_pct=float(req.get("roofline_pct", 97.0)),
                        failure_mode=req.get("failure_mode"),
                    )
                elif path == "/api/compile":
                    result = compile_and_verify(
                        preset_key=str(req.get("preset_key", "gpt-oss-120b")),
                        batch_size=int(req.get("batch_size", 4)),
                        inject_drift=bool(req.get("inject_drift", False)),
                        write_receipt=bool(req.get("write_receipt", True)),
                    )
                else:
                    result = run_autonomous_replay(
                        ticks=int(req.get("ticks", 24)),
                        model_params_b=float(req.get("model_params_b", 120.0)),
                        api_price_per_1m_usd=float(req.get("api_price_per_1m_usd", 0.60)),
                        write_dossier=bool(req.get("write_dossier", True)),
                    )
                self._send_json(result)
            except TenantBudgetExceededError as exc:
                self._send_json(
                    {"error": "TENANT_BUDGET_EXCEEDED", "detail": str(exc)},
                    status=HTTPStatus.TOO_MANY_REQUESTS,
                )
            except Exception as exc:  # pragma: no cover
                self._send_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
            return
        self._send_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)


def main() -> None:
    host = os.environ.get("NORTH_STAR_HOST", "127.0.0.1")
    port = int(os.environ.get("NORTH_STAR_PORT", "8765"))
    server = ThreadingHTTPServer((host, port), NorthStarHandler)
    print(f"Inference North Star live server running at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
