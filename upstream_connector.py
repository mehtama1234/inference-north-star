"""Zero-dependency Python 3.12 live upstream LLM connector & circuit breaker.

Provides live HTTP forwarding to OpenAI-compatible inference servers
(vLLM, SGLang, TensorRT-LLM, or cloud OpenAI endpoints) using only the
Python standard library (`urllib.request`, `ipaddress`, `threading`).

Key guarantees:
  - Hard sovereignty invariant: `air_gapped` traffic can NEVER leave
    localhost / loopback (`127.0.0.1`, `::1`) or RFC1918 private networks
    (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`). Violations raise
    `SovereignRouteViolationError` before any socket or HTTP call occurs.
  - Per-target circuit breaker: opens after `failure_threshold` consecutive
    failures (default 3) for `cooldown_s` seconds (default 30.0), with
    half-open probe recovery after cooldown expiry.
  - EWMA latency tracking: maintains an exponentially weighted moving
    average (`ewma_latency_ms`) per upstream target.
"""

from __future__ import annotations

import ipaddress
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Literal

SiliconClass = Literal["h100_gpu", "corsair_sram", "etched_asic", "cloud_api"]

VALID_SILICON_CLASSES: frozenset[str] = frozenset(
    {"h100_gpu", "corsair_sram", "etched_asic", "cloud_api"}
)

_RFC1918_NETWORKS: tuple[ipaddress.IPv4Network, ...] = (
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16"),
)
_IPV4_LOOPBACK = ipaddress.IPv4Address("127.0.0.1")
_IPV6_LOOPBACK = ipaddress.IPv6Address("::1")


class UpstreamConnectorError(RuntimeError):
    """Base exception for upstream connector failures."""


class SovereignRouteViolationError(UpstreamConnectorError):
    """Raised when `air_gapped` traffic attempts to route to a non-private URL."""


class CircuitOpenError(UpstreamConnectorError):
    """Raised when an upstream target's circuit breaker is open."""


class UpstreamRequestError(UpstreamConnectorError):
    """Raised when a live HTTP request to an upstream target fails."""


@dataclass(frozen=True)
class UpstreamTarget:
    """Configuration for a single OpenAI-compatible inference upstream."""

    name: str
    base_url: str
    silicon_class: SiliconClass
    is_on_prem: bool
    timeout_s: float = 10.0
    api_key: str | None = None

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("UpstreamTarget.name must be a non-empty string.")
        if not self.base_url or not self.base_url.strip():
            raise ValueError("UpstreamTarget.base_url must be a non-empty string.")
        if self.silicon_class not in VALID_SILICON_CLASSES:
            raise ValueError(
                f"Invalid silicon_class {self.silicon_class!r}; "
                f"expected one of {sorted(VALID_SILICON_CLASSES)}."
            )
        if self.timeout_s <= 0:
            raise ValueError("UpstreamTarget.timeout_s must be positive.")


def is_private_or_local_url(url: str) -> bool:
    """Return True iff `url` uses http/https and points strictly to localhost,
    `127.0.0.1`, `::1`, or an RFC1918 private IPv4 address (`10.*`,
    `172.16-31.*`, `192.168.*`).
    """
    if not isinstance(url, str) or not url.strip():
        return False

    try:
        parsed = urllib.parse.urlparse(url.strip())
    except ValueError:
        return False

    if parsed.scheme.lower() not in ("http", "https"):
        return False

    hostname = parsed.hostname
    if not hostname:
        return False

    if hostname == "localhost":
        return True

    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        # Non-IP public/private DNS hostnames other than `localhost` are rejected.
        return False

    if isinstance(ip, ipaddress.IPv4Address):
        if ip == _IPV4_LOOPBACK:
            return True
        return any(ip in net for net in _RFC1918_NETWORKS)

    if isinstance(ip, ipaddress.IPv6Address):
        return ip == _IPV6_LOOPBACK

    return False


@dataclass
class TargetCircuitState:
    """Mutable circuit-breaker and latency telemetry for a single target."""

    consecutive_failures: int = 0
    total_requests: int = 0
    total_failures: int = 0
    opened_at: float | None = None
    ewma_latency_ms: float | None = None
    last_error: str | None = None


class UpstreamPool:
    """Thread-safe pool of upstream targets with per-target circuit breakers
    and EWMA latency tracking.
    """

    def __init__(
        self,
        targets: Iterable[UpstreamTarget] = (),
        *,
        failure_threshold: int = 3,
        cooldown_s: float = 30.0,
        ewma_alpha: float = 0.25,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if failure_threshold < 1:
            raise ValueError("failure_threshold must be >= 1.")
        if cooldown_s <= 0:
            raise ValueError("cooldown_s must be > 0.")
        if not (0.0 < ewma_alpha <= 1.0):
            raise ValueError("ewma_alpha must be in (0.0, 1.0].")

        self.failure_threshold = failure_threshold
        self.cooldown_s = cooldown_s
        self.ewma_alpha = ewma_alpha
        self._clock = clock
        self._lock = threading.Lock()
        self._targets: dict[str, UpstreamTarget] = {}
        self._states: dict[str, TargetCircuitState] = {}

        for target in targets:
            self.register(target)

    def register(self, target: UpstreamTarget) -> None:
        """Register (or update) an upstream target in the pool."""
        with self._lock:
            self._targets[target.name] = target
            self._states.setdefault(target.name, TargetCircuitState())

    def ensure_registered(self, target: UpstreamTarget) -> None:
        """Register `target` if not already tracked by name."""
        with self._lock:
            if target.name not in self._targets:
                self._targets[target.name] = target
                self._states[target.name] = TargetCircuitState()

    def get_target(self, name: str) -> UpstreamTarget:
        """Return a registered target by name."""
        with self._lock:
            if name not in self._targets:
                raise KeyError(f"Unknown upstream target: {name!r}")
            return self._targets[name]

    def get_state(self, name: str) -> TargetCircuitState:
        """Return a copy of the circuit state for `name`."""
        with self._lock:
            if name not in self._states:
                raise KeyError(f"Unknown upstream target: {name!r}")
            st = self._states[name]
            return TargetCircuitState(
                consecutive_failures=st.consecutive_failures,
                total_requests=st.total_requests,
                total_failures=st.total_failures,
                opened_at=st.opened_at,
                ewma_latency_ms=st.ewma_latency_ms,
                last_error=st.last_error,
            )

    def is_circuit_open(self, name: str) -> bool:
        """Return True if the target's circuit is currently open (blocking traffic).

        Once `cooldown_s` has elapsed since `opened_at`, returns False so a
        half-open probe request can test recovery.
        """
        with self._lock:
            st = self._states.get(name)
            if st is None or st.opened_at is None:
                return False
            elapsed = self._clock() - st.opened_at
            return elapsed < self.cooldown_s

    def circuit_status(self, name: str) -> Literal["closed", "open", "half_open"]:
        """Return the current circuit breaker state label for `name`."""
        with self._lock:
            st = self._states.get(name)
            if st is None or st.opened_at is None:
                return "closed"
            if (self._clock() - st.opened_at) < self.cooldown_s:
                return "open"
            return "half_open"

    def status(self) -> list[dict[str, Any]]:
        """Return a JSON-serializable status snapshot of all registered upstream targets."""
        with self._lock:
            now = self._clock()
            rows: list[dict[str, Any]] = []
            for name, tgt in self._targets.items():
                st = self._states[name]
                if st.opened_at is None:
                    circuit = "closed"
                elif (now - st.opened_at) < self.cooldown_s:
                    circuit = "open"
                else:
                    circuit = "half_open"
                rows.append(
                    {
                        "name": tgt.name,
                        "base_url": tgt.base_url,
                        "silicon_class": tgt.silicon_class,
                        "is_on_prem": tgt.is_on_prem,
                        "circuit": circuit,
                        "ewma_latency_ms": st.ewma_latency_ms,
                        "total_requests": st.total_requests,
                        "total_failures": st.total_failures,
                    }
                )
            return rows

    def record_success(self, name: str, latency_ms: float) -> None:
        """Record a successful upstream response and update EWMA latency."""
        with self._lock:
            st = self._states.setdefault(name, TargetCircuitState())
            st.total_requests += 1
            st.consecutive_failures = 0
            st.opened_at = None
            st.last_error = None
            if st.ewma_latency_ms is None:
                st.ewma_latency_ms = float(latency_ms)
            else:
                st.ewma_latency_ms = (
                    self.ewma_alpha * float(latency_ms)
                    + (1.0 - self.ewma_alpha) * st.ewma_latency_ms
                )

    def record_failure(self, name: str, error: str = "") -> None:
        """Record a failed upstream request and open the circuit if threshold is hit."""
        with self._lock:
            st = self._states.setdefault(name, TargetCircuitState())
            st.total_requests += 1
            st.total_failures += 1
            st.consecutive_failures += 1
            st.last_error = error or "upstream_error"
            if st.consecutive_failures >= self.failure_threshold:
                st.opened_at = self._clock()

    def select_target(
        self,
        *,
        silicon_class: SiliconClass | None = None,
        sovereign_tier: str = "global",
    ) -> UpstreamTarget | None:
        """Select the healthiest eligible target (lowest EWMA latency)."""
        tier = str(sovereign_tier).strip().lower()
        now = self._clock()
        candidates: list[tuple[float, UpstreamTarget]] = []

        with self._lock:
            for name, target in self._targets.items():
                if silicon_class is not None and target.silicon_class != silicon_class:
                    continue
                if tier == "air_gapped" and not is_private_or_local_url(target.base_url):
                    continue
                st = self._states[name]
                if st.opened_at is not None and (now - st.opened_at) < self.cooldown_s:
                    continue
                score = st.ewma_latency_ms if st.ewma_latency_ms is not None else 0.0
                candidates.append((score, target))

        if not candidates:
            return None
        candidates.sort(key=lambda item: item[0])
        return candidates[0][1]

    def snapshot(self) -> dict[str, dict[str, Any]]:
        """Return a JSON-serializable telemetry snapshot of all targets."""
        now = self._clock()
        out: dict[str, dict[str, Any]] = {}
        with self._lock:
            for name, target in self._targets.items():
                st = self._states[name]
                if st.opened_at is None:
                    status = "closed"
                elif (now - st.opened_at) < self.cooldown_s:
                    status = "open"
                else:
                    status = "half_open"
                out[name] = {
                    "base_url": target.base_url,
                    "silicon_class": target.silicon_class,
                    "is_on_prem": target.is_on_prem,
                    "circuit_status": status,
                    "consecutive_failures": st.consecutive_failures,
                    "total_requests": st.total_requests,
                    "total_failures": st.total_failures,
                    "ewma_latency_ms": (
                        round(st.ewma_latency_ms, 3)
                        if st.ewma_latency_ms is not None
                        else None
                    ),
                    "last_error": st.last_error,
                }
        return out

    def forward_chat_completion(
        self,
        target: UpstreamTarget | str,
        payload: dict[str, Any],
        sovereign_tier: str = "global",
    ) -> dict[str, Any]:
        """Forward a `/v1/chat/completions` request using this pool's circuit breaker."""
        resolved = self.get_target(target) if isinstance(target, str) else target
        return forward_chat_completion(
            resolved,
            payload,
            sovereign_tier,
            pool=self,
        )


DEFAULT_POOL = UpstreamPool()


def forward_chat_completion(
    target: UpstreamTarget,
    payload: dict[str, Any],
    sovereign_tier: str = "global",
    *,
    pool: UpstreamPool | None = None,
) -> dict[str, Any]:
    """Forward an OpenAI-compatible chat completion payload to `target`.

    Enforces the hard sovereignty invariant BEFORE any network call:
    if `sovereign_tier == "air_gapped"` and `not is_private_or_local_url(target.base_url)`,
    raises `SovereignRouteViolationError`.

    Otherwise POSTs JSON to `{target.base_url}/v1/chat/completions` via
    `urllib.request.build_opener(ProxyHandler({}))`, updates EWMA latency and
    circuit breaker state on `pool` (or `DEFAULT_POOL`), and returns the parsed
    JSON response dictionary.
    """
    tier = str(sovereign_tier).strip().lower()
    if tier == "air_gapped" and not is_private_or_local_url(target.base_url):
        raise SovereignRouteViolationError(
            f"Sovereign route violation: air_gapped request cannot be forwarded "
            f"to non-private upstream target '{target.name}' ({target.base_url})."
        )

    active_pool = pool if pool is not None else DEFAULT_POOL
    active_pool.ensure_registered(target)

    if active_pool.is_circuit_open(target.name):
        raise CircuitOpenError(
            f"Circuit breaker is OPEN for upstream target '{target.name}'."
        )

    endpoint = f"{target.base_url.rstrip('/')}/v1/chat/completions"
    body_bytes = json.dumps(payload).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if target.api_key:
        headers["Authorization"] = f"Bearer {target.api_key}"

    request = urllib.request.Request(
        endpoint,
        data=body_bytes,
        headers=headers,
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    started = time.perf_counter()
    try:
        with opener.open(request, timeout=target.timeout_s) as response:
            status_code = getattr(response, "status", response.getcode())
            raw_body = response.read()
            if status_code < 200 or status_code >= 300:
                raise UpstreamRequestError(
                    f"Upstream '{target.name}' returned HTTP {status_code}."
                )
            parsed = json.loads(raw_body.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise UpstreamRequestError(
                    f"Upstream '{target.name}' returned non-object JSON payload."
                )
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
        OSError,
        json.JSONDecodeError,
        UnicodeDecodeError,
        UpstreamRequestError,
    ) as exc:
        active_pool.record_failure(target.name, str(exc))
        if isinstance(exc, UpstreamRequestError):
            raise
        raise UpstreamRequestError(
            f"Upstream '{target.name}' request to {endpoint} failed: {exc}"
        ) from exc

    latency_ms = (time.perf_counter() - started) * 1000.0
    active_pool.record_success(target.name, latency_ms)
    return parsed


def forward_with_failover(
    pool: UpstreamPool,
    payload: dict[str, Any],
    *,
    sovereign_tier: str = "global",
) -> tuple[dict[str, Any], UpstreamTarget]:
    """Forward a chat completion payload across eligible targets in `pool` with failover.

    Skips targets with open circuits. For `sovereign_tier == "air_gapped"`,
    strictly restricts candidates to targets with `is_on_prem=True` and
    `is_private_or_local_url(base_url)` — raising `SovereignRouteViolationError`
    pre-flight if no targets satisfy the sovereignty constraint.

    Attempts each eligible target via `forward_chat_completion`, automatically
    failing over to the next healthy target on request/circuit errors. Raises
    `RuntimeError("ALL_UPSTREAMS_FAILED")` if all eligible targets fail.
    """
    tier = str(sovereign_tier).strip().lower()
    with pool._lock:
        all_targets = list(pool._targets.values())

    if tier == "air_gapped":
        candidates = [
            t for t in all_targets if t.is_on_prem and is_private_or_local_url(t.base_url)
        ]
        if not candidates:
            raise SovereignRouteViolationError(
                "Sovereign route violation: no on-prem private/local upstream "
                "targets available for air_gapped tier."
            )
    else:
        candidates = all_targets

    eligible = [t for t in candidates if not pool.is_circuit_open(t.name)]
    last_exc: Exception | None = None
    for target in eligible:
        try:
            resp = forward_chat_completion(
                target,
                payload,
                sovereign_tier=sovereign_tier,
                pool=pool,
            )
            return resp, target
        except (UpstreamRequestError, CircuitOpenError) as exc:
            last_exc = exc
            continue

    if last_exc is not None:
        raise RuntimeError("ALL_UPSTREAMS_FAILED") from last_exc
    raise RuntimeError("ALL_UPSTREAMS_FAILED")
