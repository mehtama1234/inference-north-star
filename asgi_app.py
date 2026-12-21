"""High-concurrency ASGI 3.0 application for Inference North Star.

Pure Python 3.12 stdlib implementation compatible with ``uvicorn asgi_app:app --workers 4``
or ``hypercorn asgi_app:app``. Handles ASGI ``lifespan`` (startup/shutdown),
non-blocking HTTP API routes, and hardened static file serving.
"""

from __future__ import annotations

import asyncio
import json
import mimetypes
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from afd_compiler import TARGET_PRESETS
from bridge_engine import get_ecosystem_health
from enterprise_store import EnterpriseStoreBundle, create_enterprise_store
from federation_contract import build_openapi_spec
from oidc_auth import OIDCConfig
from openai_compat_extra import list_openai_models
from security_middleware import SECURITY_HEADERS

__all__ = [
    "APP_DIR",
    "app",
    "create_asgi_app",
]

APP_DIR: Path = Path(__file__).resolve().parent

_STATIC_EXACT_FILES: dict[str, str] = {
    "/": "index.html",
    "/index.html": "index.html",
    "/ops.html": "ops.html",
    "/api-docs.html": "api-docs.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
}

_STATIC_DIR_PREFIXES: tuple[str, ...] = (
    "/course/",
    "/evidence/",
    "/assets/",
)

Scope = dict[str, Any]
Message = dict[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def _build_headers(
    content_type: str,
    content_length: int,
    *,
    cache_control: str = "no-store",
    extra_headers: dict[str, str] | None = None,
) -> list[tuple[bytes, bytes]]:
    req_id = f"req-{uuid.uuid4().hex[:12]}"
    raw_headers: dict[str, str] = {
        "content-type": content_type,
        "content-length": str(content_length),
        "cache-control": cache_control,
        "x-request-id": req_id,
    }
    for k, v in SECURITY_HEADERS.items():
        raw_headers[k.lower()] = v
    if extra_headers:
        for k, v in extra_headers.items():
            raw_headers[k.lower()] = v
    return [(k.encode("latin-1"), v.encode("latin-1")) for k, v in raw_headers.items()]


async def _send_bytes(
    send: Send,
    body: bytes,
    *,
    status: int = 200,
    content_type: str = "application/octet-stream",
    cache_control: str = "no-store",
    extra_headers: dict[str, str] | None = None,
) -> None:
    headers = _build_headers(
        content_type=content_type,
        content_length=len(body),
        cache_control=cache_control,
        extra_headers=extra_headers,
    )
    await send(
        {
            "type": "http.response.start",
            "status": int(status),
            "headers": headers,
        }
    )
    await send(
        {
            "type": "http.response.body",
            "body": body,
            "more_body": False,
        }
    )


async def _send_json(
    send: Send,
    payload: dict[str, Any],
    *,
    status: int = 200,
    extra_headers: dict[str, str] | None = None,
) -> None:
    body = json.dumps(payload, indent=2).encode("utf-8")
    await _send_bytes(
        send,
        body,
        status=status,
        content_type="application/json; charset=utf-8",
        cache_control="no-store",
        extra_headers=extra_headers,
    )


def _resolve_static_path(path: str, base_dir: Path) -> Path | None:
    """Safely resolve an allowlisted static file path under ``base_dir``."""
    base_resolved = base_dir.resolve()
    if path in _STATIC_EXACT_FILES:
        candidate = (base_resolved / _STATIC_EXACT_FILES[path]).resolve()
        if candidate.is_relative_to(base_resolved) and candidate.is_file():
            return candidate
        return None

    for prefix in _STATIC_DIR_PREFIXES:
        if path.startswith(prefix):
            rel = path.lstrip("/")
            if ".." in Path(rel).parts:
                return None
            candidate = (base_resolved / rel).resolve()
            allowed_root = (base_resolved / prefix.strip("/")).resolve()
            if (
                candidate.is_relative_to(allowed_root)
                and candidate.is_relative_to(base_resolved)
                and candidate.is_file()
            ):
                return candidate
            return None

    return None


def _guess_content_type(file_path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(file_path))
    if not mime:
        return "application/octet-stream"
    if mime.startswith("text/") or mime in (
        "application/javascript",
        "application/json",
        "image/svg+xml",
    ):
        return f"{mime}; charset=utf-8"
    return mime


def create_asgi_app(
    *,
    store_bundle: EnterpriseStoreBundle | None = None,
    oidc_config: OIDCConfig | None = None,
    static_dir: Path = APP_DIR,
) -> ASGIApp:
    """Create a self-contained ASGI 3.0 application instance."""
    state: dict[str, Any] = {
        "store": store_bundle,
        "oidc": oidc_config,
        "started": False,
        "owns_store": store_bundle is None,
    }

    def _ensure_initialized() -> tuple[EnterpriseStoreBundle, OIDCConfig]:
        if state["store"] is None:
            state["store"] = create_enterprise_store()
        if state["oidc"] is None:
            state["oidc"] = OIDCConfig.from_env()
        return state["store"], state["oidc"]

    async def _handle_lifespan(receive: Receive, send: Send) -> None:
        while True:
            message = await receive()
            msg_type = message.get("type")
            if msg_type == "lifespan.startup":
                try:
                    await asyncio.to_thread(_ensure_initialized)
                    state["started"] = True
                    await send({"type": "lifespan.startup.complete"})
                except Exception as exc:
                    await send({"type": "lifespan.startup.failed", "message": str(exc)})
                    return
            elif msg_type == "lifespan.shutdown":
                try:
                    bundle = state.get("store")
                    if bundle is not None and state.get("owns_store"):
                        await asyncio.to_thread(bundle.close)
                        state["store"] = None
                    state["started"] = False
                    await send({"type": "lifespan.shutdown.complete"})
                except Exception as exc:
                    await send({"type": "lifespan.shutdown.failed", "message": str(exc)})
                return

    async def _handle_http(scope: Scope, receive: Receive, send: Send) -> None:
        # Drain any incoming request body non-blockingly if needed
        _ = receive
        method = str(scope.get("method", "GET")).upper()
        raw_path = str(scope.get("path", "/"))
        path = raw_path.split("?", 1)[0]

        if method not in ("GET", "HEAD"):
            await _send_json(send, {"error": "METHOD_NOT_ALLOWED"}, status=405)
            return

        if path == "/api/health":
            payload = await asyncio.to_thread(get_ecosystem_health)
            await _send_json(send, payload)
            return

        if path == "/v1/models":
            payload = await asyncio.to_thread(list_openai_models)
            await _send_json(send, payload)
            return

        if path == "/api/presets":
            payload = {
                "presets": [
                    {
                        "key": p.key,
                        "label": p.label,
                        "target_roofline_pct": p.target_roofline_pct,
                    }
                    for p in TARGET_PRESETS.values()
                ]
            }
            await _send_json(send, payload)
            return

        if path == "/openapi.json":
            payload = await asyncio.to_thread(build_openapi_spec)
            await _send_json(send, payload)
            return

        if path == "/api/enterprise/status":
            bundle, oidc = await asyncio.to_thread(_ensure_initialized)
            store_status = await asyncio.to_thread(bundle.status)
            payload = {
                "status": "ok",
                "asgi_version": "3.0",
                "lifespan_started": bool(state["started"]),
                "store_backend": store_status["store_backend"],
                "store_health": store_status["store_health"],
                "oidc_mode": oidc.mode,
                "oidc_issuer": oidc.issuer or None,
                "oidc_audience": oidc.audience or None,
                "rate_limiter_mode": store_status["rate_limiter_mode"],
                "rate_limiter_health": store_status["rate_limiter_health"],
                "measured_on_silicon": False,
            }
            await _send_json(send, payload)
            return

        static_file = _resolve_static_path(path, static_dir)
        if static_file is not None:
            data = await asyncio.to_thread(static_file.read_bytes)
            content_type = _guess_content_type(static_file)
            body = b"" if method == "HEAD" else data
            await _send_bytes(
                send,
                body,
                status=200,
                content_type=content_type,
                cache_control="public, max-age=60",
            )
            return

        await _send_json(send, {"error": "NOT_FOUND", "path": path}, status=404)

    async def asgi_application(scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type == "lifespan":
            await _handle_lifespan(receive, send)
            return
        if scope_type == "http":
            await _handle_http(scope, receive, send)
            return
        raise NotImplementedError(f"Unsupported ASGI scope type: {scope_type!r}")

    return asgi_application


app: ASGIApp = create_asgi_app()
