"""Live PostgreSQL pgvector/RLS integration gate. Requires a disposable admin database."""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import psycopg
import pytest
from pgvector import Vector
from pgvector.psycopg import register_vector

from thalven.auth.tokens import Identity, create_access_token, decode_access_token
from thalven.db.postgres import PostgresRepository

ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "migrations" / "001_init.sql"
DEFAULT_DSN = "postgresql://postgres:localdevpassword@127.0.0.1:5432/postgres"
UNREACHABLE_MARKERS = (
    "connection refused", "timeout expired", "network is unreachable", "no route to host",
    "could not translate host name", "temporary failure in name resolution",
)


def _connect_or_skip() -> psycopg.Connection:
    dsn = os.environ.get("THALVEN_TEST_POSTGRES_DSN", DEFAULT_DSN)
    try:
        return psycopg.connect(dsn, autocommit=True, connect_timeout=3)
    except psycopg.OperationalError as exc:
        message = str(exc).lower()
        if any(marker in message for marker in UNREACHABLE_MARKERS):
            pytest.skip(f"PostgreSQL is unreachable: {exc}")
        # Authentication, database, extension, and privilege failures mean the server is
        # reachable but misconfigured; they are verification failures, not skips.
        raise


def test_live_postgres_department_rls_and_hybrid_retrieval() -> None:
    connection = _connect_or_skip()
    schema = "thalven_i2_" + uuid.uuid4().hex[:12]
    try:
        connection.execute(psycopg.sql.SQL("CREATE SCHEMA {}").format(psycopg.sql.Identifier(schema)))
        connection.execute(psycopg.sql.SQL("SET search_path TO {}, public").format(psycopg.sql.Identifier(schema)))
        connection.execute(MIGRATION.read_text(encoding="utf-8"), prepare=False)
        register_vector(connection)
        connection.execute(psycopg.sql.SQL("GRANT USAGE ON SCHEMA {} TO thalvin_app, thalvin_readonly").format(
            psycopg.sql.Identifier(schema)
        ))

        connection.execute("INSERT INTO tenants(id,name) VALUES(%s,%s)", ("test-tenant", "test-tenant"))
        departments = ("Engineering", "Finance", "Legal")
        for index, department in enumerate(departments):
            document_id = f"doc-{department.lower()}"
            content = f"{department} repository build pipeline handbook guidance"
            metadata = {"source_path": f"content/handbook/{department.lower()}/index.md",
                        "source_url": f"https://handbook.gitlab.com/{department.lower()}/"}
            connection.execute(
                """INSERT INTO documents(id,tenant_id,title,source_type,department,classification,allowed_roles,
                   content_hash,metadata,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (document_id, "test-tenant", department, "gitlab_handbook", department, "internal",
                 ["employee", "admin"], f"hash-{department}", psycopg.types.json.Jsonb(metadata), "seed"),
            )
            vector = [0.0] * 768
            vector[index] = 1.0
            connection.execute(
                """INSERT INTO document_chunks(id,document_id,tenant_id,department,chunk_index,section_heading,
                   page_number,content,classification,allowed_roles,embedding,metadata)
                   VALUES(%s,%s,%s,%s,0,%s,1,%s,'internal',%s,%s,%s)""",
                (f"{document_id}:0", document_id, "test-tenant", department, f"{department} operations",
                 content, ["employee", "admin"], Vector(vector), psycopg.types.json.Jsonb(metadata)),
            )

        # Make the non-superuser runtime role the table owner. FORCE RLS must still apply.
        for table in ("documents", "document_chunks"):
            connection.execute(psycopg.sql.SQL("ALTER TABLE {} OWNER TO thalvin_app").format(
                psycopg.sql.Identifier(table)
            ))
        repository = PostgresRepository(connection=connection)
        signing_secret = "postgres-test-auth-secret-for-users-0123456789"
        engineering = decode_access_token(create_access_token(
            tenant_id="test-tenant", user_id="eng-user", role="employee", department="Engineering",
            secret=signing_secret,
        ), signing_secret)
        results = repository.hybrid_search(
            engineering, "Engineering repository build pipeline", [1.0] + [0.0] * 767,
        )
        assert results, "authorized engineering evidence should be retrieved"
        assert {row["department"] for row in results} == {"Engineering"}
        assert not {"Finance", "Legal"}.intersection(row["department"] for row in results)

        finance = decode_access_token(create_access_token(
            tenant_id="test-tenant", user_id="finance-user", role="employee", department="Finance",
            secret=signing_secret,
        ), signing_secret)
        finance_results = repository.hybrid_search(
            finance, "Finance repository build pipeline", [0.0, 1.0] + [0.0] * 766,
        )
        assert finance_results and {row["department"] for row in finance_results} == {"Finance"}

        # Prove transaction-local department claims isolate each identity and do not stick.
        for department in departments:
            with connection.transaction():
                connection.execute("SET LOCAL ROLE thalvin_app")
                connection.execute("SELECT set_config('app.current_tenant_id', %s, true)", ("test-tenant",))
                connection.execute("SELECT set_config('app.current_role', %s, true)", ("employee",))
                connection.execute("SELECT set_config('app.current_user_id', %s, true)", (department,))
                connection.execute("SELECT set_config('app.current_department', %s, true)", (department,))
                visible = connection.execute(
                    "SELECT department FROM document_chunks ORDER BY department"
                ).fetchall()
                assert visible == [(department,)]
        assert connection.execute(
            "SELECT relforcerowsecurity FROM pg_class WHERE oid=%s::regclass", (f'{schema}.document_chunks',)
        ).fetchone() == (True,)
    finally:
        connection.execute(psycopg.sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(psycopg.sql.Identifier(schema)))
        connection.close()
