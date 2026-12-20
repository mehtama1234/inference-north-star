"""Zero-Dependency Python Client SDK for Inference North Star.

Milestone 20:
  Allows any customer, design partner, or Eastlink Capital diligence engineer
  to drive the entire Autonomous Heterogeneous Inference Fabric in 3 lines of Python:

      from north_star_sdk import NorthStarClient
      client = NorthStarClient("http://127.0.0.1:8765")
      resp = client.chat([{"role": "user", "content": "Hello"}], model="auto")
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any


class NorthStarClient:
    """Pure-stdlib HTTP client for the Inference North Star Gateway & Control Plane."""

    def __init__(self, base_url: str = "http://127.0.0.1:8765", timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _get(self, path: str, expect_json: bool = True) -> Any:
        with self._opener.open(f"{self.base_url}{path}", timeout=self.timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if expect_json else raw

    def _post(self, path: str, payload: dict[str, Any], expect_json: bool = True) -> tuple[Any, dict[str, str]]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self._opener.open(req, timeout=self.timeout) as resp:
            raw = resp.read().decode("utf-8")
            hdrs = {k: v for k, v in resp.headers.items()}
            return (json.loads(raw) if expect_json else raw), hdrs

    def health(self) -> dict[str, Any]:
        return self._get("/api/health")

    def metrics(self) -> str:
        return self._get("/metrics", expect_json=False)

    def telemetry(self) -> dict[str, Any]:
        return self._get("/api/telemetry")

    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        model: str = "auto",
        sovereign_tier: str = "global",
        tenant_id: str = "sdk-default",
        stream: bool = False,
        max_tokens: int = 256,
    ) -> tuple[Any, dict[str, str]]:
        return self._post(
            "/v1/chat/completions",
            {
                "model": model,
                "messages": messages,
                "sovereign_tier": sovereign_tier,
                "tenant_id": tenant_id,
                "stream": stream,
                "max_tokens": max_tokens,
            },
            expect_json=not stream,
        )

    def compile_kernel(self, preset_key: str = "kimi-k3-mla", inject_drift: bool = False) -> dict[str, Any]:
        data, _ = self._post("/api/compile", {"preset_key": preset_key, "inject_drift": inject_drift, "write_receipt": False})
        return data

    def run_replay(self, ticks: int = 24, model_params_b: float = 120.0) -> dict[str, Any]:
        data, _ = self._post("/api/replay", {"ticks": ticks, "model_params_b": model_params_b, "write_dossier": False})
        return data

    def underwrite_spv(self, nodes: int = 32, ltv: float = 0.65) -> dict[str, Any]:
        data, _ = self._post("/api/spv", {"nodes": nodes, "ltv": ltv, "write_receipt": False})
        return data

    def audit_rack(self, nodes_per_rack: int = 4, rack_breaker_kw: float = 20.0) -> dict[str, Any]:
        data, _ = self._post("/api/rack", {"nodes_per_rack": nodes_per_rack, "rack_breaker_kw": rack_breaker_kw, "write_receipt": False})
        return data

    def run_canary(self, preset_key: str = "kimi-k3-mla", inject_drift: bool = False) -> dict[str, Any]:
        data, _ = self._post("/api/canary", {"preset_key": preset_key, "inject_drift": inject_drift, "write_receipt": False})
        return data

    def run_chaos(self, fault: str = "sram_card_drop") -> dict[str, Any]:
        data, _ = self._post("/api/chaos", {"fault": fault, "write_receipt": False})
        return data

    def shadow_audit(self, customer_name: str = "SDK-Pilot", records: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        data, _ = self._post("/api/shadow-audit", {"customer_name": customer_name, "records": records, "write_receipt": False})
        return data

    def eval_bringup_gate(self, attestation: dict[str, Any]) -> dict[str, Any]:
        data, _ = self._post("/api/bringup-gate", {**attestation, "write_receipt": False})
        return data
