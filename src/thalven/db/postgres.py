"""PostgreSQL + pgvector repository for GitLab Handbook ingestion and retrieval."""

from __future__ import annotations

import json
from contextlib import contextmanager
from threading import RLock
from typing import Any, Iterator, Sequence

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from thalven.auth.tokens import Identity, ROLE_CLASSIFICATIONS
from thalven.db.session import tenant_transaction
from thalven.schemas import ChunkRecord, DocumentRecord


class PostgresRepository:
    """Use a pooled-login member of thalvin_app; schema must be migrated separately."""

    def __init__(self, database_url: str | None = None, *, connection: Any | None = None) -> None:
        if connection is not None:
            self._conn = connection
            self._owns_connection = False
        else:
            if not database_url or not database_url.startswith(("postgresql://", "postgres://")):
                raise ValueError("PostgresRepository requires a PostgreSQL DSN.")
            self._conn = psycopg.connect(database_url, autocommit=True)
            self._owns_connection = True
        self._lock = RLock()
        register_vector(self._conn)

    @contextmanager
    def _scoped_transaction(self, identity: Identity, *, readonly: bool = False) -> Iterator[Any]:
        """Serialize use of this synchronous connection and bind claims for one transaction."""
        with self._lock:
            with tenant_transaction(self._conn, identity, readonly=readonly) as connection:
                yield connection

    def find_document_by_hash(self, tenant_id: str, content_hash: str, department: str = "Unclassified") -> dict[str, Any] | None:
        identity = Identity(tenant_id, "handbook-ingestion", "admin", "dedupe", department)
        with self._scoped_transaction(identity, readonly=True):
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
        with self._scoped_transaction(identity):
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
        with self._scoped_transaction(identity, readonly=True):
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

    def hybrid_search(
        self, identity: Identity, query_text: str, query_embedding: Sequence[float], *, limit: int = 5,
        candidate_k: int = 40, rrf_k: int = 60,
    ) -> list[dict[str, Any]]:
        """Fuse authorized HNSW cosine and PostgreSQL tsvector ranks using RRF."""
        if not query_text.strip() or not 1 <= limit <= 20 or not 1 <= candidate_k <= 100:
            return []
        if len(query_embedding) != 768:
            raise ValueError("The Handbook PostgreSQL index requires 768-dimensional embeddings.")
        if rrf_k <= 0:
            raise ValueError("RRF smoothing constant must be positive.")
        allowed = sorted(ROLE_CLASSIFICATIONS[identity.role])
        vector = Vector([float(value) for value in query_embedding])
        predicate = """c.tenant_id=%s AND d.tenant_id=%s AND c.department=%s AND d.department=%s
            AND %s=ANY(c.allowed_roles) AND %s=ANY(d.allowed_roles)
            AND c.classification=ANY(%s) AND d.classification=ANY(%s)"""
        sql_query = f"""WITH q AS (
              SELECT %s::vector AS embedding, plainto_tsquery('english', %s) AS tsq
            ), vector_ranked AS (
              SELECT c.id, ROW_NUMBER() OVER (ORDER BY c.embedding <=> q.embedding) AS rank
              FROM document_chunks c JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
              CROSS JOIN q
              WHERE {predicate} AND c.embedding IS NOT NULL
              ORDER BY c.embedding <=> q.embedding LIMIT %s
            ), lexical_ranked AS (
              SELECT c.id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.search_tsv, q.tsq) DESC) AS rank
              FROM document_chunks c JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
              CROSS JOIN q
              WHERE {predicate} AND c.search_tsv @@ q.tsq
              ORDER BY ts_rank_cd(c.search_tsv, q.tsq) DESC LIMIT %s
            ), fused AS (
              SELECT id, SUM(1.0 / (%s + rank)) AS rrf_score FROM (
                SELECT id, rank FROM vector_ranked UNION ALL SELECT id, rank FROM lexical_ranked
              ) ranked GROUP BY id
            )
            SELECT c.id AS chunk_id,c.document_id,c.tenant_id,c.department,c.chunk_index,c.section_heading,
                   c.page_number,c.content,d.title,d.metadata,
                   d.metadata->>'source_path' AS source_path,d.metadata->>'source_url' AS source_url,
                   fused.rrf_score
            FROM fused JOIN document_chunks c ON c.id=fused.id
            JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
            WHERE {predicate}
            ORDER BY fused.rrf_score DESC,c.id LIMIT %s"""
        auth_params: list[Any] = [identity.tenant_id, identity.tenant_id, identity.department, identity.department,
                                  identity.role, identity.role, allowed, allowed]
        params = [vector, query_text, *auth_params, candidate_k, *auth_params, candidate_k, rrf_k,
                  *auth_params, limit]
        with self._scoped_transaction(identity, readonly=True):
            rows = self._conn.execute(sql_query, params).fetchall()
        names = ("chunk_id", "document_id", "tenant_id", "department", "chunk_index", "section_heading",
                 "page_number", "content", "title", "metadata", "source_path", "source_url", "rrf_score")
        return [dict(zip(names, row, strict=True)) for row in rows]

    def close(self) -> None:
        if self._owns_connection:
            with self._lock:
                self._conn.close()
