"""Zero-friction SQLite + FTS5 + offline hash-embedding RBAC store & audit logger."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path
from typing import Any

from thalven.rag.retrieval import reciprocal_rank_fusion

VALID_ROLES = ("public", "student", "faculty", "admin")
_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def deterministic_hash_embedding(text: str, dims: int = 128) -> list[float]:
    """Deterministic L2-normalized embedding fallback when GEMINI_API_KEY is unset."""
    vec = [0.0] * dims
    tokens = re.findall(r"[a-z0-9_]+", text.lower())
    if not tokens:
        return vec
    for tok in tokens:
        digest = hashlib.sha256(tok.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dims
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm > 0 else vec


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def _parse_frontmatter(raw_text: str, fallback_id: str) -> tuple[str, str, list[str], str]:
    match = _FRONTMATTER_RE.match(raw_text)
    if not match:
        return fallback_id, fallback_id, ["public"], raw_text
    meta_block = match.group(1)
    body = raw_text[match.end() :]
    doc_id = fallback_id
    title = fallback_id
    roles = ["public"]
    for line in meta_block.splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if k == "doc_id":
            doc_id = v.strip('"\'')
        elif k == "title":
            title = v.strip('"\'')
        elif k == "allowed_roles":
            try:
                parsed = json.loads(v)
                if isinstance(parsed, list):
                    roles = [str(r) for r in parsed if r in VALID_ROLES]
            except json.JSONDecodeError:
                pass
    return doc_id, title, roles or ["public"], body


def chunk_semantic_chars(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    """Split text into ~500-char overlapping chunks."""
    cleaned = text.strip()
    if not cleaned:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + chunk_size)
        chunks.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks


class LocalRBACStore:
    """SQLite + FTS5 + cosine vector store enforcing database-level RBAC before reranking."""

    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._db_path = str(db_path)
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        cur = self._conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                allowed_roles TEXT NOT NULL,
                source_name TEXT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS chunks (
                rowid_id INTEGER PRIMARY KEY AUTOINCREMENT,
                chunk_id TEXT UNIQUE NOT NULL,
                doc_id TEXT NOT NULL,
                title TEXT NOT NULL,
                page INTEGER NOT NULL DEFAULT 1,
                chunk_index INTEGER NOT NULL,
                allowed_roles TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding TEXT NOT NULL
            );
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                chunk_id UNINDEXED,
                content
            );
            CREATE TABLE IF NOT EXISTS audit_logs (
                request_id TEXT PRIMARY KEY,
                timestamp TEXT NOT NULL,
                role TEXT NOT NULL,
                input_guard_passed INTEGER NOT NULL,
                retrieved_chunk_ids TEXT NOT NULL,
                blocked_injection_chunks TEXT NOT NULL,
                tools_invoked TEXT NOT NULL,
                output_guard_passed INTEGER NOT NULL,
                latency_ms REAL NOT NULL
            );
            """
        )
        self._conn.commit()

    def ingest_text(
        self,
        doc_id: str,
        title: str,
        content: str,
        allowed_roles: list[str],
        source_name: str = "upload",
        page: int = 1,
    ) -> int:
        roles = [r for r in allowed_roles if r in VALID_ROLES] or ["public"]
        roles_json = json.dumps(roles)
        cur = self._conn.cursor()
        cur.execute(
            """
            INSERT INTO documents (doc_id, title, allowed_roles, source_name)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(doc_id) DO UPDATE SET
                title=excluded.title,
                allowed_roles=excluded.allowed_roles,
                source_name=excluded.source_name
            """,
            (doc_id, title, roles_json, source_name),
        )
        # Remove old chunks for idempotent re-seeding
        old = cur.execute("SELECT chunk_id FROM chunks WHERE doc_id = ?", (doc_id,)).fetchall()
        for row in old:
            cur.execute("DELETE FROM chunks_fts WHERE chunk_id = ?", (row["chunk_id"],))
        cur.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))

        pieces = chunk_semantic_chars(content)
        for idx, piece in enumerate(pieces):
            chunk_id = f"{doc_id}:p{page}:c{idx}"
            emb = json.dumps(deterministic_hash_embedding(piece))
            cur.execute(
                """
                INSERT INTO chunks (chunk_id, doc_id, title, page, chunk_index, allowed_roles, content, embedding)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (chunk_id, doc_id, title, page, idx, roles_json, piece, emb),
            )
            cur.execute(
                "INSERT INTO chunks_fts (chunk_id, content) VALUES (?, ?)",
                (chunk_id, piece),
            )
        self._conn.commit()
        return len(pieces)

    def seed_sample_docs(self, sample_dir: str | Path) -> int:
        """Seed all markdown files from sample_docs/ idempotently."""
        total = 0
        for md_path in sorted(Path(sample_dir).glob("*.md")):
            raw = md_path.read_text(encoding="utf-8")
            doc_id, title, roles, body = _parse_frontmatter(raw, md_path.stem)
            total += self.ingest_text(
                doc_id=doc_id,
                title=title,
                content=body,
                allowed_roles=roles,
                source_name=md_path.name,
                page=1,
            )
        return total

    def list_documents(self, role: str) -> list[dict[str, Any]]:
        """List all documents showing whether each is unlocked or restricted for `role`."""
        rows = self._conn.execute(
            "SELECT doc_id, title, allowed_roles, source_name FROM documents ORDER BY doc_id"
        ).fetchall()
        docs: list[dict[str, Any]] = []
        for r in rows:
            allowed = json.loads(r["allowed_roles"])
            docs.append({
                "doc_id": r["doc_id"],
                "title": r["title"],
                "source_name": r["source_name"],
                "allowed_roles": allowed,
                "unlocked": role in allowed,
            })
        return docs

    def hybrid_search(self, query: str, role: str, match_limit: int = 5) -> list[dict[str, Any]]:
        """Storage-layer RBAC filter BEFORE dense + FTS5 RRF reranking."""
        if role not in VALID_ROLES:
            return []
        role_like = f'%"{role}"%'
        authorized_rows = self._conn.execute(
            """
            SELECT rowid_id, chunk_id, doc_id, title, page, content, embedding
            FROM chunks
            WHERE allowed_roles LIKE ?
            """,
            (role_like,),
        ).fetchall()
        if not authorized_rows:
            return []

        by_id: dict[int, dict[str, Any]] = {}
        q_vec = deterministic_hash_embedding(query)
        vec_scored: list[tuple[int, float]] = []
        for r in authorized_rows:
            rid = int(r["rowid_id"])
            item = {
                "rowid_id": rid,
                "chunk_id": r["chunk_id"],
                "doc_id": r["doc_id"],
                "title": r["title"],
                "page": int(r["page"]),
                "content": r["content"],
            }
            by_id[rid] = item
            vec_scored.append((rid, _cosine(q_vec, json.loads(r["embedding"]))))
        vec_ranked = [rid for rid, _ in sorted(vec_scored, key=lambda x: x[1], reverse=True)]

        # FTS5 lexical search joined strictly against RBAC-filtered chunks
        terms = [t for t in re.findall(r"[A-Za-z0-9_]+", query) if len(t) > 1]
        lex_ranked: list[int] = []
        if terms:
            fts_query = " OR ".join(terms[:8])
            lex_rows = self._conn.execute(
                """
                SELECT c.rowid_id
                FROM chunks_fts f
                JOIN chunks c ON c.chunk_id = f.chunk_id
                WHERE chunks_fts MATCH ? AND c.allowed_roles LIKE ?
                ORDER BY bm25(chunks_fts)
                LIMIT 20
                """,
                (fts_query, role_like),
            ).fetchall()
            lex_ranked = [int(r["rowid_id"]) for r in lex_rows]

        fused = reciprocal_rank_fusion(vec_ranked, lex_ranked, k=60)
        return [by_id[rid] for rid, _ in fused[:match_limit] if rid in by_id]

    def log_audit(self, entry: dict[str, Any]) -> None:
        self._conn.execute(
            """
            INSERT INTO audit_logs (
                request_id, timestamp, role, input_guard_passed,
                retrieved_chunk_ids, blocked_injection_chunks,
                tools_invoked, output_guard_passed, latency_ms
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                entry["request_id"],
                entry["timestamp"],
                entry["role"],
                1 if entry["input_guard_passed"] else 0,
                json.dumps(entry["retrieved_chunk_ids"]),
                json.dumps(entry["blocked_injection_chunks"]),
                json.dumps(entry["tools_invoked"]),
                1 if entry["output_guard_passed"] else 0,
                float(entry["latency_ms"]),
            ),
        )
        self._conn.commit()

    def get_audit_logs(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?",
            (max(1, min(limit, 200)),),
        ).fetchall()
        return [
            {
                "request_id": r["request_id"],
                "timestamp": r["timestamp"],
                "role": r["role"],
                "input_guard_passed": bool(r["input_guard_passed"]),
                "retrieved_chunk_ids": json.loads(r["retrieved_chunk_ids"]),
                "blocked_injection_chunks": json.loads(r["blocked_injection_chunks"]),
                "tools_invoked": json.loads(r["tools_invoked"]),
                "output_guard_passed": bool(r["output_guard_passed"]),
                "latency_ms": float(r["latency_ms"]),
            }
            for r in rows
        ]
