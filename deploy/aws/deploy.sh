#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="$ROOT/deploy/aws/docker-compose.prod.yml"
ENV_FILE="$ROOT/.env"
cd "$ROOT"

fail() { printf 'ERROR: %s\n' "$1" >&2; exit 1; }

[[ -f "$ENV_FILE" ]] || fail "Missing .env. Copy .env.example to .env and configure deployment values."
command -v docker >/dev/null 2>&1 || fail "Docker is required."
docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 is required."
command -v python3 >/dev/null 2>&1 || fail "Python 3 is required to validate .env without printing secrets."
command -v curl >/dev/null 2>&1 || fail "curl is required for the post-deployment smoke checks."

# Parse only required values for validation; never source .env as shell code or echo values.
python3 - "$ENV_FILE" <<'PY'
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

path = Path(sys.argv[1])
values: dict[str, str] = {}
for raw in path.read_text(encoding="utf-8").splitlines():
    line = raw.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    key, value = line.split("=", 1)
    values[key.strip()] = value.strip().strip("\"'")

required = (
    "POSTGRES_DSN", "MCP_POSTGRES_DSN", "MIGRATOR_POSTGRES_DSN",
    "DB_APP_USER", "DB_APP_PASSWORD", "DB_MCP_USER", "DB_MCP_PASSWORD",
    "POSTGRES_ADMIN_PASSWORD", "MCP_BEARER_TOKEN", "SESSION_SIGNING_SECRET",
    "GEMINI_API_KEY",
)
missing = [key for key in required if not values.get(key, "").strip()]
if missing:
    print("Missing or empty required .env keys: " + ", ".join(missing), file=sys.stderr)
    raise SystemExit(2)
if values.get("DB_APP_USER") != "thalven_app" or values.get("DB_MCP_USER") != "thalven_readonly":
    print("DB_APP_USER must be thalven_app and DB_MCP_USER must be thalven_readonly.", file=sys.stderr)
    raise SystemExit(2)
for key in ("DB_APP_PASSWORD", "DB_MCP_PASSWORD", "POSTGRES_ADMIN_PASSWORD",
            "MCP_BEARER_TOKEN", "SESSION_SIGNING_SECRET"):
    if len(values[key]) < 32 or re.search(r"replace[-_ ]with|change[-_ ]me|localdevpassword", values[key], re.I):
        print(f"{key} must be replaced with a unique value of at least 32 characters.", file=sys.stderr)
        raise SystemExit(2)
for key in ("POSTGRES_DSN", "MCP_POSTGRES_DSN", "MIGRATOR_POSTGRES_DSN"):
    if not values[key].startswith(("postgresql://", "postgres://")):
        print(f"{key} must be a PostgreSQL DSN.", file=sys.stderr)
        raise SystemExit(2)
expected_users = {"POSTGRES_DSN": "thalven_app", "MCP_POSTGRES_DSN": "thalven_readonly"}
expected_passwords = {"POSTGRES_DSN": "DB_APP_PASSWORD", "MCP_POSTGRES_DSN": "DB_MCP_PASSWORD"}
for key, username in expected_users.items():
    parsed = urlsplit(values[key])
    if (parsed.hostname != "postgres" or parsed.username != username
            or parsed.password != values[expected_passwords[key]]):
        print(f"{key} must use Docker host 'postgres' and user '{username}'.", file=sys.stderr)
        raise SystemExit(2)
admin = urlsplit(values["MIGRATOR_POSTGRES_DSN"])
admin_user = values.get("POSTGRES_ADMIN_USER", "postgres")
if (admin.hostname != "postgres" or admin.username != admin_user
        or admin.password != values["POSTGRES_ADMIN_PASSWORD"]):
    print("MIGRATOR_POSTGRES_DSN must match the configured PostgreSQL admin credentials and service host.", file=sys.stderr)
    raise SystemExit(2)
print("Environment validation passed (secret values hidden).")
PY

compose=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
printf 'Starting PostgreSQL + pgvector...\n'
"${compose[@]}" up -d postgres

ready=false
for attempt in $(seq 1 60); do
  if "${compose[@]}" exec -T postgres sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"' >/dev/null 2>&1; then
    ready=true
    break
  fi
  sleep 2
done
[[ "$ready" == true ]] || fail "PostgreSQL did not become healthy within 120 seconds."

printf 'Applying idempotent schema migrations...\n'
for migration in "$ROOT/migrations/001_init.sql" "$ROOT/migrations/002_auth_users.sql"; do
  [[ -f "$migration" ]] || fail "Required migration is missing: ${migration##*/}"
  "${compose[@]}" exec -T postgres sh -c 'exec psql "$MIGRATOR_POSTGRES_DSN" -v ON_ERROR_STOP=1' < "$migration"
done

printf 'Provisioning restricted application and broker database roles...\n'
"${compose[@]}" exec -T postgres sh -c 'exec psql "$MIGRATOR_POSTGRES_DSN" -v ON_ERROR_STOP=1' <<'SQL'
\getenv app_user DB_APP_USER
\getenv app_password DB_APP_PASSWORD
\getenv mcp_user DB_MCP_USER
\getenv mcp_password DB_MCP_PASSWORD
SELECT format('ALTER ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS PASSWORD %L', :'app_user', :'app_password') \gexec
SELECT format('ALTER ROLE %I LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS PASSWORD %L', :'mcp_user', :'mcp_password') \gexec
SQL

rls_query="SELECT (SELECT count(*)=4 AND bool_and(c.relforcerowsecurity) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relname IN ('tenants','documents','document_chunks','audit_logs'))::text || '|' || (SELECT rolsuper::text FROM pg_roles WHERE rolname='thalven_app') || '|' || (SELECT rolbypassrls::text FROM pg_roles WHERE rolname='thalven_app') || '|' || (SELECT rolcanlogin::text FROM pg_roles WHERE rolname='thalven_app') || '|' || (SELECT rolsuper::text FROM pg_roles WHERE rolname='thalven_readonly') || '|' || (SELECT rolbypassrls::text FROM pg_roles WHERE rolname='thalven_readonly') || '|' || (SELECT rolcanlogin::text FROM pg_roles WHERE rolname='thalven_readonly')"
rls_state="$("${compose[@]}" exec -T postgres sh -c 'exec psql "$MIGRATOR_POSTGRES_DSN" -At -v ON_ERROR_STOP=1 -c "$1"' _ "$rls_query" | tr -d '\r')"
[[ "$rls_state" == "true|false|false|true|false|false|true" ]] || fail "RLS verification failed (expected FORCE RLS plus LOGIN, NOSUPERUSER, and NOBYPASSRLS runtime roles)."
printf 'Forced RLS and restricted LOGIN role checks passed.\n'

printf 'Building and starting the web app and signed MCP broker...\n'
"${compose[@]}" up -d --build mcp-broker web

chunk_count="$("${compose[@]}" exec -T postgres sh -c 'exec psql "$MIGRATOR_POSTGRES_DSN" -At -v ON_ERROR_STOP=1 -c "SELECT count(*) FROM document_chunks"' | tr -d '\r')"
if [[ "$chunk_count" == "0" ]]; then
  source_dir="$ROOT/sample_docs/handbook-source"
  if [[ -d "$source_dir" ]]; then
    printf 'Index is empty; ingesting the stratified handbook sample...\n'
    "${compose[@]}" run --rm --no-deps \
      -v "$source_dir:/app/sample_docs/handbook-source:ro" \
      web python scripts/ingest_handbook.py --source /app/sample_docs/handbook-source --limit 12
  else
    printf 'Index is empty and sample_docs/handbook-source is absent; skipping ingestion.\n' >&2
  fi
else
  printf 'Reusing existing index (%s chunks).\n' "$chunk_count"
fi

app_port="$(python3 - "$ENV_FILE" <<'PY'
import sys
from pathlib import Path
values = {}
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
print(values.get("APP_PORT", "8080"))
PY
)"
[[ "$app_port" =~ ^[0-9]{1,5}$ ]] || fail "APP_PORT must be a numeric port."
(( app_port >= 1 && app_port <= 65535 )) || fail "APP_PORT must be between 1 and 65535."
base_url="http://127.0.0.1:${app_port}"

deadline=$((SECONDS + 90))
while (( SECONDS < deadline )); do
  login_status="$(curl --silent --output /dev/null --write-out '%{http_code}' "$base_url/login" || true)"
  if [[ "$login_status" == "200" ]]; then break; fi
  sleep 2
done
[[ "${login_status:-}" == "200" ]] || fail "GET /login did not return HTTP 200."
workspace_status="$(curl --silent --output /dev/null --write-out '%{http_code}' "$base_url/workspace" || true)"
[[ "$workspace_status" == "303" ]] || fail "Unauthenticated GET /workspace should redirect with HTTP 303 (got ${workspace_status:-no response})."

printf 'Smoke checks passed: /login=200, unauthenticated /workspace=303.\n'
printf 'READY: http://localhost:%s/login\n' "$app_port"
