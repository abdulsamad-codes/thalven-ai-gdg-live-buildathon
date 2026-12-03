"""PostgreSQL + pgvector repository for GitLab Handbook ingestion and retrieval."""

from __future__ import annotations

import json
from typing import Any, Sequence

import psycopg
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from thalven.auth.tokens import Identity, ROLE_CLASSIFICATIONS
from thalven.db.session import tenant_transaction
from thalven.schemas import ChunkRecord, DocumentRecord


class PostgresRepository:
    """Use a pooled-login member of thalvin_app; schema must be migrated separately."""

    def __init__(self, database_url: str) -> None:
        if not database_url.startswith(("postgresql://", "postgres://")):
            raise ValueError("PostgresRepository requires a PostgreSQL DSN.")
        self._conn = psycopg.connect(database_url, autocommit=True)
        register_vector(self._conn)

    def find_document_by_hash(self, tenant_id: str, content_hash: str, department: str = "Unclassified") -> dict[str, Any] | None:
        identity = Identity(tenant_id, "handbook-ingestion", "admin", "dedupe", department)
        with tenant_transaction(self._conn, identity, readonly=True):
            row = self._conn.execute(
                "SELECT id,title,source_type,classification,content_hash,created_at FROM documents WHERE tenant_id=%s AND department=%s AND content_hash=%s",
                (tenant_id, department, content_hash),
            ).fetchone()
        if row is None:
            return None
        columns = ("id", "title", "source_type", "classification", "content_hash", "created_at")
        return dict(zip(columns, row, strict=True))

    def insert_document(self, document: DocumentRecord, chunks: Sequence[ChunkRecord]) -> None:
        identity = Identity(document.tenant_id, document.created_by, "admin", "ingest", document.department)
        with tenant_transaction(self._conn, identity):
            self._conn.execute(
                "INSERT INTO tenants(id,name) VALUES(%s,%s) ON CONFLICT(id) DO NOTHING",
                (document.tenant_id, document.tenant_id),
            )
            self._conn.execute(
                """INSERT INTO documents(id,tenant_id,title,source_type,department,classification,allowed_roles,
                   content_hash,metadata,created_by,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (document.id, document.tenant_id, document.title, document.source_type, document.department,
                 document.classification, document.allowed_roles, document.content_hash,
                 Jsonb(document.metadata), document.created_by, document.created_at),
            )
            for chunk in chunks:
                self._conn.execute(
                    """INSERT INTO document_chunks(id,document_id,tenant_id,department,chunk_index,section_heading,
                       page_number,content,classification,allowed_roles,embedding,metadata,created_at)
                       VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (chunk.id, chunk.document_id, chunk.tenant_id, chunk.department, chunk.chunk_index,
                     chunk.section_heading, chunk.page_number, chunk.content, chunk.classification,
                     chunk.allowed_roles, chunk.embedding or None, Jsonb(chunk.metadata), chunk.created_at),
                )

    def authorized_candidate_chunks(self, identity: Identity, limit: int = 200) -> list[dict[str, Any]]:
        allowed = sorted(ROLE_CLASSIFICATIONS[identity.role])
        with tenant_transaction(self._conn, identity, readonly=True):
            rows = self._conn.execute(
                """SELECT c.id,c.document_id,c.tenant_id,c.department,c.chunk_index,c.section_heading,c.page_number,
                          c.content,c.classification,c.allowed_roles,c.embedding,c.metadata,d.title,d.source_type
                   FROM document_chunks c JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
                   WHERE c.tenant_id=%s AND c.department=%s AND d.department=%s
                     AND %s = ANY(c.allowed_roles) AND %s = ANY(d.allowed_roles)
                     AND c.classification = ANY(%s) AND d.classification = ANY(%s)
                   LIMIT %s""",
                (identity.tenant_id, identity.department, identity.department, identity.role, identity.role,
                 allowed, allowed, min(max(limit, 1), 1000)),
            ).fetchall()
        names = ("id", "document_id", "tenant_id", "department", "chunk_index", "section_heading", "page_number",
                 "content", "classification", "allowed_roles", "embedding", "metadata", "title", "source_type")
        return [dict(zip(names, row, strict=True)) for row in rows]

    def close(self) -> None:
        self._conn.close()
