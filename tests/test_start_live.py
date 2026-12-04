"""The live launcher rejects a healthy-but-stale web container."""

from __future__ import annotations

from urllib.error import HTTPError

from scripts import start_live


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
