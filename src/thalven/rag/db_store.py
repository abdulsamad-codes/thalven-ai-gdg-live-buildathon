"""Async PostgreSQL + pgvector store enforcing transaction-scoped SET LOCAL RLS."""

from __future__ import annotations

from typing import Any

from thalven.rag.embedder import EmbeddedChunk
from thalven.rag.retrieval import TenantScope, apply_rls_scope_async


class TenantVectorStore:
    """Database access layer wrapping psycopg connections with mandatory RLS transactions."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def upsert_document_chunks(
        self,
        conn: Any,
        scope: TenantScope,
        title: str,
        source_uri: str,
        chunks: list[EmbeddedChunk],
        metadata: dict[str, Any] | None = None,
    ) -> int:
        """Insert embedded chunks inside an RLS-scoped transaction."""
        import json

        meta_json = json.dumps(metadata or {})
        inserted = 0
        async with conn.transaction():
            await apply_rls_scope_async(conn, scope)
            async with conn.cursor() as cur:
                for chunk in chunks:
                    await cur.execute(
                        """
                        INSERT INTO enterprise_documents (
                            tenant_id, owner_user_id, clearance_level, title,
                            source_uri, chunk_index, content,
                            embedding_768, embedding_3072, metadata
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector, %s::vector, %s::jsonb)
                        """,
                        (
                            scope.tenant_id,
                            scope.user_id,
                            scope.clearance_level,
                            title,
                            source_uri,
                            chunk.chunk_index,
                            chunk.content,
                            str(chunk.embedding_768),
                            str(chunk.embedding_3072),
                            meta_json,
                        ),
                    )
                    inserted += 1
        return inserted

    async def hybrid_search(
        self,
        conn: Any,
        scope: TenantScope,
        query_text: str,
        query_vec_768: list[float],
        query_vec_3072: list[float],
        match_limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Execute two-stage MRL + tsvector RRF search under transaction-scoped RLS."""
        capped_limit = max(1, min(match_limit, 20))
        async with conn.transaction():
            await apply_rls_scope_async(conn, scope)
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    WITH stage1_vector AS (
                        SELECT id,
                               ROW_NUMBER() OVER (ORDER BY embedding_768 <=> %s::vector) AS vec_rank
                        FROM enterprise_documents
                        ORDER BY embedding_768 <=> %s::vector
                        LIMIT 40
                    ),
                    lexical AS (
                        SELECT id,
                               ROW_NUMBER() OVER (
                                   ORDER BY ts_rank_cd(content_tsv, plainto_tsquery('english', %s)) DESC
                               ) AS lex_rank
                        FROM enterprise_documents
                        WHERE content_tsv @@ plainto_tsquery('english', %s)
                        LIMIT 40
                    ),
                    candidates AS (
                        SELECT COALESCE(v.id, l.id) AS id,
                               COALESCE(1.0 / (60 + v.vec_rank), 0.0)
                               + COALESCE(1.0 / (60 + l.lex_rank), 0.0) AS rrf_score
                        FROM stage1_vector v
                        FULL OUTER JOIN lexical l ON v.id = l.id
                    )
                    SELECT d.id, d.title, d.source_uri, d.chunk_index, d.content,
                           (1.0 - (d.embedding_3072 <=> %s::vector)) AS cosine_3072,
                           c.rrf_score
                    FROM candidates c
                    JOIN enterprise_documents d ON d.id = c.id
                    ORDER BY cosine_3072 DESC, c.rrf_score DESC
                    LIMIT %s
                    """,
                    (
                        str(query_vec_768),
                        str(query_vec_768),
                        query_text,
                        query_text,
                        str(query_vec_3072),
                        capped_limit,
                    ),
                )
                rows = await cur.fetchall()
                return [
                    {
                        "id": r[0],
                        "title": r[1],
                        "source_uri": r[2],
                        "chunk_index": r[3],
                        "content": r[4],
                        "cosine_3072": float(r[5]),
                        "rrf_score": float(r[6]),
                    }
                    for r in rows
                ]
