"""JWT authentication utilities for AI-Ombudsman.

Uses stdlib only: hmac, hashlib, base64, json — no external JWT libraries.
Token format: base64url(header).base64url(payload).base64url(signature)

Token payload:
    sub: user UUID
    role: "admin" | "municipality_admin" | "user"
    municipality_id: UUID or null
    exp: UTC Unix timestamp
"""

import base64
import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

logger = logging.getLogger(__name__)

_bearer = HTTPBearer(auto_error=False)

# ---------------------------------------------------------------------------
# Low-level JWT (HS256, stdlib only)
# ---------------------------------------------------------------------------


def _b64url_encode(data: bytes) -> str:
    """Base64url encode bytes without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    """Base64url decode a string, adding padding as needed."""
    padding = 4 - len(s) % 4
    if padding != 4:
        s += "=" * padding
    return base64.urlsafe_b64decode(s)


def _sign(header_b64: str, payload_b64: str, secret: str) -> str:
    """Compute HS256 HMAC signature."""
    msg = f"{header_b64}.{payload_b64}".encode()
    sig = hmac.new(secret.encode(), msg, hashlib.sha256).digest()
    return _b64url_encode(sig)


def create_access_token(
    data: dict[str, Any],
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT access token.

    Args:
        data: Payload data to encode. Must include 'sub'.
        expires_delta: Token lifetime. Defaults to JWT_EXPIRE_HOURS setting.

    Returns:
        Signed JWT token string.
    """
    if expires_delta is None:
        expires_delta = timedelta(hours=settings.JWT_EXPIRE_HOURS)

    payload = data.copy()
    now = datetime.now(tz=UTC)
    payload["iat"] = int(now.timestamp())
    payload["exp"] = int((now + expires_delta).timestamp())

    header = {"alg": "HS256", "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = _sign(header_b64, payload_b64, settings.JWT_SECRET_KEY)

    return f"{header_b64}.{payload_b64}.{signature}"


def verify_token(token: str) -> dict[str, Any] | None:
    """Verify a JWT token and return the payload.

    Args:
        token: JWT token string.

    Returns:
        Decoded payload dict or None if invalid/expired.
    """
    try:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        header_b64, payload_b64, provided_sig = parts

        # Verify signature
        expected_sig = _sign(header_b64, payload_b64, settings.JWT_SECRET_KEY)
        if not hmac.compare_digest(provided_sig, expected_sig):
            return None

        # Decode and check expiry
        payload = json.loads(_b64url_decode(payload_b64))
        exp = payload.get("exp", 0)
        if datetime.now(tz=UTC).timestamp() > exp:
            return None

        return payload
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Password hashing (PBKDF2-HMAC-SHA256, stdlib only)
# ---------------------------------------------------------------------------

_ITERATIONS = 260_000
_SALT_LEN = 32


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256.

    Args:
        password: Plain text password.

    Returns:
        Hashed password string in format "pbkdf2:sha256:iterations:salt_hex:hash_hex".
    """
    import os

    salt = os.urandom(_SALT_LEN)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"pbkdf2:sha256:{_ITERATIONS}:{salt.hex()}:{dk.hex()}"


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against a stored hash.

    Args:
        password: Plain text password to verify.
        hashed: Stored hash string from hash_password().

    Returns:
        True if password matches, False otherwise.
    """
    try:
        parts = hashed.split(":")
        if len(parts) != 5 or parts[0] != "pbkdf2" or parts[1] != "sha256":
            return False
        iterations = int(parts[2])
        salt = bytes.fromhex(parts[3])
        stored_dk = bytes.fromhex(parts[4])
        dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
        return hmac.compare_digest(dk, stored_dk)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# FastAPI dependencies
# ---------------------------------------------------------------------------


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> dict[str, Any]:
    """FastAPI dependency: extract and validate current user from JWT.

    Also accepts legacy X-Admin-Key header as a fallback for backward
    compatibility — returns a synthetic admin payload in that case.

    Args:
        credentials: Bearer token from Authorization header.
        x_admin_key: Legacy API key from X-Admin-Key header.

    Returns:
        Token payload dict with sub, role, municipality_id.

    Raises:
        HTTPException: 401 if no valid auth provided.
    """
    # Try JWT Bearer first
    if credentials and credentials.credentials:
        payload = verify_token(credentials.credentials)
        if payload:
            return payload

    # Legacy API key fallback
    if x_admin_key and settings.ADMIN_API_KEY and x_admin_key == settings.ADMIN_API_KEY:
        return {
            "sub": "legacy-api-key",
            "role": "admin",
            "municipality_id": None,
            "exp": 9999999999,
        }

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated. Provide a Bearer token or X-Admin-Key header.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_admin(
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """FastAPI dependency: require admin or municipality_admin role.

    Args:
        user: Current user payload from get_current_user.

    Returns:
        User payload if authorized.

    Raises:
        HTTPException: 403 if insufficient role.
    """
    if user.get("role") not in {"admin", "municipality_admin"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin role required.",
        )
    return user


def require_superadmin(
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    """FastAPI dependency: require superadmin role.

    Args:
        user: Current user payload from get_current_user.

    Returns:
        User payload if authorized.

    Raises:
        HTTPException: 403 if not superadmin.
    """
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin role required.",
        )
    return user
