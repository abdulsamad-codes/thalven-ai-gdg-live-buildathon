"""Authenticated MCP boundary for department-isolated handbook retrieval."""

from __future__ import annotations

import os
import logging
import hmac
import time
from typing import Any

from thalven.auth.tokens import Identity, TokenError, decode_access_token
from thalven.db.postgres import PostgresRepository
from thalven.ingestion.embeddings import EmbeddingProvider, EmbeddingQuotaExceeded

logger = logging.getLogger(__name__)


class IdentityAwareHandbookBroker:
    """Expose fixed read-only retrieval; identity is verified from HTTP auth, never tool args."""

    def __init__(self, repository: PostgresRepository, embedder: EmbeddingProvider, token_secret: str,
                 service_token: str = "") -> None:
        if len(token_secret) < 32:
            raise ValueError("The identity broker requires a signing secret of at least 32 characters.")
        self.repository = repository
        self.embedder = embedder
        self.token_secret = token_secret
        self.service_token = service_token

    def identity_from_authorization(self, authorization: str | None) -> Identity:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.casefold() != "bearer" or not token.strip():
            raise TokenError("A signed bearer identity token is required.")
        return decode_access_token(token.strip(), self.token_secret)

    def search(self, authorization: str | None, query_text: str,
               service_token: str | None = None) -> dict[str, Any]:
        """Embed and search within claims recovered from the signed bearer token."""
        if not query_text.strip() or len(query_text) > 12000:
            return {"results": [], "_diagnostics": {"abstain_reason": "invalid_or_empty_query"}}
        if self.service_token and not hmac.compare_digest(service_token or "", self.service_token):
            return {"results": [], "_diagnostics": {"abstain_reason": "invalid_broker_service_token"}}
        identity = self.identity_from_authorization(authorization)
        started = time.perf_counter()
        embed_started = time.perf_counter()
        try:
            vectors = self.embedder.embed([query_text])
        except EmbeddingQuotaExceeded:
            elapsed_ms = (time.perf_counter() - started) * 1000
            return {"results": [], "_diagnostics": {
                "retrieval_ms": elapsed_ms, "embedding_ms": elapsed_ms, "postgres_ms": 0.0,
                "embedding_mode": "local", "abstain_reason": "embedding_quota_fallback_failed",
            }}
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.warning("MCP handbook embedding failed (%s)", type(exc).__name__)
            return {"results": [], "_diagnostics": {
                "retrieval_ms": elapsed_ms, "embedding_ms": elapsed_ms, "postgres_ms": 0.0,
                "embedding_mode": self._embedding_mode(), "abstain_reason": "query_embedding_error",
            }}
        embedding_ms = (time.perf_counter() - embed_started) * 1000
        if len(vectors) != 1 or len(vectors[0]) != self.embedder.dimension:
            logger.error("MCP handbook embedding returned an invalid vector shape")
            return {"results": [], "_diagnostics": {
                "retrieval_ms": (time.perf_counter() - started) * 1000, "embedding_ms": embedding_ms,
                "postgres_ms": 0.0, "embedding_mode": self._embedding_mode(),
                "abstain_reason": "invalid_query_embedding",
            }}
        postgres_started = time.perf_counter()
        try:
            rows = self.repository.hybrid_search(identity, query_text, vectors[0], limit=5)
        except Exception as exc:
            postgres_ms = (time.perf_counter() - postgres_started) * 1000
            logger.warning("MCP handbook PostgreSQL/RLS search failed (%s)", type(exc).__name__)
            return {"results": [], "_diagnostics": {
                "retrieval_ms": (time.perf_counter() - started) * 1000, "embedding_ms": embedding_ms,
                "postgres_ms": postgres_ms, "embedding_mode": self._embedding_mode(),
                "abstain_reason": "postgresql_retrieval_error",
            }}
        postgres_ms = (time.perf_counter() - postgres_started) * 1000
        results = []
        for row in rows:
            results.append({
                "chunk_id": row["chunk_id"], "title": row["title"],
                "section_heading": row["section_heading"], "page_number": row["page_number"],
                "content": row["content"], "department": row["department"],
                "source_path": row["source_path"], "source_url": row["source_url"],
                "rrf_score": float(row["rrf_score"]),
            })
        return {"results": results, "_diagnostics": {
            "retrieval_ms": (time.perf_counter() - started) * 1000, "embedding_ms": embedding_ms,
            "postgres_ms": postgres_ms, "embedding_mode": self._embedding_mode(),
            "retrieved_chunks_count": len(results),
            "abstain_reason": "retrieval_returned_zero_chunks" if not results else None,
        }}

    def _embedding_mode(self) -> str:
        if getattr(self.embedder, "used_local_fallback", False) or self.embedder.__class__.__name__ == "OfflineHashEmbedder":
            return "local"
        return "gemini"

    def close(self) -> None:
        """Release persistent database and embedding HTTP clients at process shutdown."""
        self.repository.close()
        close = getattr(self.embedder, "close", None)
        if callable(close):
            close()

    def create_server(self) -> Any:
        """Create an MCP streamable-HTTP server with a single fixed, read-only search tool."""
        from mcp.server.mcpserver import Context, MCPServer

        server = MCPServer(
            name="thalven-handbook-broker",
            instructions="Search authorized handbook passages. Caller identity is taken only from the authenticated HTTP bearer session.",
        )

        def search_handbook(query_text: str, context: Any) -> dict[str, Any]:
            request = context.request_context.request
            headers = getattr(request, "headers", {})
            return self.search(headers.get("authorization"), query_text,
                               headers.get("x-thalven-mcp-token"))

        # MCP inspects the runtime annotation to keep Context out of the model schema.
        search_handbook.__annotations__["context"] = Context
        server.add_tool(
            search_handbook, name="search_handbook",
            description="Search handbook passages authorized for the authenticated caller.",
            structured_output=True,
        )
        return server


def build_identity_aware_handbook_broker(
    database_url: str, token_secret: str, *, gemini_api_key: str = "",
    embedding_model: str = "gemini-embedding-2", embedding_dimension: int = 768,
) -> IdentityAwareHandbookBroker:
    """Use Gemini embeddings when configured and deterministic local vectors otherwise."""
    from thalven.ingestion.embeddings import GeminiEmbeddingProvider, OfflineHashEmbedder

    force_local_embeddings = os.getenv("THALVEN_FORCE_LOCAL_EMBEDDINGS", "").casefold() in {"1", "true", "yes"}
    # The persisted index marker is authoritative. This prevents a stale Compose
    # environment from querying a local-vector index with live Gemini embeddings.
    if not force_local_embeddings and database_url.startswith(("postgresql://", "postgres://")):
        probe = PostgresRepository(database_url)
        try:
            force_local_embeddings = probe.get_embedding_mode() == "offline-hash:768"
        except Exception as exc:
            logger.warning("Could not read handbook embedding mode at broker startup (%s)", type(exc).__name__)
        finally:
            probe.close()
    embedder: EmbeddingProvider = (
        GeminiEmbeddingProvider(gemini_api_key, embedding_model, embedding_dimension)
        if gemini_api_key and not force_local_embeddings else OfflineHashEmbedder(embedding_dimension)
    )
    logger.info("MCP broker embedding mode: %s", "local" if force_local_embeddings or not gemini_api_key else "gemini")
    return IdentityAwareHandbookBroker(
        PostgresRepository(database_url), embedder, token_secret,
        service_token=os.getenv("MCP_BEARER_TOKEN", ""),
    )


def main() -> None:
    """Run the identity-aware Streamable HTTP MCP server on port 5000."""
    import asyncio

    from thalven.settings import get_settings

    settings = get_settings()
    broker = build_identity_aware_handbook_broker(
        settings.database_url, settings.jwt_secret_key.get_secret_value(),
        gemini_api_key=settings.gemini_api_key.get_secret_value(),
        embedding_model=settings.embedding_model, embedding_dimension=settings.embedding_dim,
    )
    server = broker.create_server()
    try:
        port = int(os.getenv("MCP_PORT", "5000"))
        asyncio.run(server.run_streamable_http_async(host="0.0.0.0", port=port, stateless_http=True))
    finally:
        broker.close()


if __name__ == "__main__":
    main()
