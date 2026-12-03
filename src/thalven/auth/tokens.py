"""Minimal HS256 JWT implementation using the Python standard library."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from dataclasses import dataclass
from typing import Literal

EnterpriseRole = Literal["admin", "manager", "employee", "auditor"]
CLASSIFICATIONS = ("public", "internal", "confidential", "restricted")
DEPARTMENTS = ("Engineering", "Finance", "Legal", "People", "Security", "Unclassified")
ROLE_CLASSIFICATIONS: dict[EnterpriseRole, frozenset[str]] = {
    "employee": frozenset({"public", "internal"}),
    "manager": frozenset({"public", "internal", "confidential"}),
    "admin": frozenset(CLASSIFICATIONS),
    "auditor": frozenset({"public", "internal"}),
}


@dataclass(frozen=True)
class Identity:
    tenant_id: str
    user_id: str
    role: EnterpriseRole
    session_id: str
    department: str = "Unclassified"

    def can_access(self, classification: str, allowed_roles: list[str] | tuple[str, ...]) -> bool:
        return classification in ROLE_CLASSIFICATIONS[self.role] and self.role in allowed_roles


class TokenError(ValueError):
    """Raised when a signed identity token is invalid or expired."""


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def create_access_token(
    *, tenant_id: str, user_id: str, role: EnterpriseRole, secret: str, expires_in: int = 3600,
    department: str = "Unclassified",
) -> str:
    if not tenant_id or not user_id or role not in ROLE_CLASSIFICATIONS or expires_in <= 0 or department not in DEPARTMENTS:
        raise ValueError("Valid tenant, user, role, and positive expiry are required.")
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "iss": "thalven-ai",
        "sub": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "department": department,
        "session_id": secrets.token_urlsafe(16),
        "iat": now,
        "exp": now + min(expires_in, 86400),
    }
    message = f"{_b64url(json.dumps(header, separators=(',', ':')).encode())}.{_b64url(json.dumps(payload, separators=(',', ':')).encode())}"
    signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).digest()
    return f"{message}.{_b64url(signature)}"


def decode_access_token(token: str, secret: str, *, now: int | None = None) -> Identity:
    try:
        header_part, payload_part, signature_part = token.split(".")
        signed = f"{header_part}.{payload_part}"
        expected = hmac.new(secret.encode(), signed.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(expected, _b64url_decode(signature_part)):
            raise TokenError("Invalid token signature.")
        header = json.loads(_b64url_decode(header_part))
        claims = json.loads(_b64url_decode(payload_part))
        if header != {"alg": "HS256", "typ": "JWT"} or claims.get("iss") != "thalven-ai":
            raise TokenError("Invalid token header or issuer.")
        if int(claims["exp"]) <= (int(time.time()) if now is None else now):
            raise TokenError("Token has expired.")
        role = claims["role"]
        tenant_id, user_id, session_id = claims["tenant_id"], claims["sub"], claims["session_id"]
        if role not in ROLE_CLASSIFICATIONS or not all(isinstance(v, str) and v for v in (tenant_id, user_id, session_id)):
            raise TokenError("Token identity claims are invalid.")
        department = claims.get("department", "Unclassified")
        if not isinstance(department, str) or department not in DEPARTMENTS:
            raise TokenError("Token department claim is invalid.")
        return Identity(tenant_id=tenant_id, user_id=user_id, role=role, session_id=session_id,
                        department=department)
    except TokenError:
        raise
    except (ValueError, TypeError, KeyError, json.JSONDecodeError, base64.binascii.Error) as exc:
        raise TokenError("Malformed token.") from exc
