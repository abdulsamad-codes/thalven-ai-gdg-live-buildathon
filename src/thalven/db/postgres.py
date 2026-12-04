"""PostgreSQL + pgvector repository for GitLab Handbook ingestion and retrieval."""

from __future__ import annotations

import json
import re
from contextlib import contextmanager
from typing import Any, Iterator, Sequence

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector
from psycopg.types.json import Jsonb

from thalven.auth.tokens import Identity, ROLE_CLASSIFICATIONS
from thalven.db.session import tenant_transaction
from thalven.schemas import ChunkRecord, DocumentRecord


def _or_tsquery_text(query_text: str) -> str:
    """Build a safe OR tsquery from natural-language terms."""
    terms = re.findall(r"[\w]+", query_text, flags=re.UNICODE)
    return " | ".join(terms)


class PostgresRepository:
    """Use a pooled-login member of thalven_app; schema must be migrated separately."""

    def __init__(self, database_url: str | None = None, *, connection: Any | None = None) -> None:
        if connection is not None:
            self._conn = connection
            self._owns_connection = False
            self._pool = None
        else:
            if not database_url or not database_url.startswith(("postgresql://", "postgres://")):
                raise ValueError("PostgresRepository requires a PostgreSQL DSN.")
            from psycopg_pool import ConnectionPool

            self._conn = None
            self._pool = ConnectionPool(
                conninfo=database_url,
                min_size=1,
                max_size=10,
                timeout=5.0,
                kwargs={"autocommit": True},
                configure=register_vector,
                open=True,
            )
            self._owns_connection = True
            self._pool.wait(timeout=5.0)
        if connection is not None:
            register_vector(self._conn)

    @contextmanager
    def _scoped_transaction(self, identity: Identity, *, readonly: bool = False) -> Iterator[Any]:
        """Serialize use of this synchronous connection and bind claims for one transaction."""
        if self._pool is not None:
            with self._pool.connection(timeout=5.0) as pooled_connection:
                with tenant_transaction(pooled_connection, identity, readonly=readonly) as connection:
                    connection.execute("SET LOCAL statement_timeout = '8000ms'")
                    yield connection
        else:
            with tenant_transaction(self._conn, identity, readonly=readonly) as connection:
                connection.execute("SET LOCAL statement_timeout = '8000ms'")
                yield connection

    def find_document_by_hash(self, tenant_id: str, content_hash: str, department: str = "Unclassified") -> dict[str, Any] | None:
        identity = Identity(tenant_id, "handbook-ingestion", "admin", "dedupe", department)
        with self._scoped_transaction(identity, readonly=True) as conn:
            row = conn.execute(
                "SELECT id,title,source_type,classification,content_hash,created_at FROM documents WHERE tenant_id=%s AND department=%s AND content_hash=%s",
                (tenant_id, department, content_hash),
            ).fetchone()
        if row is None:
            return None
        columns = ("id", "title", "source_type", "classification", "content_hash", "created_at")
        return dict(zip(columns, row, strict=True))

    def insert_document(self, document: DocumentRecord, chunks: Sequence[ChunkRecord]) -> None:
        identity = Identity(document.tenant_id, document.created_by, "admin", "ingest", document.department)
        with self._scoped_transaction(identity) as conn:
            conn.execute(
                "INSERT INTO tenants(id,name) VALUES(%s,%s) ON CONFLICT(id) DO NOTHING",
                (document.tenant_id, document.tenant_id),
            )
            conn.execute(
                """INSERT INTO documents(id,tenant_id,title,source_type,department,classification,allowed_roles,
                   content_hash,metadata,created_by,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (document.id, document.tenant_id, document.title, document.source_type, document.department,
                 document.classification, document.allowed_roles, document.content_hash,
                 Jsonb(document.metadata), document.created_by, document.created_at),
            )
            for chunk in chunks:
                conn.execute(
                    """INSERT INTO document_chunks(id,document_id,tenant_id,department,chunk_index,section_heading,
                       page_number,content,classification,allowed_roles,embedding,metadata,created_at)
                       VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (chunk.id, chunk.document_id, chunk.tenant_id, chunk.department, chunk.chunk_index,
                     chunk.section_heading, chunk.page_number, chunk.content, chunk.classification,
                     chunk.allowed_roles, chunk.embedding or None, Jsonb(chunk.metadata), chunk.created_at),
                )

    def authorized_candidate_chunks(self, identity: Identity, limit: int = 200) -> list[dict[str, Any]]:
        allowed = sorted(ROLE_CLASSIFICATIONS[identity.role])
        with self._scoped_transaction(identity, readonly=True) as conn:
            rows = conn.execute(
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

    def quick_prompt_sources(self, identity: Identity, limit: int = 3) -> list[dict[str, str]]:
        """Return a few authorized heading/title pairs for evidence-based quick prompts."""
        allowed = sorted(ROLE_CLASSIFICATIONS[identity.role])
        with self._scoped_transaction(identity, readonly=True) as conn:
            rows = conn.execute(
                """SELECT c.section_heading,d.title,d.metadata->>'source_path' AS source_path
                   FROM document_chunks c JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
                   WHERE c.tenant_id=%s AND d.tenant_id=%s AND c.department=%s AND d.department=%s
                     AND %s=ANY(c.allowed_roles) AND %s=ANY(d.allowed_roles)
                     AND c.classification=ANY(%s) AND d.classification=ANY(%s)
                   GROUP BY c.section_heading,d.title,d.metadata->>'source_path'
                   ORDER BY d.title,c.section_heading LIMIT %s""",
                (identity.tenant_id, identity.tenant_id, identity.department, identity.department,
                 identity.role, identity.role, allowed, allowed, min(max(limit, 1), 100)),
            ).fetchall()
        return [{"heading": str(row[0] or ""), "title": str(row[1] or "Handbook section"),
                 "source_path": str(row[2] or "")} for row in rows]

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
        predicate = """c.tenant_id=%s AND d.tenant_id=%s
            AND lower(c.department)=lower(%s) AND lower(d.department)=lower(%s)
            AND %s=ANY(c.allowed_roles) AND %s=ANY(d.allowed_roles)
            AND c.classification=ANY(%s) AND d.classification=ANY(%s)"""
        sql_query = f"""WITH q AS (
              SELECT %s::vector AS embedding, to_tsquery('english', %s) AS tsq
            ), vector_ranked AS (
              SELECT c.id, ROW_NUMBER() OVER (ORDER BY c.embedding <=> q.embedding,c.id) AS rank
              FROM document_chunks c JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
              CROSS JOIN q
              WHERE {predicate} AND c.embedding IS NOT NULL
              ORDER BY c.embedding <=> q.embedding,c.id LIMIT %s
            ), lexical_ranked AS (
              SELECT c.id, ROW_NUMBER() OVER (ORDER BY ts_rank_cd(c.search_tsv, q.tsq) DESC,c.id) AS rank
              FROM document_chunks c JOIN documents d ON d.id=c.document_id AND d.tenant_id=c.tenant_id
              CROSS JOIN q
              WHERE {predicate} AND q.tsq <> ''::tsquery AND c.search_tsv @@ q.tsq
              ORDER BY ts_rank_cd(c.search_tsv, q.tsq) DESC,c.id LIMIT %s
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
        params = [vector, _or_tsquery_text(query_text), *auth_params, candidate_k, *auth_params, candidate_k, rrf_k,
                  *auth_params, limit]
        with self._scoped_transaction(identity, readonly=True) as conn:
            rows = conn.execute(sql_query, params).fetchall()
        names = ("chunk_id", "document_id", "tenant_id", "department", "chunk_index", "section_heading",
                 "page_number", "content", "title", "metadata", "source_path", "source_url", "rrf_score")
        return [dict(zip(names, row, strict=True)) for row in rows]

    def list_authorized_documents(self, identity: Identity) -> list[dict[str, Any]]:
        """List only current-department handbook documents under forced RLS."""
        allowed = sorted(ROLE_CLASSIFICATIONS[identity.role])
        with self._scoped_transaction(identity, readonly=True) as conn:
            rows = conn.execute(
                """SELECT d.id,d.title,d.department,d.source_type,d.metadata,
                          count(c.id)::integer AS chunk_count
                   FROM documents d LEFT JOIN document_chunks c
                     ON c.document_id=d.id AND c.tenant_id=d.tenant_id AND c.department=d.department
                   WHERE d.tenant_id=%s AND d.department=%s AND %s=ANY(d.allowed_roles)
                     AND d.classification=ANY(%s)
                   GROUP BY d.id ORDER BY d.title,d.id LIMIT 500""",
                (identity.tenant_id, identity.department, identity.role, allowed),
            ).fetchall()
        return [{
            "id": row[0], "title": row[1], "department": row[2], "source_type": row[3],
            "metadata": row[4], "chunk_count": row[5],
        } for row in rows]

    def delete_handbook_documents(self, tenant_id: str) -> int:
        """Delete only this tenant's Handbook corpus under department-scoped RLS transactions."""
        deleted = 0
        for department in ("Engineering", "Finance", "Legal", "People", "Security", "Unclassified"):
            identity = Identity(tenant_id, "handbook-ingestion", "admin", "refresh", department)
            with self._scoped_transaction(identity) as conn:
                chunk_result = conn.execute(
                    "DELETE FROM document_chunks WHERE tenant_id=%s AND department=%s "
                    "AND document_id IN (SELECT id FROM documents WHERE tenant_id=%s AND department=%s "
                    "AND source_type='gitlab_handbook')",
                    (tenant_id, department, tenant_id, department),
                )
                conn.execute(
                    "DELETE FROM documents WHERE tenant_id=%s AND department=%s AND source_type='gitlab_handbook'",
                    (tenant_id, department),
                )
                deleted += max(chunk_result.rowcount, 0)
        return deleted

    def get_embedding_mode(self) -> str | None:
        if self._pool is not None:
            with self._pool.connection() as conn:
                row = conn.execute(
                    "SELECT value FROM thalven_metadata WHERE key='handbook_embedding_mode'"
                ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT value FROM thalven_metadata WHERE key='handbook_embedding_mode'"
            ).fetchone()
        return str(row[0]) if row else None

    def set_embedding_mode(self, mode: str) -> None:
        if self._pool is not None:
            with self._pool.connection() as conn:
                conn.execute(
                    "INSERT INTO thalven_metadata(key,value) VALUES('handbook_embedding_mode',%s) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=now()",
                    (mode,),
                )
        else:
            self._conn.execute(
                "INSERT INTO thalven_metadata(key,value) VALUES('handbook_embedding_mode',%s) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=now()",
                (mode,),
            )

    def list_guardrail_events(self, identity: Identity, limit: int = 50) -> list[dict[str, Any]]:
        """Read sanitized guardrail events for this department; PostgreSQL RLS remains active."""
        with self._scoped_transaction(identity, readonly=True) as conn:
            rows = conn.execute(
                """SELECT decision,guardrail_layer,created_at FROM audit_logs
                   WHERE tenant_id=%s AND department=%s AND action='guardrail_event'
                   ORDER BY created_at DESC LIMIT %s""",
                (identity.tenant_id, identity.department, min(max(limit, 1), 100)),
            ).fetchall()
        return [{"event": row[0], "layer": row[1],
                 "occurred_at": int(row[2].timestamp())} for row in rows]

    def write_audit_log(self, entry: Any) -> None:
        """Persist a redacted audit event through the caller-bound RLS transaction."""
        department = str(entry.metadata.get("department", "Unclassified"))
        identity = Identity(entry.tenant_id, entry.user_id, entry.role, entry.trace_id, department)
        with self._scoped_transaction(identity) as conn:
            conn.execute(
                """INSERT INTO audit_logs(trace_id,tenant_id,user_id,role,department,channel,action,
                   guardrail_layer,decision,reason,metadata,created_at)
                   VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (entry.trace_id, entry.tenant_id, entry.user_id, entry.role, department, entry.channel,
                 entry.action, entry.guardrail_layer, entry.decision, entry.reason, Jsonb(entry.metadata),
                 entry.created_at),
            )

    def close(self) -> None:
        if self._owns_connection and self._pool is not None:
            self._pool.close()
