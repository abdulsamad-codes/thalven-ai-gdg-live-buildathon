# Deploy Thalven AI to AWS EC2

This deployment uses Docker Compose on an Ubuntu EC2 host. PostgreSQL and the signed MCP broker stay on the private Compose bridge; only the web service publishes a host port.

## 1. Prepare the EC2 host

Use a supported Ubuntu LTS image, install Docker Engine with the Compose v2 plugin, and allow inbound traffic only from the intended users. For an internet-facing production deployment, put the app behind an HTTPS load balancer or reverse proxy. Set `COOKIE_SECURE=true` when HTTPS terminates in front of the app. `COOKIE_SECURE=false` is only for temporary direct-HTTP smoke testing because browsers can send that session cookie over unencrypted HTTP.

Upload/clone the repository into a persistent directory. The local Handbook checkout is intentionally excluded from the Docker build; copy `sample_docs/handbook-source` to the host only if the deployment must perform initial corpus ingestion there.

## 2. Configure secrets

From the repository root:

```bash
cp .env.example .env
chmod 600 .env
```

Edit `.env` on the host. Set strong, unique values for `POSTGRES_ADMIN_PASSWORD`, `DB_APP_PASSWORD`, `DB_MCP_PASSWORD`, `SESSION_SIGNING_SECRET`, and `MCP_BEARER_TOKEN`; use at least 32 random characters for each. Set `GEMINI_API_KEY` and all three PostgreSQL DSNs. The DSN hosts must be the Compose service name `postgres`, and the usernames must be `thalven_app`, `thalven_readonly`, and the migration administrator respectively. Keep the DSN password in sync with its corresponding password variable. Do not paste secret values into tickets or logs.

Generate independent secrets on the host, for example:

```bash
openssl rand -hex 32
```

Configure these production values:

- `ENVIRONMENT=production`
- `OFFLINE_TEST_MODE=false`
- `COOKIE_SECURE=true` behind HTTPS (use `false` only for temporary direct-HTTP testing)
- `APP_PORT=8080` or the host port allowed by the firewall/load balancer
- `MCP_BROKER_URL=http://mcp-broker:8080/mcp`
- Active synthesis/routing/embedding model IDs and `EMBEDDING_DIM=768`

## 3. Deploy and verify

```bash
chmod +x deploy/aws/deploy.sh
./deploy/aws/deploy.sh
```

The script validates required variable names without printing their values, starts PostgreSQL, reapplies idempotent migrations, provisions the restricted login roles, verifies forced RLS and `NOBYPASSRLS`, starts the broker and web app, and indexes the default stratified sample only if the database has no handbook chunks and the source checkout exists.

The script verifies:

- `GET /login` returns HTTP 200.
- Unauthenticated `GET /workspace` returns HTTP 303 to `/login`.

Open `http://<EC2-host-or-load-balancer>:<APP_PORT>/login` after configuring the correct HTTPS/domain setup. A direct EC2 public IP should only be used for short-lived testing; browser session cookies should use `Secure` behind HTTPS.

## 4. Operate and roll back

```bash
docker compose --env-file .env -f deploy/aws/docker-compose.prod.yml ps
docker compose --env-file .env -f deploy/aws/docker-compose.prod.yml logs --tail=100 web mcp-broker postgres
```

Before an application rollback or schema change, take and verify a PostgreSQL backup. The named `pgdata` volume persists across container rebuilds; replacing the code does not roll back migrations or handbook data. To roll back code, restore the previously deployed repository revision, rebuild the images, and rerun the deployment script only after confirming the old app is compatible with the current schema. Do not delete the `pgdata` volume as a routine rollback step.

For a controlled stop:

```bash
docker compose --env-file .env -f deploy/aws/docker-compose.prod.yml down
```
