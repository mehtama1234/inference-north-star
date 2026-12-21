"""60-second developer onboarding script for Inference North Star.

Pure Python 3.12 standard library only. Detects configured LLM upstreams
(`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `VLLM_BASE_URL`, or local Ollama on
`127.0.0.1:11434`), recommends a router configuration, and prints copy-paste
`curl` and Python snippets to point an existing app at the local gateway.

In `--dry-run` mode, no network sockets are opened so execution is instant and
safe in offline or CI environments.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import os
import socket
import sys
import urllib.parse
from typing import Any

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
OLLAMA_HOST = "127.0.0.1"
OLLAMA_PORT = 11434
OLLAMA_URL = f"http://{OLLAMA_HOST}:{OLLAMA_PORT}/v1"


def _is_private_url(url: str) -> bool:
    """Return True if URL targets localhost or an RFC1918 private IPv4 address."""
    try:
        parsed = urllib.parse.urlparse(url.strip())
    except ValueError:
        return False
    host = (parsed.hostname or "").lower()
    if host in ("localhost", "127.0.0.1", "::1"):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_private


def _probe_local_ollama(timeout_s: float = 0.35) -> bool:
    """Non-hanging TCP check for a local Ollama server on 127.0.0.1:11434."""
    try:
        with socket.create_connection((OLLAMA_HOST, OLLAMA_PORT), timeout=timeout_s):
            return True
    except OSError:
        return False


def detect_providers(
    env: dict[str, str] | None = None,
    *,
    dry_run: bool = False,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Inspect environment variables and (unless dry_run) local Ollama port."""
    source = env if env is not None else dict(os.environ)
    detected: list[dict[str, Any]] = []
    status: dict[str, Any] = {}

    openai_key = source.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        entry = {
            "provider": "openai",
            "source": "OPENAI_API_KEY",
            "base_url": source.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
            or "https://api.openai.com/v1",
            "silicon_class": "cloud_api",
            "is_on_prem": False,
        }
        detected.append(entry)
        status["openai"] = {"detected": True, "source": "OPENAI_API_KEY"}
    else:
        status["openai"] = {"detected": False, "source": "OPENAI_API_KEY"}

    anthropic_key = source.get("ANTHROPIC_API_KEY", "").strip()
    if anthropic_key:
        entry = {
            "provider": "anthropic",
            "source": "ANTHROPIC_API_KEY",
            "base_url": source.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1").strip()
            or "https://api.anthropic.com/v1",
            "silicon_class": "cloud_api",
            "is_on_prem": False,
        }
        detected.append(entry)
        status["anthropic"] = {"detected": True, "source": "ANTHROPIC_API_KEY"}
    else:
        status["anthropic"] = {"detected": False, "source": "ANTHROPIC_API_KEY"}

    vllm_url = source.get("VLLM_BASE_URL", "").strip()
    if vllm_url:
        entry = {
            "provider": "vllm",
            "source": "VLLM_BASE_URL",
            "base_url": vllm_url,
            "silicon_class": "h100_gpu",
            "is_on_prem": _is_private_url(vllm_url),
        }
        detected.append(entry)
        status["vllm"] = {"detected": True, "source": "VLLM_BASE_URL", "base_url": vllm_url}
    else:
        status["vllm"] = {"detected": False, "source": "VLLM_BASE_URL"}

    ollama_env = source.get("OLLAMA_HOST", "").strip()
    if ollama_env:
        ollama_base = ollama_env if ollama_env.startswith(("http://", "https://")) else f"http://{ollama_env}"
        if not ollama_base.rstrip("/").endswith("/v1"):
            ollama_base = ollama_base.rstrip("/") + "/v1"
        entry = {
            "provider": "ollama",
            "source": "OLLAMA_HOST",
            "base_url": ollama_base,
            "silicon_class": "h100_gpu",
            "is_on_prem": _is_private_url(ollama_base),
        }
        detected.append(entry)
        status["ollama"] = {"detected": True, "source": "OLLAMA_HOST", "base_url": ollama_base}
    elif dry_run:
        status["ollama"] = {
            "detected": False,
            "source": f"{OLLAMA_HOST}:{OLLAMA_PORT}",
            "probe_skipped_in_dry_run": True,
        }
    else:
        ollama_live = _probe_local_ollama()
        if ollama_live:
            entry = {
                "provider": "ollama",
                "source": f"{OLLAMA_HOST}:{OLLAMA_PORT}",
                "base_url": OLLAMA_URL,
                "silicon_class": "h100_gpu",
                "is_on_prem": True,
            }
            detected.append(entry)
        status["ollama"] = {
            "detected": ollama_live,
            "source": f"{OLLAMA_HOST}:{OLLAMA_PORT}",
            "base_url": OLLAMA_URL,
        }

    return detected, status


def build_quickstart_plan(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    dry_run: bool = False,
    env: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Build the structured 60-second onboarding plan and integration snippets."""
    detected, provider_status = detect_providers(env=env, dry_run=dry_run)
    gateway_url = f"http://{host}:{port}"
    has_on_prem = any(p["is_on_prem"] for p in detected)
    has_any = len(detected) > 0

    default_tier = "air_gapped" if has_on_prem and not any(not p["is_on_prem"] for p in detected) else "global"
    default_model = "gpt-oss-120b"

    router_config: dict[str, Any] = {
        "gateway_host": host,
        "gateway_port": port,
        "routing_mode": "live_upstream" if has_any else "local_simulation",
        "default_sovereign_tier": default_tier,
        "fallback_to_local_simulation": True,
        "upstreams": [
            {
                "name": f"{p['provider']}-primary",
                "base_url": p["base_url"],
                "silicon_class": p["silicon_class"],
                "is_on_prem": p["is_on_prem"],
            }
            for p in detected
        ],
    }

    curl_snippet = (
        f"curl -sS {gateway_url}/v1/chat/completions "
        '-H "Content-Type: application/json" '
        f'-d \'{{"model":"{default_model}","messages":[{{"role":"user","content":"Hello from North Star"}}]}}\''
    )

    python_snippet = (
        "from openai import OpenAI; "
        f'client = OpenAI(base_url="{gateway_url}/v1", api_key="north-star-local"); '
        f'print(client.chat.completions.create(model="{default_model}", '
        'messages=[{"role": "user", "content": "Hello from North Star"}]).choices[0].message.content)'
    )

    return {
        "schema": "inference_north_star.quickstart.v1",
        "dry_run": dry_run,
        "gateway_url": gateway_url,
        "detected_providers": detected,
        "provider_status": provider_status,
        "recommended_router_config": router_config,
        "snippets": {
            "start_gateway": "python server.py",
            "curl_one_liner": curl_snippet,
            "python_one_liner": python_snippet,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="60-second developer onboarding for Inference North Star."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Skip live network probes and emit structured JSON.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON output.",
    )
    parser.add_argument("--host", default=DEFAULT_HOST, help="Local gateway host.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local gateway port.")
    args = parser.parse_args(argv)

    plan = build_quickstart_plan(host=args.host, port=args.port, dry_run=args.dry_run)

    if args.dry_run or args.json:
        print(json.dumps(plan, indent=2))
        return 0

    names = [p["provider"] for p in plan["detected_providers"]] or ["none (local simulation mode)"]
    print("=== Inference North Star 60-Second Quickstart ===")
    print(f"Gateway URL        : {plan['gateway_url']}")
    print(f"Detected providers : {', '.join(names)}")
    print(f"Routing mode       : {plan['recommended_router_config']['routing_mode']}")
    print(f"Sovereign tier     : {plan['recommended_router_config']['default_sovereign_tier']}")
    print("\n1. Start the local gateway:")
    print(f"   {plan['snippets']['start_gateway']}")
    print("\n2. Test with curl:")
    print(f"   {plan['snippets']['curl_one_liner']}")
    print("\n3. Point an existing OpenAI Python app at North Star:")
    print(f"   {plan['snippets']['python_one_liner']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
