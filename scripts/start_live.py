"""Start the local PostgreSQL-backed Thalven demo with one command."""

from __future__ import annotations

import os
import argparse
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import quote, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = (ROOT / "migrations/001_init.sql", ROOT / "migrations/002_auth_users.sql")
DEMO_URL = "http://localhost:8080/login"


def _read_dotenv() -> dict[str, str]:
    values: dict[str, str] = {}
    env_file = ROOT / ".env"
    if not env_file.exists():
        return values
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    return values


def _host_database_url(env_values: dict[str, str]) -> str:
    configured = env_values.get("DATABASE_URL", "")
    if configured.startswith(("postgresql://", "postgres://")):
        parts = urlsplit(configured)
        hostname = "127.0.0.1" if parts.hostname in {"postgres", "thalven-postgres"} else parts.hostname
        username = parts.username or "postgres"
        password = quote(parts.password or "", safe="")
        netloc = f"{username}:{password}@{hostname or '127.0.0.1'}:{parts.port or 5432}"
        return urlunsplit((parts.scheme, netloc, parts.path or "/thalven_db", parts.query, parts.fragment))
    password = env_values.get("POSTGRES_ADMIN_PASSWORD", "localdevpassword")
    username = env_values.get("POSTGRES_USER", "postgres")
    database = env_values.get("POSTGRES_DB", "thalven_db")
    return f"postgresql://{quote(username, safe='')}:{quote(password, safe='')}@127.0.0.1:5432/{database}"


def _run(command: list[str], *, input_text: str | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=ROOT, input=input_text, text=True, check=True, env=env)


def _wait_for_postgres() -> None:
    deadline = time.monotonic() + 90
    last_error = "not yet accepting connections"
    while time.monotonic() < deadline:
        try:
            probe = subprocess.run(
                ["docker", "compose", "exec", "-T", "postgres", "pg_isready", "-U", "postgres", "-d", "thalven_db"],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            if probe.returncode == 0:
                return
            last_error = (probe.stderr or probe.stdout).strip() or last_error
        except OSError as exc:
            last_error = str(exc)
        time.sleep(2)
    raise RuntimeError(f"PostgreSQL did not become ready within 90 seconds: {last_error}")


def _apply_migrations() -> None:
    for migration in MIGRATIONS:
        if not migration.is_file():
            raise FileNotFoundError(f"Required migration is missing: {migration}")
        _run(
            ["docker", "compose", "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "thalven_db",
             "-v", "ON_ERROR_STOP=1"],
            input_text=migration.read_text(encoding="utf-8"),
        )


def _ensure_demo_users(database_url: str) -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from thalven.auth.users import UserStore

    store = UserStore(database_url)
    try:
        store.initialize()
        store.seed_demo_accounts()
    finally:
        store.close()


def _chunk_count(database_url: str) -> int:
    import psycopg

    with psycopg.connect(database_url) as conn:
        return int(conn.execute("SELECT count(*) FROM document_chunks").fetchone()[0])


def _embedding_mode(database_url: str) -> str | None:
    import psycopg

    with psycopg.connect(database_url) as conn:
        row = conn.execute(
            "SELECT value FROM thalven_metadata WHERE key='handbook_embedding_mode'"
        ).fetchone()
    return str(row[0]) if row else None


def _daily_embedding_quota_reached(api_key: str) -> bool:
    if not api_key:
        return False
    sys.path.insert(0, str(ROOT / "src"))
    from thalven.ingestion.embeddings import GeminiEmbeddingProvider

    from thalven.settings import get_settings

    settings = get_settings()
    embedder = GeminiEmbeddingProvider(api_key, settings.embedding_model, 768)
    try:
        embedder.embed(["Thalven startup embedding quota check"])
        return embedder.used_local_fallback
    finally:
        embedder.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Start the local Thalven demo and prepare its handbook index.")
    parser.add_argument("--refresh", action="store_true", help="Rebuild the stratified handbook index.")
    args = parser.parse_args()
    env_values = _read_dotenv()
    process_env = os.environ.copy()
    database_url = _host_database_url(env_values)
    process_env["DATABASE_URL"] = database_url
    process_env["MCP_TOOLBOX_URL"] = "http://127.0.0.1:5000/mcp"
    source_path = str(ROOT / "src")
    process_env["PYTHONPATH"] = source_path + (os.pathsep + process_env["PYTHONPATH"] if process_env.get("PYTHONPATH") else "")
    try:
        print("Starting PostgreSQL + pgvector…", flush=True)
        _run(["docker", "compose", "up", "-d", "postgres"], env=process_env)
        _wait_for_postgres()
        print("Applying database migrations and seeding demo accounts…", flush=True)
        _apply_migrations()
        _ensure_demo_users(database_url)
        api_key = env_values.get("GEMINI_API_KEY", "")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is empty in .env; live Gemini synthesis requires it.")
        process_env["GEMINI_API_KEY"] = api_key
        chunk_count = _chunk_count(database_url)
        cached_mode = _embedding_mode(database_url)
        configured_local = env_values.get("THALVEN_FORCE_LOCAL_EMBEDDINGS", "").casefold() in {"1", "true", "yes"}
        if configured_local or (cached_mode == "offline-hash:768" and not args.refresh):
            active_mode = "offline-hash:768"
            quota_exhausted = False
        else:
            quota_exhausted = _daily_embedding_quota_reached(api_key)
            active_mode = "offline-hash:768" if quota_exhausted else "gemini-embedding-2:768"
        process_env["THALVEN_FORCE_LOCAL_EMBEDDINGS"] = "true" if active_mode.startswith("offline-") else "false"

        print("Starting signed MCP broker…", flush=True)
        # Recreate so updated signed secrets and embedding-mode variables are applied.
        _run(["docker", "compose", "up", "-d", "--force-recreate", "mcp-broker"], env=process_env)
        source = ROOT / "sample_docs/handbook-source"
        if not source.is_dir():
            raise FileNotFoundError(f"Handbook checkout is missing: {source}")
        refresh_index = args.refresh or chunk_count == 0 or cached_mode != active_mode
        if refresh_index:
            if quota_exhausted:
                print("Embedding quota is exhausted; refreshing the sample with deterministic local vectors.",
                      flush=True)
            else:
                print(f"Preparing the 12-file-per-department sample ({chunk_count} chunks currently indexed)…",
                      flush=True)
            ingest_args = ["--refresh"]
            if active_mode.startswith("offline-"):
                ingest_args.append("--offline-embeddings")
            _run([sys.executable, "scripts/ingest_handbook.py", "--source", str(source), "--limit", "12",
                  "--database-url", database_url, *ingest_args], env=process_env)
        else:
            print(f"Reusing cached {active_mode} handbook index ({chunk_count} chunks).", flush=True)

        server_env = process_env.copy()
        server_env.setdefault("APP_ENV", "demo")
        # `docker compose up --build` may already have started the app on this port.
        # Reuse a healthy service instead of launching a second Uvicorn that will fail
        # to bind and can otherwise make a stale health response look like our READY.
        try:
            with urlopen("http://127.0.0.1:8080/health", timeout=2) as response:
                if response.status == 200:
                    print(f"READY: Open {DEMO_URL} in Chrome (existing server)", flush=True)
                    return 0
        except Exception:
            pass
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "thalven.demo:app", "--host", "0.0.0.0", "--port", "8080"],
            cwd=ROOT, env=server_env,
        )
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            if server.poll() is not None:
                raise RuntimeError(f"FastAPI server exited during startup with code {server.returncode}.")
            try:
                with urlopen("http://127.0.0.1:8080/health", timeout=2) as response:
                    if response.status == 200:
                        print(f"READY: Open {DEMO_URL} in Chrome", flush=True)
                        try:
                            return server.wait()
                        except KeyboardInterrupt:
                            server.terminate()
                            server.wait(timeout=10)
                            print("Thalven server stopped.", flush=True)
                            return 0
            except Exception:
                time.sleep(1)
        server.terminate()
        server.wait(timeout=10)
        raise RuntimeError("FastAPI did not become healthy within 60 seconds.")
    except KeyboardInterrupt:
        print("Thalven server stopped.", flush=True)
        return 0
    except (OSError, subprocess.CalledProcessError, RuntimeError, FileNotFoundError) as exc:
        print(f"Startup failed: {exc}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
