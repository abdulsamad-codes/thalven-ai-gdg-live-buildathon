"""The live launcher rejects a healthy-but-stale web container."""

from __future__ import annotations

from urllib.error import HTTPError
from pathlib import Path

from scripts import start_live
from thalven.config import ThalvenConfig
from thalven.settings import Settings


class _Response:
    status = 200

    def __enter__(self) -> _Response:
        return self

    def __exit__(self, *_: object) -> None:
        return None


def test_start_live_recreates_healthy_server_when_release_route_is_missing(monkeypatch) -> None:
    stale_analytics = True
    commands: list[list[str]] = []

    def fake_urlopen(url: str, timeout: int = 2) -> _Response:
        nonlocal stale_analytics
        if url.endswith("/analytics") and stale_analytics:
            stale_analytics = False
            raise HTTPError(url, 404, "missing release route", {}, None)
        return _Response()

    monkeypatch.setattr(start_live, "urlopen", fake_urlopen)
    monkeypatch.setattr(start_live, "_run", lambda command, **_: commands.append(command))

    start_live._ensure_app_container({"APP_ENV": "demo"})

    assert commands == [[
        "docker", "compose", "up", "-d", "--build", "--force-recreate", "thalven-app",
    ]]


def test_start_live_reuses_server_when_all_release_routes_are_available(monkeypatch) -> None:
    commands: list[list[str]] = []
    monkeypatch.setattr(start_live, "urlopen", lambda *_args, **_kwargs: _Response())
    monkeypatch.setattr(start_live, "_run", lambda command, **_: commands.append(command))

    start_live._ensure_app_container({"APP_ENV": "demo"})

    assert commands == []


def test_production_environment_aliases_and_model_overrides(monkeypatch) -> None:
    for name in ("APP_ENV", "DATABASE_URL", "JWT_SECRET_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("POSTGRES_DSN", "postgresql://thalven_app:secret@postgres:5432/thalven_db")
    monkeypatch.setenv("SESSION_SIGNING_SECRET", "s" * 48)
    monkeypatch.setenv("GOOGLE_API_KEY", "google-key-placeholder")
    monkeypatch.setenv("OFFLINE_TEST_MODE", "false")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("LLM_MODEL", "gemini-3.8-flash")
    monkeypatch.setenv("FAST_MODEL", "gemini-3.5-flash-lite")
    settings = Settings(_env_file=None)
    assert settings.app_env == "production"
    assert settings.database_url.startswith("postgresql://thalven_app:")
    assert settings.jwt_secret_key.get_secret_value() == "s" * 48
    assert settings.gemini_api_key.get_secret_value() == "google-key-placeholder"
    assert settings.cookie_secure is True
    config = ThalvenConfig()
    assert config.orchestrator_model == "gemini-3.8-flash"
    assert config.router_model == "gemini-3.5-flash-lite"


def test_aws_deployment_assets_align_with_real_mcp_entrypoint() -> None:
    root = Path(__file__).resolve().parents[1]
    compose = (root / "deploy/aws/docker-compose.prod.yml").read_text(encoding="utf-8")
    script = (root / "deploy/aws/deploy.sh").read_text(encoding="utf-8")
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    ignore = (root / ".dockerignore").read_text(encoding="utf-8")
    assert '"python", "-m", "thalven.mcp.identity_broker"' in compose
    assert "MCP_PORT: \"8080\"" in compose
    assert "MCP_BROKER_URL: ${MCP_BROKER_URL:-http://mcp-broker:8080/mcp}" in compose
    assert '"uvicorn", "thalven.demo:app"' in compose
    assert 'CMD ["uvicorn", "thalven.demo:app"' in dockerfile
    assert "sample_docs/" in ignore and "tests/" in ignore
    assert "NOBYPASSRLS" in script and "relforcerowsecurity" in script
    assert "MIGRATOR_POSTGRES_DSN" in script and "MCP_BEARER_TOKEN" in script
