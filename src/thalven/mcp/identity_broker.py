"""Authenticated MCP boundary for department-isolated handbook retrieval."""

from __future__ import annotations

from typing import Any

from thalven.auth.tokens import Identity, TokenError, decode_access_token
from thalven.db.postgres import PostgresRepository
from thalven.ingestion.embeddings import EmbeddingProvider


class IdentityAwareHandbookBroker:
    """Expose fixed read-only retrieval; identity is verified from HTTP auth, never tool args."""

    def __init__(self, repository: PostgresRepository, embedder: EmbeddingProvider, token_secret: str) -> None:
        if len(token_secret) < 32:
            raise ValueError("The identity broker requires a signing secret of at least 32 characters.")
        self.repository = repository
        self.embedder = embedder
        self.token_secret = token_secret

    def identity_from_authorization(self, authorization: str | None) -> Identity:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.casefold() != "bearer" or not token.strip():
            raise TokenError("A signed bearer identity token is required.")
        return decode_access_token(token.strip(), self.token_secret)

    def search(self, authorization: str | None, query_text: str) -> dict[str, Any]:
        """Embed and search within claims recovered from the signed bearer token."""
        if not query_text.strip() or len(query_text) > 12000:
            return {"results": []}
        identity = self.identity_from_authorization(authorization)
        vectors = self.embedder.embed([query_text])
        if len(vectors) != 1 or len(vectors[0]) != self.embedder.dimension:
            raise ValueError("Embedding provider returned an invalid query vector.")
        rows = self.repository.hybrid_search(identity, query_text, vectors[0], limit=5)
        results = []
        for row in rows:
            results.append({
                "chunk_id": row["chunk_id"], "title": row["title"],
                "section_heading": row["section_heading"], "page_number": row["page_number"],
                "content": row["content"], "department": row["department"],
                "source_path": row["source_path"], "source_url": row["source_url"],
                "rrf_score": float(row["rrf_score"]),
            })
        return {"results": results}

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
            return self.search(headers.get("authorization"), query_text)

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

    embedder: EmbeddingProvider = (
        GeminiEmbeddingProvider(gemini_api_key, embedding_model, embedding_dimension)
        if gemini_api_key else OfflineHashEmbedder(embedding_dimension)
    )
    return IdentityAwareHandbookBroker(PostgresRepository(database_url), embedder, token_secret)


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
    asyncio.run(server.run_streamable_http_async(host="0.0.0.0", port=5000, stateless_http=True))


if __name__ == "__main__":
    main()
