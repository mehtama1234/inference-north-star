"""Zero-dependency Python 3.12 HMAC-SHA256 Signed Incident Webhook Dispatcher.

Dispatches signed incident JSON payloads over HTTP/HTTPS using only the Python
standard library (`hmac`, `hashlib`, `json`, `urllib.request`).

Key guarantees:
  - Hard sovereignty invariant: `air_gapped` incidents can NEVER be dispatched
    to non-private / non-local webhook URLs. Violations raise
    `SovereignWebhookViolationError` before any network call occurs.
  - Constant-time HMAC-SHA256 signing & verification (`X-NorthStar-Signature`
    header formatted as `sha256=<hex_digest>`).
  - Automatic retries on transient HTTP/network failures, with optional JSONL
    dead-letter logging when all attempts are exhausted.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from upstream_connector import is_private_or_local_url

SIGNATURE_HEADER = "X-NorthStar-Signature"


class IncidentNotifierError(RuntimeError):
    """Base exception for incident webhook notification failures."""


class SovereignWebhookViolationError(IncidentNotifierError):
    """Raised when an `air_gapped` incident targets a non-private webhook URL."""


def sign_webhook_payload(raw_bytes: bytes, secret: str) -> str:
    """Compute the `sha256=<hex>` HMAC-SHA256 signature for `raw_bytes`."""
    digest = hmac.new(secret.encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def verify_webhook_signature(
    raw_bytes: bytes,
    secret: str,
    signature_header: str,
) -> bool:
    """Verify `signature_header` against `raw_bytes` and `secret` in constant time."""
    if not isinstance(signature_header, str) or not signature_header:
        return False
    expected = sign_webhook_payload(raw_bytes, secret)
    return hmac.compare_digest(expected, signature_header)


def dispatch_incident_webhook(
    *,
    webhook_url: str,
    incident: dict[str, Any],
    secret: str = "north-star-webhook-secret",
    sovereign_tier: str = "global",
    max_retries: int = 2,
    dead_letter_path: Path | None = None,
    timeout_s: float = 5.0,
) -> dict[str, Any]:
    """Dispatch a signed incident webhook POST with retries and dead-lettering.

    Enforces the hard sovereignty invariant pre-flight: if
    `sovereign_tier == "air_gapped"` and `not is_private_or_local_url(webhook_url)`,
    raises `SovereignWebhookViolationError` BEFORE any network call.

    Returns:
        {
            "delivered": bool,
            "attempts": int,
            "http_status": int | None,
            "signature": str,
            "dead_lettered": bool,
        }
    """
    tier = str(sovereign_tier).strip().lower()
    if tier == "air_gapped" and not is_private_or_local_url(webhook_url):
        raise SovereignWebhookViolationError(
            f"Sovereign webhook violation: air_gapped incident cannot be "
            f"dispatched to non-private webhook URL ({webhook_url})."
        )

    if max_retries < 0:
        raise ValueError("max_retries must be >= 0.")

    raw_bytes = json.dumps(incident, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    signature = sign_webhook_payload(raw_bytes, secret)

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        SIGNATURE_HEADER: signature,
    }
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    total_allowed_attempts = 1 + max_retries
    attempts = 0
    delivered = False
    http_status: int | None = None
    last_error: str | None = None

    for attempt in range(1, total_allowed_attempts + 1):
        attempts = attempt
        request = urllib.request.Request(
            webhook_url,
            data=raw_bytes,
            headers=headers,
            method="POST",
        )
        try:
            with opener.open(request, timeout=timeout_s) as response:
                status_code = getattr(response, "status", response.getcode())
                http_status = int(status_code) if status_code is not None else None
                response.read()
                if http_status is not None and 200 <= http_status < 300:
                    delivered = True
                    break
                last_error = f"HTTP {http_status}"
        except urllib.error.HTTPError as exc:
            http_status = int(exc.code)
            last_error = f"HTTP {exc.code}: {exc.reason}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            http_status = None
            last_error = str(exc)

        if attempt < total_allowed_attempts:
            time.sleep(0.01)

    dead_lettered = False
    if not delivered and dead_letter_path is not None:
        dl_path = Path(dead_letter_path)
        dl_path.parent.mkdir(parents=True, exist_ok=True)
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "webhook_url": webhook_url,
            "sovereign_tier": tier,
            "attempts": attempts,
            "http_status": http_status,
            "signature": signature,
            "error": last_error,
            "incident": incident,
        }
        with dl_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        dead_lettered = True

    return {
        "delivered": delivered,
        "attempts": attempts,
        "http_status": http_status,
        "signature": signature,
        "dead_lettered": dead_lettered,
    }
