"""Iteration 1 tenant isolation, role policy, token, and schema verification."""

from __future__ import annotations

from pathlib import Path

import pytest

from thalven.auth.tokens import Identity, TokenError, create_access_token, decode_access_token
from thalven.db.sqlite import SQLiteRepository
from thalven.schemas import AuditLogEntry, ChunkRecord, DocumentRecord


ROOT = Path(__file__).resolve().parents[1]


def _document(tenant: str, doc_id: str, classification: str, roles: list[str]) -> tuple[DocumentRecord, list[ChunkRecord]]:
    doc = DocumentRecord(
        id=doc_id, tenant_id=tenant, title=f"{classification.title()} handbook", source_type="seed",
        classification=classification, allowed_roles=roles, content_hash=f"hash-{doc_id}", created_by="seed-admin",
    )
    chunk = ChunkRecord(
        id=f"{doc_id}:0", document_id=doc_id, tenant_id=tenant, chunk_index=0, page_number=1,
        content=f"This is the {classification} access handbook for {tenant}.",
        classification=classification, allowed_roles=roles,
    )
    return doc, [chunk]


def test_sqlite_schema_fts_role_and_tenant_isolation(tmp_path: Path) -> None:
    db = SQLiteRepository(f"sqlite:///{tmp_path / 'rls.db'}")
    try:
        for args in (
            ("acme-corp", "acme-public", "public", ["employee", "manager", "admin", "auditor"]),
            ("acme-corp", "acme-confidential", "confidential", ["manager", "admin"]),
            ("acme-corp", "acme-restricted", "restricted", ["admin"]),
            ("globex-inc", "globex-public", "public", ["employee", "manager", "admin", "auditor"]),
        ):
            document, chunks = _document(*args)
            db.insert_document(document, chunks)

        employee = Identity("acme-corp", "alice", "employee", "session-a")
        employee_hits = db.query_authorized_chunks("access handbook", employee)
        assert [item["document_id"] for item in employee_hits] == ["acme-public"]
        assert all(item["tenant_id"] == "acme-corp" for item in employee_hits)

        manager = Identity("acme-corp", "mira", "manager", "session-m")
        manager_hits = db.query_authorized_chunks("access handbook", manager)
        assert {item["document_id"] for item in manager_hits} == {"acme-public", "acme-confidential"}

        admin = Identity("acme-corp", "root", "admin", "session-root")
        assert {item["document_id"] for item in db.query_authorized_chunks("access handbook", admin)} == {
            "acme-public", "acme-confidential", "acme-restricted"
        }

        assert db._conn.execute("SELECT count(*) FROM chunks_fts").fetchone()[0] == 4
        assert db.delete_document("acme-public", "acme-corp") is True
        assert db._conn.execute("SELECT count(*) FROM chunks_fts WHERE chunk_id='acme-public:0'").fetchone()[0] == 0
    finally:
        db.close()


def test_audit_logs_are_tenant_scoped_and_role_restricted(tmp_path: Path) -> None:
    db = SQLiteRepository(f"sqlite:///{tmp_path / 'audit.db'}")
    try:
        entry = AuditLogEntry(
            trace_id="trace-a", tenant_id="acme-corp", user_id="alice", role="employee",
            action="chat", decision="allowed",
        )
        db.write_audit_log(entry)
        auditor = Identity("acme-corp", "auditor-1", "auditor", "session-auditor")
        assert len(db.read_audit_logs(auditor)) == 1
        other_tenant_admin = Identity("globex-inc", "admin-2", "admin", "session-admin")
        assert db.read_audit_logs(other_tenant_admin) == []
        with pytest.raises(PermissionError):
            db.read_audit_logs(Identity("acme-corp", "worker", "employee", "session-worker"))
    finally:
        db.close()


def test_signed_demo_identity_token_is_verified_and_tamper_evident() -> None:
    token = create_access_token(
        tenant_id="acme-corp", user_id="alice", role="employee", secret="x" * 40,
    )
    identity = decode_access_token(token, "x" * 40)
    assert (identity.tenant_id, identity.user_id, identity.role) == ("acme-corp", "alice", "employee")
    with pytest.raises(TokenError):
        decode_access_token(token, "y" * 40)
    with pytest.raises(ValueError):
        create_access_token(tenant_id="x", user_id="y", role="employee", secret="", expires_in=0)


def test_postgres_migration_forces_rls_and_uses_non_bypass_roles() -> None:
    migration = (ROOT / "migrations" / "001_init.sql").read_text(encoding="utf-8")
    assert "CREATE ROLE thalvin_app NOLOGIN NOSUPERUSER" in migration
    assert "NOBYPASSRLS" in migration
    for table in ("documents", "document_chunks", "audit_logs"):
        assert f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY" in migration
        assert f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY" in migration
    assert "app.current_tenant_id" in migration
    assert "app.current_role" in migration
