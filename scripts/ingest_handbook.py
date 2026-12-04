"""CLI for stratified local GitLab Handbook ingestion."""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from thalven.db.postgres import PostgresRepository
from thalven.db.sqlite import SQLiteRepository
from thalven.ingestion.embeddings import GeminiEmbeddingProvider, OfflineHashEmbedder
from thalven.ingestion.handbook import ingest_handbook
from thalven.settings import get_settings


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest a stratified GitLab Handbook sample.")
    parser.add_argument("--source", type=Path, default=Path("sample_docs/handbook-source"))
    parser.add_argument("--limit", type=int, default=12, help="Maximum Markdown files per department (default: 12).")
    parser.add_argument("--batch-size", type=int, default=25, help="Gemini embedding chunks per request (1-100).")
    parser.add_argument("--batch-pause", type=float, default=0.5,
                        help="Seconds to pause between Gemini embedding batches (default: 0.5).")
    parser.add_argument("--full", action="store_true", help="Ingest every supported handbook Markdown/PDF file.")
    parser.add_argument("--refresh", action="store_true", help="Delete the indexed Handbook corpus before ingesting.")
    parser.add_argument("--database-url", default="sqlite:///./thalven.db")
    parser.add_argument("--offline-embeddings", action="store_true",
                        help="Use deterministic local vectors even when GEMINI_API_KEY is configured.")
    args = parser.parse_args()
    repository = (SQLiteRepository(args.database_url) if args.database_url.startswith("sqlite:///")
                  else PostgresRepository(args.database_url))
    settings = get_settings()
    api_key = settings.gemini_api_key.get_secret_value()
    force_local = os.getenv("THALVEN_FORCE_LOCAL_EMBEDDINGS", "").casefold() in {"1", "true", "yes"}
    use_live_embeddings = bool(api_key) and not args.offline_embeddings and not force_local
    embedder = (GeminiEmbeddingProvider(api_key, settings.embedding_model, settings.embedding_dim,
                                        batch_size=args.batch_size, batch_pause_seconds=args.batch_pause)
                if use_live_embeddings else OfflineHashEmbedder(settings.embedding_dim))
    try:
        desired_mode = (f"{settings.embedding_model}:{settings.embedding_dim}" if use_live_embeddings
                        else f"offline-hash:{settings.embedding_dim}")
        get_mode = getattr(repository, "get_embedding_mode", None)
        existing_mode = get_mode() if callable(get_mode) else None
        refresh = args.refresh or bool(existing_mode and existing_mode != desired_mode)
        set_mode = getattr(repository, "set_embedding_mode", None)
        if refresh and callable(set_mode):
            set_mode(f"building:{desired_mode}")
        result = ingest_handbook(repository, args.source, embedder, limit=args.limit, full=args.full,
                                 refresh=refresh)
        if isinstance(embedder, GeminiEmbeddingProvider) and embedder.used_local_fallback:
            # A quota can be reached after earlier docs used Gemini vectors. Rebuild the
            # complete selected corpus locally so persisted and future query vectors match.
            fallback = OfflineHashEmbedder(768)
            result = ingest_handbook(repository, args.source, fallback, limit=args.limit, full=args.full,
                                     refresh=True)
            result["embedding_fallback"] = 1
            desired_mode = "offline-hash:768"
        if callable(set_mode):
            set_mode(desired_mode)
        print(" ".join(f"{key}={value}" for key, value in result.items()))
    finally:
        close = getattr(embedder, "close", None)
        if callable(close):
            close()
        repository.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
