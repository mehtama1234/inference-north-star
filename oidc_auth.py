"""Pure Python 3.12 stdlib Enterprise JWT / OIDC SSO authenticator.

Provides HS256 JWT issuance and constant-time verification (``hmac.compare_digest``),
``exp`` / ``nbf`` validation with configurable clock skew, issuer/audience
enforcement, environment-driven ``OIDCConfig``, and RBAC role guards.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

__all__ = [
    "AuthContext",
    "AuthError",
    "ForbiddenRoleError",
    "InvalidClaimError",
    "InvalidSignatureError",
    "OIDCConfig",
    "TokenExpiredError",
    "TokenNotYetValidError",
    "extract_bearer_token",
    "issue_hs256_jwt",
    "require_role",
    "verify_hs256_jwt",
]


class AuthError(Exception):
    """Base authentication / authorization error."""


class InvalidSignatureError(AuthError):
    """Raised when a JWT has malformed structure, unsupported alg, or bad signature."""


class TokenExpiredError(AuthError):
    """Raised when a JWT's ``exp`` claim is in the past beyond clock skew."""


class TokenNotYetValidError(AuthError):
    """Raised when a JWT's ``nbf`` claim is in the future beyond clock skew."""


class InvalidClaimError(AuthError):
    """Raised when required JWT claims (sub, iss, aud) are missing or mismatched."""


class ForbiddenRoleError(AuthError):
    """Raised when an authenticated principal lacks an allowed RBAC role."""


@dataclass(frozen=True)
class AuthContext:
    """Verified enterprise identity extracted from an OIDC / JWT token."""

    subject: str
    tenant_id: str
    role: str
    issuer: str
    scopes: tuple[str, ...] = ()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    if not isinstance(segment, str) or not segment:
        raise InvalidSignatureError("Empty JWT segment.")
    padding = "=" * (-len(segment) % 4)
    try:
        return base64.urlsafe_b64decode((segment + padding).encode("ascii"))
    except Exception as exc:
        raise InvalidSignatureError("Invalid base64url encoding in JWT.") from exc


def _to_secret_bytes(secret: str | bytes) -> bytes:
    if isinstance(secret, bytes):
        raw = secret
    elif isinstance(secret, str):
        raw = secret.encode("utf-8")
    else:
        raise TypeError("JWT secret must be str or bytes.")
    if not raw:
        raise ValueError("JWT secret must be non-empty.")
    return raw


def _parse_scopes(payload: Mapping[str, Any]) -> tuple[str, ...]:
    raw_scopes = payload.get("scopes")
    if isinstance(raw_scopes, (list, tuple)):
        return tuple(str(s).strip() for s in raw_scopes if str(s).strip())
    raw_scope = payload.get("scope")
    if isinstance(raw_scope, str) and raw_scope.strip():
        return tuple(part for part in raw_scope.split() if part)
    return ()


def extract_bearer_token(authorization_header: str | None) -> str | None:
    """Extract the raw token from an ``Authorization: Bearer <token>`` header."""
    if not authorization_header:
        return None
    parts = authorization_header.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    token = parts[1].strip()
    return token or None


def issue_hs256_jwt(
    claims: Mapping[str, Any],
    secret: str | bytes,
    *,
    ttl_sec: int | None = None,
    now: float | None = None,
) -> str:
    """Issue an RFC 7519 HS256-signed JWT using Python stdlib ``hmac`` + ``hashlib``."""
    secret_bytes = _to_secret_bytes(secret)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = dict(claims)
    now_ts = int(time.time() if now is None else now)
    payload.setdefault("iat", now_ts)
    if ttl_sec is not None and "exp" not in payload:
        payload["exp"] = now_ts + int(ttl_sec)

    header_b64 = _b64url_encode(
        json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    payload_b64 = _b64url_encode(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    sig = hmac.new(secret_bytes, signing_input, hashlib.sha256).digest()
    sig_b64 = _b64url_encode(sig)
    return f"{header_b64}.{payload_b64}.{sig_b64}"


def verify_hs256_jwt(
    token: str,
    secret: str | bytes,
    *,
    expected_issuer: str | None = None,
    expected_audience: str | None = None,
    clock_skew_sec: int = 30,
    now: float | None = None,
) -> AuthContext:
    """Verify an HS256 JWT with constant-time signature check and return ``AuthContext``."""
    secret_bytes = _to_secret_bytes(secret)
    if not isinstance(token, str):
        raise InvalidSignatureError("Token must be a string.")
    parts = token.strip().split(".")
    if len(parts) != 3:
        raise InvalidSignatureError("JWT must have exactly three dot-separated segments.")

    header_b64, payload_b64, sig_b64 = parts
    try:
        header = json.loads(_b64url_decode(header_b64).decode("utf-8"))
    except AuthError:
        raise
    except Exception as exc:
        raise InvalidSignatureError("Malformed JWT header JSON.") from exc

    if not isinstance(header, dict) or header.get("alg") != "HS256":
        raise InvalidSignatureError(
            f"Unsupported JWT algorithm: {header.get('alg') if isinstance(header, dict) else None!r}"
        )

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(secret_bytes, signing_input, hashlib.sha256).digest()
    provided_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise InvalidSignatureError("JWT signature verification failed.")

    try:
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except AuthError:
        raise
    except Exception as exc:
        raise InvalidClaimError("Malformed JWT payload JSON.") from exc

    if not isinstance(payload, dict):
        raise InvalidClaimError("JWT payload must be a JSON object.")

    now_ts = float(time.time() if now is None else now)
    skew = max(0, int(clock_skew_sec))

    if "exp" in payload and payload["exp"] is not None:
        try:
            exp_ts = float(payload["exp"])
        except (TypeError, ValueError) as exc:
            raise InvalidClaimError("Invalid 'exp' claim.") from exc
        if now_ts > exp_ts + skew:
            raise TokenExpiredError("JWT has expired.")

    if "nbf" in payload and payload["nbf"] is not None:
        try:
            nbf_ts = float(payload["nbf"])
        except (TypeError, ValueError) as exc:
            raise InvalidClaimError("Invalid 'nbf' claim.") from exc
        if now_ts < nbf_ts - skew:
            raise TokenNotYetValidError("JWT is not valid yet (nbf).")

    issuer = str(payload.get("iss") or "")
    if expected_issuer is not None and issuer != expected_issuer:
        raise InvalidClaimError(
            f"Issuer mismatch: expected {expected_issuer!r}, got {issuer!r}."
        )

    if expected_audience is not None:
        aud = payload.get("aud")
        if isinstance(aud, str):
            aud_ok = aud == expected_audience
        elif isinstance(aud, list):
            aud_ok = expected_audience in aud
        else:
            aud_ok = False
        if not aud_ok:
            raise InvalidClaimError(
                f"Audience mismatch: expected {expected_audience!r}, got {aud!r}."
            )

    subject = str(payload.get("sub") or "").strip()
    if not subject:
        raise InvalidClaimError("Missing required 'sub' claim.")

    tenant_id = str(payload.get("tenant_id") or payload.get("tid") or "default").strip()
    role = str(payload.get("role") or "viewer").strip()
    scopes = _parse_scopes(payload)

    return AuthContext(
        subject=subject,
        tenant_id=tenant_id or "default",
        role=role or "viewer",
        issuer=issuer,
        scopes=scopes,
    )


def require_role(ctx: AuthContext, allowed_roles: Iterable[str]) -> AuthContext:
    """Enforce that ``ctx.role`` is present in ``allowed_roles``."""
    allowed = {str(r).strip() for r in allowed_roles if str(r).strip()}
    if ctx.role not in allowed:
        raise ForbiddenRoleError(
            f"Role {ctx.role!r} is not permitted; required one of {sorted(allowed)}."
        )
    return ctx


@dataclass(frozen=True)
class OIDCConfig:
    """Enterprise OIDC / JWT configuration loaded from environment variables."""

    issuer: str = ""
    audience: str = ""
    jwks_url: str = ""
    jwt_secret: str = ""
    clock_skew_sec: int = 30

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> OIDCConfig:
        source = os.environ if env is None else env
        skew_raw = str(source.get("NORTH_STAR_OIDC_CLOCK_SKEW_SEC", "30")).strip()
        try:
            skew = int(skew_raw) if skew_raw else 30
        except ValueError:
            skew = 30
        return cls(
            issuer=str(source.get("NORTH_STAR_OIDC_ISSUER", "")).strip(),
            audience=str(source.get("NORTH_STAR_OIDC_AUDIENCE", "")).strip(),
            jwks_url=str(source.get("NORTH_STAR_OIDC_JWKS_URL", "")).strip(),
            jwt_secret=str(source.get("NORTH_STAR_JWT_SECRET", "")).strip(),
            clock_skew_sec=skew,
        )

    @property
    def enabled(self) -> bool:
        return bool(self.jwt_secret or self.jwks_url)

    @property
    def mode(self) -> str:
        if self.jwks_url and self.jwt_secret:
            return "oidc_jwks+hs256"
        if self.jwks_url:
            return "oidc_jwks"
        if self.jwt_secret:
            return "hs256_jwt"
        return "disabled"

    def verify_token(self, token: str, *, now: float | None = None) -> AuthContext:
        if not self.jwt_secret:
            raise AuthError(
                "NORTH_STAR_JWT_SECRET is not configured for HS256 token verification."
            )
        return verify_hs256_jwt(
            token,
            self.jwt_secret,
            expected_issuer=self.issuer or None,
            expected_audience=self.audience or None,
            clock_skew_sec=self.clock_skew_sec,
            now=now,
        )

    def authenticate_header(
        self,
        authorization_header: str | None,
        *,
        now: float | None = None,
    ) -> AuthContext:
        token = extract_bearer_token(authorization_header)
        if token is None:
            raise InvalidSignatureError("Missing or malformed Bearer Authorization header.")
        return self.verify_token(token, now=now)
