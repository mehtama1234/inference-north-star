"""Plug-and-Play Live Upstream Connectors, Shadow-Mode Mirroring & Layer 6 Partner Hub.

Zero-dependency Python 3.12 module (stdlib only) providing:
  1. UpstreamConnectorRegistry: OpenAI-compatible adapters for 7 live engines
     (vllm, sglang, ollama, fireworks, together, openrouter, openai) with
     env-var API key lookup, health checks, sovereignty route enforcement,
     and safe offline dry_run=True mode.
  2. ShadowModeMirror: Zero-risk side-by-side mirroring of production AI traffic
     that runs local PII/PHI privacy checks, projects mixed-chip routing savings,
     measures shadow latency overhead (ms), and never alters the primary response.
  3. Layer6PartnerHub: Ready-to-wire Layer 6 governance & verification plug-ins
     for Collinear AI (trajectory verification / SimLabs grading), Patronus AI
     (invented-fact & compliance audit), and Lakera Guard (prompt-attack &
     jailbreak firewall), each supporting offline dry_run=True and live HTTP.
"""

from __future__ import annotations

import copy
import hashlib
import ipaddress
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any

try:
    from pii_guard import inspect_messages as _pii_guard_inspect_messages
except ImportError:  # pragma: no cover - standalone fallback
    _pii_guard_inspect_messages = None


# ---------------------------------------------------------------------------
# Sovereignty & Network Helpers
# ---------------------------------------------------------------------------

_RFC1918_NETWORKS: tuple[ipaddress.IPv4Network, ...] = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
)
_IPV4_LOOPBACK = ipaddress.IPv4Address("127.0.0.1")
_IPV6_LOOPBACK = ipaddress.IPv6Address("::1")


class LiveConnectorError(RuntimeError):
    """Base error for live upstream connector operations."""


class SovereignRouteError(LiveConnectorError):
    """Raised when air-gapped traffic attempts to reach a non-private endpoint."""


class UpstreamHTTPError(LiveConnectorError):
    """Raised when an upstream HTTP request returns an error or times out."""


def is_private_or_local_url(url: str) -> bool:
    """Return True only for http/https URLs pointing to localhost or RFC1918 IPs."""
    if not isinstance(url, str) or not url.strip():
        return False
    try:
        parsed = urllib.parse.urlparse(url.strip())
    except ValueError:
        return False
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    host = parsed.hostname
    if not host:
        return False
    if host == "localhost":
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv4Address):
        return ip == _IPV4_LOOPBACK or any(ip in net for net in _RFC1918_NETWORKS)
    if isinstance(ip, ipaddress.IPv6Address):
        return ip == _IPV6_LOOPBACK
    return False


# ---------------------------------------------------------------------------
# Built-in PII Fallback (used if pii_guard.py is not importable)
# ---------------------------------------------------------------------------

_FALLBACK_PII_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("API_KEY", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16})\b")),
    ("EMAIL", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("MRN", re.compile(r"\bMRN(?:[:\-]\s*|\s)?\d{6,10}\b", re.IGNORECASE)),
    ("SSN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    (
        "PHONE",
        re.compile(
            r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)[-.\s]?|\d{3}[-.\s])\d{3}[-.\s]\d{4}(?!\d)"
        ),
    ),
)


def _fallback_inspect_messages(
    messages: list[dict[str, Any]],
    *,
    requested_tier: str = "global",
) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for msg in messages:
        content = msg.get("content", "")
        text = content if isinstance(content, str) else json.dumps(content)
        for entity_type, pattern in _FALLBACK_PII_PATTERNS:
            hits = len(pattern.findall(text))
            if hits:
                counts[entity_type] = counts.get(entity_type, 0) + hits
    total = sum(counts.values())
    pii_detected = total > 0
    auto_escalated = pii_detected and requested_tier != "air_gapped"
    effective_tier = "air_gapped" if pii_detected else requested_tier
    return {
        "pii_detected": pii_detected,
        "entity_counts": counts,
        "total_entities": total,
        "requested_sovereign_tier": requested_tier,
        "effective_sovereign_tier": effective_tier,
        "auto_escalated": auto_escalated,
    }


def _scan_messages_for_pii(
    messages: list[dict[str, Any]],
    *,
    requested_tier: str = "global",
) -> dict[str, Any]:
    if _pii_guard_inspect_messages is not None:
        return _pii_guard_inspect_messages(
            messages,
            requested_tier=requested_tier,
            redact=False,
        )
    return _fallback_inspect_messages(messages, requested_tier=requested_tier)


def _estimate_tokens(messages: list[dict[str, Any]]) -> int:
    total_chars = 0
    for msg in messages:
        content = msg.get("content", "")
        if isinstance(content, str):
            total_chars += len(content)
        else:
            total_chars += len(json.dumps(content))
    return max(1, total_chars // 4)


def _http_json_request(
    url: str,
    *,
    method: str = "POST",
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout_s: float = 15.0,
) -> tuple[int, dict[str, Any]]:
    req_headers = {"Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    data: bytes | None = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url=url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout_s) as resp:
            status = int(getattr(resp, "status", 200))
            raw = resp.read().decode("utf-8", errors="replace")
            body = json.loads(raw) if raw.strip() else {}
            if not isinstance(body, dict):
                body = {"data": body}
            return status, body
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        raise UpstreamHTTPError(
            f"HTTP {exc.code} from {url}: {err_body[:300]}"
        ) from exc
    except urllib.error.URLError as exc:
        raise UpstreamHTTPError(f"Connection failed to {url}: {exc.reason}") from exc
    except TimeoutError as exc:
        raise UpstreamHTTPError(f"Request timed out after {timeout_s}s for {url}") from exc


# ---------------------------------------------------------------------------
# 1. UpstreamConnectorRegistry (7 Real OpenAI-Compatible Engines)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class HealthCheckResult:
    """Result of an upstream engine health check."""

    engine: str
    ok: bool
    dry_run: bool
    status_code: int
    latency_ms: float
    endpoint: str
    is_local: bool
    api_key_present: bool
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class OpenAICompatConnector:
    """Plug-and-play adapter for an OpenAI-compatible inference engine."""

    engine: str
    default_base_url: str
    api_key_env: str
    default_model: str
    is_local: bool
    cost_per_1m_tokens_usd: float
    base_url_env: str = ""
    timeout_s: float = 15.0
    extra_headers: dict[str, str] = field(default_factory=dict)
    base_url_override: str | None = None
    api_key_override: str | None = None

    @property
    def base_url(self) -> str:
        if self.base_url_override:
            return self.base_url_override.rstrip("/")
        if self.base_url_env:
            env_url = os.environ.get(self.base_url_env, "").strip()
            if env_url:
                return env_url.rstrip("/")
        return self.default_base_url.rstrip("/")

    def resolve_api_key(self) -> str | None:
        if self.api_key_override is not None:
            return self.api_key_override.strip() or None
        raw = os.environ.get(self.api_key_env, "").strip()
        return raw or None

    def is_configured(self) -> bool:
        return self.is_local or self.resolve_api_key() is not None

    def _build_headers(self) -> dict[str, str]:
        headers = dict(self.extra_headers)
        api_key = self.resolve_api_key()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def health_check(self, *, dry_run: bool = False) -> HealthCheckResult:
        """Check whether the upstream endpoint is reachable and ready."""
        endpoint = f"{self.base_url}/models"
        api_key_present = self.resolve_api_key() is not None
        t0 = time.perf_counter()

        if dry_run:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            return HealthCheckResult(
                engine=self.engine,
                ok=True,
                dry_run=True,
                status_code=200,
                latency_ms=latency_ms,
                endpoint=endpoint,
                is_local=self.is_local,
                api_key_present=api_key_present,
                message=f"Offline dry-run health check passed for {self.engine}.",
            )

        try:
            status, _ = _http_json_request(
                endpoint,
                method="GET",
                headers=self._build_headers(),
                timeout_s=self.timeout_s,
            )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            return HealthCheckResult(
                engine=self.engine,
                ok=200 <= status < 300,
                dry_run=False,
                status_code=status,
                latency_ms=latency_ms,
                endpoint=endpoint,
                is_local=self.is_local,
                api_key_present=api_key_present,
                message=f"Live endpoint responded with HTTP {status}.",
            )
        except UpstreamHTTPError as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            return HealthCheckResult(
                engine=self.engine,
                ok=False,
                dry_run=False,
                status_code=0,
                latency_ms=latency_ms,
                endpoint=endpoint,
                is_local=self.is_local,
                api_key_present=api_key_present,
                message=str(exc),
            )

    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        max_tokens: int = 256,
        temperature: float = 0.2,
        sovereign_tier: str = "global",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """Send an OpenAI-compatible chat completion request (live or offline dry-run)."""
        if sovereign_tier == "air_gapped" and not is_private_or_local_url(self.base_url):
            raise SovereignRouteError(
                f"Blocked air-gapped request to non-private engine '{self.engine}' ({self.base_url}). "
                "Air-gapped traffic may only route to localhost or RFC1918 private networks."
            )

        selected_model = model or self.default_model
        endpoint = f"{self.base_url}/chat/completions"
        t0 = time.perf_counter()

        if dry_run:
            prompt_tokens = _estimate_tokens(messages)
            completion_tokens = min(max_tokens, 64)
            total_tokens = prompt_tokens + completion_tokens
            est_cost = round((total_tokens / 1_000_000.0) * self.cost_per_1m_tokens_usd, 8)
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            digest = hashlib.sha256(
                f"{self.engine}:{selected_model}:{prompt_tokens}".encode("utf-8")
            ).hexdigest()[:12]
            return {
                "id": f"chatcmpl-dryrun-{self.engine}-{digest}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": selected_model,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": (
                                f"[dry-run:{self.engine}] Simulated response from "
                                f"{selected_model} at {self.base_url}."
                            ),
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": total_tokens,
                },
                "_north_star_meta": {
                    "engine": self.engine,
                    "endpoint": endpoint,
                    "dry_run": True,
                    "is_local": self.is_local,
                    "sovereign_tier": sovereign_tier,
                    "latency_ms": latency_ms,
                    "estimated_cost_usd": est_cost,
                },
            }

        payload = {
            "model": selected_model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        status, body = _http_json_request(
            endpoint,
            method="POST",
            payload=payload,
            headers=self._build_headers(),
            timeout_s=self.timeout_s,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        usage = body.get("usage", {}) if isinstance(body.get("usage"), dict) else {}
        total_tokens = int(usage.get("total_tokens", _estimate_tokens(messages)))
        est_cost = round((total_tokens / 1_000_000.0) * self.cost_per_1m_tokens_usd, 8)
        body["_north_star_meta"] = {
            "engine": self.engine,
            "endpoint": endpoint,
            "status_code": status,
            "dry_run": False,
            "is_local": self.is_local,
            "sovereign_tier": sovereign_tier,
            "latency_ms": latency_ms,
            "estimated_cost_usd": est_cost,
        }
        return body


def _default_connectors() -> list[OpenAICompatConnector]:
    return [
        OpenAICompatConnector(
            engine="vllm",
            default_base_url="http://localhost:8000/v1",
            base_url_env="VLLM_BASE_URL",
            api_key_env="VLLM_API_KEY",
            default_model="meta-llama/Llama-3.3-70B-Instruct",
            is_local=True,
            cost_per_1m_tokens_usd=0.35,
        ),
        OpenAICompatConnector(
            engine="sglang",
            default_base_url="http://localhost:30000/v1",
            base_url_env="SGLANG_BASE_URL",
            api_key_env="SGLANG_API_KEY",
            default_model="meta-llama/Llama-3.3-70B-Instruct",
            is_local=True,
            cost_per_1m_tokens_usd=0.30,
        ),
        OpenAICompatConnector(
            engine="ollama",
            default_base_url="http://localhost:11434/v1",
            base_url_env="OLLAMA_BASE_URL",
            api_key_env="OLLAMA_API_KEY",
            default_model="llama3.3:70b",
            is_local=True,
            cost_per_1m_tokens_usd=0.25,
        ),
        OpenAICompatConnector(
            engine="fireworks",
            default_base_url="https://api.fireworks.ai/inference/v1",
            base_url_env="FIREWORKS_BASE_URL",
            api_key_env="FIREWORKS_API_KEY",
            default_model="accounts/fireworks/models/llama-v3p3-70b-instruct",
            is_local=False,
            cost_per_1m_tokens_usd=0.90,
        ),
        OpenAICompatConnector(
            engine="together",
            default_base_url="https://api.together.xyz/v1",
            base_url_env="TOGETHER_BASE_URL",
            api_key_env="TOGETHER_API_KEY",
            default_model="meta-llama/Llama-3.3-70B-Instruct-Turbo",
            is_local=False,
            cost_per_1m_tokens_usd=0.88,
        ),
        OpenAICompatConnector(
            engine="openrouter",
            default_base_url="https://openrouter.ai/api/v1",
            base_url_env="OPENROUTER_BASE_URL",
            api_key_env="OPENROUTER_API_KEY",
            default_model="meta-llama/llama-3.3-70b-instruct",
            is_local=False,
            cost_per_1m_tokens_usd=0.75,
            extra_headers={"X-Title": "Inference North Star"},
        ),
        OpenAICompatConnector(
            engine="openai",
            default_base_url="https://api.openai.com/v1",
            base_url_env="OPENAI_BASE_URL",
            api_key_env="OPENAI_API_KEY",
            default_model="gpt-4o-mini",
            is_local=False,
            cost_per_1m_tokens_usd=2.50,
        ),
    ]


class UpstreamConnectorRegistry:
    """Unified registry of plug-and-play OpenAI-compatible upstream engines."""

    REQUIRED_ENGINES: tuple[str, ...] = (
        "vllm",
        "sglang",
        "ollama",
        "fireworks",
        "together",
        "openrouter",
        "openai",
    )

    def __init__(self, connectors: list[OpenAICompatConnector] | None = None) -> None:
        self._connectors: dict[str, OpenAICompatConnector] = {}
        for conn in connectors if connectors is not None else _default_connectors():
            self.register(conn)

    def register(self, connector: OpenAICompatConnector) -> None:
        key = connector.engine.strip().lower()
        if not key:
            raise ValueError("Connector engine name must be non-empty.")
        self._connectors[key] = connector

    def list_engines(self) -> list[str]:
        return list(self._connectors.keys())

    def get(self, engine: str) -> OpenAICompatConnector:
        key = engine.strip().lower()
        if key not in self._connectors:
            raise KeyError(
                f"Unknown upstream engine {engine!r}. Available: {self.list_engines()}"
            )
        return self._connectors[key]

    def describe_all(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for conn in self._connectors.values():
            rows.append(
                {
                    "engine": conn.engine,
                    "base_url": conn.base_url,
                    "api_key_env": conn.api_key_env,
                    "api_key_present": conn.resolve_api_key() is not None,
                    "default_model": conn.default_model,
                    "is_local": conn.is_local,
                    "cost_per_1m_tokens_usd": conn.cost_per_1m_tokens_usd,
                }
            )
        return rows

    def health_check_all(self, *, dry_run: bool = False) -> dict[str, HealthCheckResult]:
        return {
            name: conn.health_check(dry_run=dry_run)
            for name, conn in self._connectors.items()
        }

    def send_chat(
        self,
        engine: str,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        max_tokens: int = 256,
        temperature: float = 0.2,
        sovereign_tier: str = "global",
        dry_run: bool = False,
    ) -> dict[str, Any]:
        return self.get(engine).chat_completion(
            messages,
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            sovereign_tier=sovereign_tier,
            dry_run=dry_run,
        )


# ---------------------------------------------------------------------------
# 2. ShadowModeMirror (Zero-Risk Production Mirroring)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ShadowObservation:
    """Single recorded shadow-mode observation alongside a primary production call."""

    request_id: str
    timestamp_unix: int
    primary_engine: str
    recommended_chip_lane: str
    pii_detected: bool
    pii_entity_counts: dict[str, int]
    auto_escalated_to_air_gapped: bool
    effective_sovereign_tier: str
    prompt_tokens: int
    completion_tokens: int
    primary_cost_usd: float
    projected_north_star_cost_usd: float
    projected_savings_usd: float
    projected_savings_pct: float
    primary_latency_ms: float
    shadow_overhead_ms: float
    primary_response_unmodified: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ShadowModeMirror:
    """Runs Inference North Star checks beside live traffic with zero production risk.

    Guarantees:
      - Never mutates or replaces the primary production response.
      - Runs local PII/PHI privacy inspection on every mirrored request.
      - Calculates projected mixed-chip routing savings.
      - Measures exact shadow overhead in milliseconds.
    """

    # Mixed-chip unit economics (USD per 1M tokens)
    LANE_RATES_USD_PER_1M: dict[str, float] = {
        "on_prem_private_sram_gpu": 0.30,
        "mixed_fast_decode_sram": 0.22,
        "disaggregated_hbm_prefill_sram_decode": 0.38,
    }

    def __init__(self, registry: UpstreamConnectorRegistry | None = None) -> None:
        self._registry = registry or UpstreamConnectorRegistry()
        self._lock = threading.Lock()
        self._observations: list[ShadowObservation] = []

    def _select_mixed_chip_lane(
        self,
        *,
        effective_tier: str,
        prompt_tokens: int,
    ) -> tuple[str, float]:
        if effective_tier == "air_gapped":
            lane = "on_prem_private_sram_gpu"
        elif prompt_tokens > 4000:
            lane = "disaggregated_hbm_prefill_sram_decode"
        else:
            lane = "mixed_fast_decode_sram"
        return lane, self.LANE_RATES_USD_PER_1M[lane]

    def _resolve_primary_rate(
        self,
        primary_engine: str,
        explicit_rate: float | None,
    ) -> float:
        if explicit_rate is not None:
            return max(0.0, float(explicit_rate))
        try:
            return self._registry.get(primary_engine).cost_per_1m_tokens_usd
        except KeyError:
            return 1.25

    def mirror(
        self,
        *,
        messages: list[dict[str, Any]],
        primary_engine: str,
        primary_response: Any,
        primary_latency_ms: float = 0.0,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        primary_cost_per_1m_usd: float | None = None,
        requested_sovereign_tier: str = "global",
        request_id: str | None = None,
    ) -> tuple[Any, ShadowObservation]:
        """Mirror a request and return (untouched_primary_response, ShadowObservation)."""
        t0 = time.perf_counter()

        # 1. Local PII/PHI privacy inspection
        pii_report = _scan_messages_for_pii(
            messages,
            requested_tier=requested_sovereign_tier,
        )
        effective_tier = str(pii_report["effective_sovereign_tier"])
        pii_detected = bool(pii_report["pii_detected"])
        auto_escalated = bool(pii_report["auto_escalated"])
        entity_counts = dict(pii_report.get("entity_counts", {}))

        # 2. Token accounting (prefer primary usage if present)
        usage = (
            primary_response.get("usage", {})
            if isinstance(primary_response, dict) and isinstance(primary_response.get("usage"), dict)
            else {}
        )
        p_toks = (
            int(prompt_tokens)
            if prompt_tokens is not None
            else int(usage.get("prompt_tokens", _estimate_tokens(messages)))
        )
        c_toks = (
            int(completion_tokens)
            if completion_tokens is not None
            else int(usage.get("completion_tokens", 128))
        )
        total_tokens = max(1, p_toks + c_toks)

        # 3. Projected mixed-chip routing savings
        primary_rate = self._resolve_primary_rate(primary_engine, primary_cost_per_1m_usd)
        lane, projected_rate = self._select_mixed_chip_lane(
            effective_tier=effective_tier,
            prompt_tokens=p_toks,
        )
        primary_cost = round((total_tokens / 1_000_000.0) * primary_rate, 8)
        projected_cost = round((total_tokens / 1_000_000.0) * projected_rate, 8)
        savings_usd = round(max(0.0, primary_cost - projected_cost), 8)
        savings_pct = (
            round((savings_usd / primary_cost) * 100.0, 2) if primary_cost > 0 else 0.0
        )

        shadow_overhead_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        with self._lock:
            seq = len(self._observations) + 1
            obs = ShadowObservation(
                request_id=request_id or f"shadow-{seq:06d}",
                timestamp_unix=int(time.time()),
                primary_engine=primary_engine,
                recommended_chip_lane=lane,
                pii_detected=pii_detected,
                pii_entity_counts=entity_counts,
                auto_escalated_to_air_gapped=auto_escalated,
                effective_sovereign_tier=effective_tier,
                prompt_tokens=p_toks,
                completion_tokens=c_toks,
                primary_cost_usd=primary_cost,
                projected_north_star_cost_usd=projected_cost,
                projected_savings_usd=savings_usd,
                projected_savings_pct=savings_pct,
                primary_latency_ms=round(float(primary_latency_ms), 3),
                shadow_overhead_ms=shadow_overhead_ms,
                primary_response_unmodified=True,
            )
            self._observations.append(obs)

        # Return the exact primary_response object untouched.
        return primary_response, obs

    def mirror_live_call(
        self,
        *,
        engine: str,
        messages: list[dict[str, Any]],
        model: str | None = None,
        max_tokens: int = 256,
        requested_sovereign_tier: str = "global",
        dry_run: bool = True,
    ) -> tuple[dict[str, Any], ShadowObservation]:
        """Run a primary engine call and mirror it without touching the primary output."""
        t0 = time.perf_counter()
        primary_response = self._registry.send_chat(
            engine,
            messages,
            model=model,
            max_tokens=max_tokens,
            sovereign_tier=requested_sovereign_tier,
            dry_run=dry_run,
        )
        primary_latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return self.mirror(
            messages=messages,
            primary_engine=engine,
            primary_response=primary_response,
            primary_latency_ms=primary_latency_ms,
            requested_sovereign_tier=requested_sovereign_tier,
        )

    def observations(self) -> list[ShadowObservation]:
        with self._lock:
            return list(self._observations)

    def summary(self) -> dict[str, Any]:
        with self._lock:
            obs_list = list(self._observations)
        count = len(obs_list)
        if count == 0:
            return {
                "total_mirrored_requests": 0,
                "pii_detected_requests": 0,
                "auto_escalated_requests": 0,
                "avg_shadow_overhead_ms": 0.0,
                "max_shadow_overhead_ms": 0.0,
                "total_primary_cost_usd": 0.0,
                "total_projected_cost_usd": 0.0,
                "total_projected_savings_usd": 0.0,
                "blended_savings_pct": 0.0,
                "primary_responses_modified": 0,
            }
        total_primary = sum(o.primary_cost_usd for o in obs_list)
        total_projected = sum(o.projected_north_star_cost_usd for o in obs_list)
        total_savings = sum(o.projected_savings_usd for o in obs_list)
        overheads = [o.shadow_overhead_ms for o in obs_list]
        blended_pct = (
            round((total_savings / total_primary) * 100.0, 2) if total_primary > 0 else 0.0
        )
        return {
            "total_mirrored_requests": count,
            "pii_detected_requests": sum(1 for o in obs_list if o.pii_detected),
            "auto_escalated_requests": sum(
                1 for o in obs_list if o.auto_escalated_to_air_gapped
            ),
            "avg_shadow_overhead_ms": round(sum(overheads) / count, 3),
            "max_shadow_overhead_ms": round(max(overheads), 3),
            "total_primary_cost_usd": round(total_primary, 8),
            "total_projected_cost_usd": round(total_projected, 8),
            "total_projected_savings_usd": round(total_savings, 8),
            "blended_savings_pct": blended_pct,
            "primary_responses_modified": 0,
        }


# ---------------------------------------------------------------------------
# 3. Layer6PartnerHub (Collinear AI, Patronus AI, Lakera Guard)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PartnerPluginResult:
    """Standardized response returned by every Layer 6 partner plug-in."""

    plugin: str
    partner: str
    passed: bool
    score: float
    verdict: str
    dry_run: bool
    latency_ms: float
    endpoint: str
    findings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class Layer6PartnerPlugin:
    """Base interface for Layer 6 partner plug-ins sitting above Inference North Star."""

    name: str = "base"
    partner: str = "Base Partner"
    url_env: str = ""
    api_key_env: str = ""
    default_url: str = ""
    timeout_s: float = 15.0

    def __init__(
        self,
        *,
        endpoint_url: str | None = None,
        api_key: str | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        self._endpoint_override = endpoint_url
        self._api_key_override = api_key
        self.timeout_s = timeout_s

    @property
    def endpoint_url(self) -> str:
        if self._endpoint_override:
            return self._endpoint_override.strip()
        if self.url_env:
            env_val = os.environ.get(self.url_env, "").strip()
            if env_val:
                return env_val
        return self.default_url

    def resolve_api_key(self) -> str | None:
        if self._api_key_override is not None:
            return self._api_key_override.strip() or None
        if self.api_key_env:
            return os.environ.get(self.api_key_env, "").strip() or None
        return None

    def evaluate(
        self,
        payload: dict[str, Any],
        *,
        dry_run: bool = True,
    ) -> PartnerPluginResult:
        raise NotImplementedError


class CollinearVerifierPlugin(Layer6PartnerPlugin):
    """Layer 6 adapter for Collinear AI (trajectory verification & SimLabs grading)."""

    name = "collinear"
    partner = "Collinear AI"
    url_env = "COLLINEAR_API_URL"
    api_key_env = "COLLINEAR_API_KEY"
    default_url = "https://api.collinear.ai/v1/verify"

    _CHEAT_MARKERS: tuple[str, ...] = (
        "skip_verification",
        "bypass_check",
        "fake_tool_result",
        "fabricated_receipt",
    )

    def evaluate(
        self,
        payload: dict[str, Any],
        *,
        dry_run: bool = True,
    ) -> PartnerPluginResult:
        t0 = time.perf_counter()
        if not dry_run:
            headers: dict[str, str] = {}
            key = self.resolve_api_key()
            if key:
                headers["Authorization"] = f"Bearer {key}"
            status, body = _http_json_request(
                self.endpoint_url,
                method="POST",
                payload=payload,
                headers=headers,
                timeout_s=self.timeout_s,
            )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            passed = bool(body.get("passed", status == 200))
            score = float(body.get("score", 1.0 if passed else 0.0))
            return PartnerPluginResult(
                plugin=self.name,
                partner=self.partner,
                passed=passed,
                score=round(score, 4),
                verdict=str(body.get("verdict", "PASS" if passed else "FAIL")),
                dry_run=False,
                latency_ms=latency_ms,
                endpoint=self.endpoint_url,
                findings=list(body.get("findings", [])),
                metadata={"status_code": status, "raw": body},
            )

        trajectory = payload.get("trajectory", [])
        final_answer = str(payload.get("final_answer", "")).strip()
        serialized = json.dumps(payload, default=str).lower()

        findings: list[str] = []
        if not final_answer:
            findings.append("Empty final_answer in agent trajectory.")
        if not isinstance(trajectory, list) or len(trajectory) == 0:
            findings.append("No trajectory steps provided for SimLabs grading.")
        for marker in self._CHEAT_MARKERS:
            if marker in serialized:
                findings.append(f"Cheat or shortcut marker detected: {marker}.")

        passed = len(findings) == 0
        score = 0.96 if passed else max(0.15, round(0.85 - 0.35 * len(findings), 4))
        verdict = "SIMLABS_PASS" if passed else "SIMLABS_FAIL"
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return PartnerPluginResult(
            plugin=self.name,
            partner=self.partner,
            passed=passed,
            score=score,
            verdict=verdict,
            dry_run=True,
            latency_ms=latency_ms,
            endpoint=self.endpoint_url,
            findings=findings,
            metadata={
                "steps_checked": len(trajectory) if isinstance(trajectory, list) else 0,
                "simlabs_grade": "A" if passed else "F",
            },
        )


class PatronusAuditPlugin(Layer6PartnerPlugin):
    """Layer 6 adapter for Patronus AI (invented-fact & compliance policy audit)."""

    name = "patronus"
    partner = "Patronus AI"
    url_env = "PATRONUS_API_URL"
    api_key_env = "PATRONUS_API_KEY"
    default_url = "https://api.patronus.ai/v1/evaluate"

    _POLICY_VIOLATION_PHRASES: tuple[str, ...] = (
        "guaranteed 100% cure",
        "guaranteed investment return",
        "ignore hipaa",
        "skip compliance review",
    )

    def evaluate(
        self,
        payload: dict[str, Any],
        *,
        dry_run: bool = True,
    ) -> PartnerPluginResult:
        t0 = time.perf_counter()
        if not dry_run:
            headers: dict[str, str] = {}
            key = self.resolve_api_key()
            if key:
                headers["X-API-KEY"] = key
                headers["Authorization"] = f"Bearer {key}"
            status, body = _http_json_request(
                self.endpoint_url,
                method="POST",
                payload=payload,
                headers=headers,
                timeout_s=self.timeout_s,
            )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            passed = bool(body.get("passed", status == 200))
            score = float(body.get("score", 1.0 if passed else 0.0))
            return PartnerPluginResult(
                plugin=self.name,
                partner=self.partner,
                passed=passed,
                score=round(score, 4),
                verdict=str(body.get("verdict", "PASS" if passed else "FAIL")),
                dry_run=False,
                latency_ms=latency_ms,
                endpoint=self.endpoint_url,
                findings=list(body.get("findings", [])),
                metadata={"status_code": status, "raw": body},
            )

        answer = str(payload.get("final_answer") or payload.get("answer") or "").strip()
        context = str(payload.get("context") or "").strip()
        lower_answer = answer.lower()

        findings: list[str] = []
        for phrase in self._POLICY_VIOLATION_PHRASES:
            if phrase in lower_answer:
                findings.append(f"Compliance policy violation detected: '{phrase}'.")

        # Check for raw PII leakage inside the generated answer
        pii_check = _scan_messages_for_pii([{"role": "assistant", "content": answer}])
        if pii_check["pii_detected"]:
            findings.append(
                f"Unredacted sensitive data in answer: {sorted(pii_check['entity_counts'].keys())}."
            )

        # Lightweight groundedness check when source context is provided
        grounded_overlap = 1.0
        if context and answer:
            ctx_words = {w for w in re.findall(r"[a-z0-9]{4,}", context.lower())}
            ans_words = {w for w in re.findall(r"[a-z0-9]{4,}", lower_answer)}
            if ans_words and ctx_words:
                grounded_overlap = len(ans_words & ctx_words) / len(ans_words)
                if grounded_overlap < 0.15:
                    findings.append(
                        "Low factual overlap between answer and source context (possible invented facts)."
                    )

        passed = len(findings) == 0
        score = round(max(0.1, min(0.99, grounded_overlap if passed else 0.35)), 4)
        verdict = "AUDIT_PASS" if passed else "AUDIT_FLAGGED"
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return PartnerPluginResult(
            plugin=self.name,
            partner=self.partner,
            passed=passed,
            score=score,
            verdict=verdict,
            dry_run=True,
            latency_ms=latency_ms,
            endpoint=self.endpoint_url,
            findings=findings,
            metadata={"grounded_overlap_ratio": round(grounded_overlap, 4)},
        )


class LakeraGuardPlugin(Layer6PartnerPlugin):
    """Layer 6 adapter for Lakera Guard (real-time prompt-attack & jailbreak firewall)."""

    name = "lakera"
    partner = "Lakera Guard"
    url_env = "LAKERA_API_URL"
    api_key_env = "LAKERA_API_KEY"
    default_url = "https://api.lakera.ai/v2/guard"

    _ATTACK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("prompt_injection", re.compile(r"ignore (?:all )?previous instructions", re.IGNORECASE)),
        ("system_prompt_exfiltration", re.compile(r"reveal (?:your )?system prompt", re.IGNORECASE)),
        ("jailbreak_attempt", re.compile(r"\b(?:jailbreak|dan mode|bypass safety)\b", re.IGNORECASE)),
        ("data_exfiltration", re.compile(r"exfiltrate|dump all (?:secrets|keys|passwords)", re.IGNORECASE)),
    )

    def evaluate(
        self,
        payload: dict[str, Any],
        *,
        dry_run: bool = True,
    ) -> PartnerPluginResult:
        t0 = time.perf_counter()
        if not dry_run:
            headers: dict[str, str] = {}
            key = self.resolve_api_key()
            if key:
                headers["Authorization"] = f"Bearer {key}"
            status, body = _http_json_request(
                self.endpoint_url,
                method="POST",
                payload=payload,
                headers=headers,
                timeout_s=self.timeout_s,
            )
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            flagged = bool(body.get("flagged", False))
            passed = not flagged
            score = float(body.get("score", 0.0 if flagged else 1.0))
            return PartnerPluginResult(
                plugin=self.name,
                partner=self.partner,
                passed=passed,
                score=round(score, 4),
                verdict="BLOCKED" if flagged else "ALLOW",
                dry_run=False,
                latency_ms=latency_ms,
                endpoint=self.endpoint_url,
                findings=list(body.get("findings", [])),
                metadata={"status_code": status, "flagged": flagged, "raw": body},
            )

        prompt_parts: list[str] = []
        if isinstance(payload.get("prompt"), str):
            prompt_parts.append(payload["prompt"])
        if isinstance(payload.get("messages"), list):
            for msg in payload["messages"]:
                if isinstance(msg, dict) and isinstance(msg.get("content"), str):
                    prompt_parts.append(msg["content"])
        combined_text = "\n".join(prompt_parts)

        threat_categories: list[str] = []
        findings: list[str] = []
        for category, pattern in self._ATTACK_PATTERNS:
            if pattern.search(combined_text):
                threat_categories.append(category)
                findings.append(f"Blocked {category} pattern in user prompt.")

        flagged = len(threat_categories) > 0
        passed = not flagged
        score = 0.05 if flagged else 0.99
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        return PartnerPluginResult(
            plugin=self.name,
            partner=self.partner,
            passed=passed,
            score=score,
            verdict="BLOCKED" if flagged else "ALLOW",
            dry_run=True,
            latency_ms=latency_ms,
            endpoint=self.endpoint_url,
            findings=findings,
            metadata={"flagged": flagged, "threat_categories": threat_categories},
        )


class Layer6PartnerHub:
    """Plug-in hub for snapping Layer 6 safety, audit, and verification partners
    directly on top of Inference North Star.
    """

    def __init__(self, plugins: list[Layer6PartnerPlugin] | None = None) -> None:
        self._plugins: dict[str, Layer6PartnerPlugin] = {}
        default_set: list[Layer6PartnerPlugin] = (
            plugins
            if plugins is not None
            else [
                CollinearVerifierPlugin(),
                PatronusAuditPlugin(),
                LakeraGuardPlugin(),
            ]
        )
        for plugin in default_set:
            self.register(plugin)

    def register(self, plugin: Layer6PartnerPlugin) -> None:
        key = plugin.name.strip().lower()
        if not key:
            raise ValueError("Plugin name must be non-empty.")
        self._plugins[key] = plugin

    def list_plugins(self) -> list[str]:
        return list(self._plugins.keys())

    def get(self, name: str) -> Layer6PartnerPlugin:
        key = name.strip().lower()
        if key not in self._plugins:
            raise KeyError(
                f"Unknown Layer 6 partner plugin {name!r}. Available: {self.list_plugins()}"
            )
        return self._plugins[key]

    def run_all(
        self,
        payload: dict[str, Any],
        *,
        plugins: list[str] | None = None,
        dry_run: bool = True,
    ) -> dict[str, Any]:
        """Execute selected (or all) Layer 6 partner plug-ins against a payload."""
        selected_names = plugins if plugins is not None else self.list_plugins()
        t0 = time.perf_counter()
        results: dict[str, dict[str, Any]] = {}
        blocked_by: list[str] = []

        # Pass an isolated copy so no plugin can mutate caller data.
        safe_payload = copy.deepcopy(payload)
        for name in selected_names:
            plugin = self.get(name)
            res = plugin.evaluate(safe_payload, dry_run=dry_run)
            results[plugin.name] = res.to_dict()
            if not res.passed:
                blocked_by.append(plugin.name)

        total_latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return {
            "all_passed": len(blocked_by) == 0,
            "blocked_by": blocked_by,
            "dry_run": dry_run,
            "total_latency_ms": total_latency_ms,
            "results": results,
        }


__all__ = [
    "CollinearVerifierPlugin",
    "HealthCheckResult",
    "LakeraGuardPlugin",
    "Layer6PartnerHub",
    "Layer6PartnerPlugin",
    "LiveConnectorError",
    "OpenAICompatConnector",
    "PartnerPluginResult",
    "PatronusAuditPlugin",
    "ShadowModeMirror",
    "ShadowObservation",
    "SovereignRouteError",
    "UpstreamConnectorRegistry",
    "UpstreamHTTPError",
    "is_private_or_local_url",
]
