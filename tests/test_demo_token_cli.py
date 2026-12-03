"""Tests for local demo token minting without exposing the signing secret."""

from __future__ import annotations

import sys

from pydantic import SecretStr

from scripts import mint_demo_tokens
from thalven.auth.tokens import decode_access_token
from thalven.settings import Settings


def test_minter_emits_fixed_signed_departments_without_secret(monkeypatch, capsys) -> None:
    secret = "cli-signing-secret-that-is-not-output"
    settings = Settings(
        app_env="demo", jwt_secret_key=SecretStr(secret), demo_tenant_id="tenant-demo",
        demo_user_id="judge", demo_department="Engineering",
    )
    monkeypatch.setattr(mint_demo_tokens, "get_settings", lambda: settings)
    monkeypatch.setattr(sys, "argv", ["mint_demo_tokens.py", "--expires-in", "120"])

    assert mint_demo_tokens.main() == 0
    output = capsys.readouterr().out
    assert secret not in output
    tokens = [line.split(": ", maxsplit=1)[1] for line in output.strip().splitlines()]
    identities = [decode_access_token(token, secret) for token in tokens]
    assert [identity.department for identity in identities] == ["Engineering", "Finance"]
    assert all(identity.role == "employee" for identity in identities)
