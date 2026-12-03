"""Mint fixed Engineering and Finance identities for a local judge demo."""

from __future__ import annotations

import argparse

from thalven.auth.tokens import create_access_token
from thalven.settings import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Print signed, department-scoped local demo tokens (never prints the signing key).",
    )
    parser.add_argument("--expires-in", type=int, default=3600, help="Token lifetime in seconds (maximum 86400).")
    args = parser.parse_args()
    settings = get_settings()
    if settings.app_env not in {"development", "demo", "test"}:
        parser.error("Demo token minting is disabled outside development/demo environments.")
    secret = settings.jwt_secret_key.get_secret_value()
    if len(secret) < 32:
        parser.error("JWT_SECRET_KEY must contain at least 32 characters.")
    if not 1 <= args.expires_in <= 86400:
        parser.error("--expires-in must be between 1 and 86400 seconds.")

    for department in ("Engineering", "Finance"):
        token = create_access_token(
            tenant_id=settings.demo_tenant_id,
            user_id=f"{settings.demo_user_id}-{department.casefold()}",
            role="employee",
            department=department,
            secret=secret,
            expires_in=args.expires_in,
        )
        print(f"{department}: {token}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
