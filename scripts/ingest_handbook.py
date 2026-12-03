"""CLI for stratified local GitLab Handbook ingestion."""

from __future__ import annotations

import argparse
from pathlib import Path

from thalven.db.postgres import PostgresRepository
from thalven.db.sqlite import SQLiteRepository
from thalven.ingestion.embeddings import OfflineHashEmbedder
from thalven.ingestion.handbook import ingest_handbook


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest a stratified GitLab Handbook sample.")
    parser.add_argument("--source", type=Path, default=Path("sample_docs/handbook-source"))
    parser.add_argument("--limit", type=int, default=50, help="Maximum Markdown files per department (default: 50).")
    parser.add_argument("--full", action="store_true", help="Ingest every supported handbook Markdown/PDF file.")
    parser.add_argument("--database-url", default="sqlite:///./thalven.db")
    args = parser.parse_args()
    repository = (SQLiteRepository(args.database_url) if args.database_url.startswith("sqlite:///")
                  else PostgresRepository(args.database_url))
    try:
        result = ingest_handbook(repository, args.source, OfflineHashEmbedder(), limit=args.limit, full=args.full)
        print(" ".join(f"{key}={value}" for key, value in result.items()))
    finally:
        repository.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
