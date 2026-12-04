"""SQLite/FTS5 fallback with the same tenant, role, and classification filters."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from threading import RLock
from typing import Any

from thalven.auth.tokens import Identity, ROLE_CLASSIFICATIONS
from thalven.schemas import AuditLogEntry, ChunkRecord, DocumentRecord


class SQLiteRepository:
    """Durable local adapter; authorization predicates run before lexical ranking."""

    def __init__(self, database_url: str = "sqlite:///./thalven.db") -> None:
        if not database_url.startswith("sqlite:///"):
            raise ValueError("SQLiteRepository requires a sqlite:/// DATABASE_URL.")
        raw_path = database_url.removeprefix("sqlite:///")
        self.path = raw_path or ":memory:"
        if self.path != ":memory:":
            Path(self.path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._lock = RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys=ON")
        self.initialize()

    def initialize(self) -> None:
        with self._lock, self._conn:
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tenants (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL REFERENCES tenants(id),
                    title TEXT NOT NULL, source_type TEXT NOT NULL, department TEXT NOT NULL DEFAULT 'Unclassified', classification TEXT NOT NULL,
                    allowed_roles_json TEXT NOT NULL, content_hash TEXT NOT NULL DEFAULT '',
                    metadata_json TEXT NOT NULL DEFAULT '{}', created_by TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_documents_tenant ON documents(tenant_id);
                DROP INDEX IF EXISTS idx_documents_tenant_hash;
                CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_tenant_hash
                    ON documents(tenant_id, department, content_hash) WHERE content_hash <> '';
                CREATE TABLE IF NOT EXISTS document_chunks (
                    id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    tenant_id TEXT NOT NULL, department TEXT NOT NULL DEFAULT 'Unclassified', chunk_index INTEGER NOT NULL, section_heading TEXT NOT NULL DEFAULT '',
                    page_number INTEGER NOT NULL, content TEXT NOT NULL, classification TEXT NOT NULL,
                    allowed_roles_json TEXT NOT NULL, embedding_json TEXT NOT NULL DEFAULT '[]',
                    search_tsv TEXT NOT NULL DEFAULT '', metadata_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL,
                    UNIQUE(document_id, chunk_index)
                );
                CREATE INDEX IF NOT EXISTS idx_chunks_tenant ON document_chunks(tenant_id);
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(chunk_id UNINDEXED, content, title);
                CREATE TRIGGER IF NOT EXISTS chunks_fts_insert AFTER INSERT ON document_chunks BEGIN
                    INSERT INTO chunks_fts(chunk_id, content, title)
                    VALUES (new.id, new.content, COALESCE((SELECT title FROM documents WHERE id=new.document_id), ''));
                END;
                CREATE TRIGGER IF NOT EXISTS chunks_fts_delete AFTER DELETE ON document_chunks BEGIN
                    DELETE FROM chunks_fts WHERE chunk_id=old.id;
                END;
                CREATE TRIGGER IF NOT EXISTS chunks_fts_update AFTER UPDATE ON document_chunks BEGIN
                    DELETE FROM chunks_fts WHERE chunk_id=old.id;
                    INSERT INTO chunks_fts(chunk_id, content, title)
                    VALUES (new.id, new.content, COALESCE((SELECT title FROM documents WHERE id=new.document_id), ''));
                END;
                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, trace_id TEXT NOT NULL, tenant_id TEXT NOT NULL,
                    user_id TEXT NOT NULL, role TEXT NOT NULL, channel TEXT NOT NULL, action TEXT NOT NULL,
                    guardrail_layer TEXT NOT NULL, decision TEXT NOT NULL, reason TEXT NOT NULL,
                    metadata_json TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_audit_tenant_time ON audit_logs(tenant_id, created_at DESC);
                CREATE TABLE IF NOT EXISTS thalven_metadata (
                    key TEXT PRIMARY KEY, value TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

    def add_tenant(self, tenant_id: str, name: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO tenants(id,name,created_at) VALUES(?,?,datetime('now')) ON CONFLICT(id) DO UPDATE SET name=excluded.name",
                (tenant_id, name),
            )

    def insert_document(self, document: DocumentRecord, chunks: list[ChunkRecord]) -> None:
        if any(c.document_id != document.id or c.tenant_id != document.tenant_id for c in chunks):
            raise ValueError("Every chunk must belong to the inserted document and tenant.")
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO tenants(id,name,created_at) VALUES(?,?,?) ON CONFLICT(id) DO NOTHING",
                (document.tenant_id, document.tenant_id, document.created_at.isoformat()),
            )
            self._conn.execute(
                """INSERT INTO documents(id,tenant_id,title,source_type,department,classification,allowed_roles_json,
                   content_hash,metadata_json,created_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (document.id, document.tenant_id, document.title, document.source_type, document.department, document.classification,
                 json.dumps(document.allowed_roles), document.content_hash, json.dumps(document.metadata),
                 document.created_by, document.created_at.isoformat()),
            )
            for chunk in chunks:
                roles = chunk.allowed_roles or document.allowed_roles
                self._conn.execute(
                    """INSERT INTO document_chunks(id,document_id,tenant_id,department,chunk_index,section_heading,page_number,
                       content,classification,allowed_roles_json,embedding_json,search_tsv,metadata_json,created_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (chunk.id, chunk.document_id, chunk.tenant_id, chunk.department, chunk.chunk_index, chunk.section_heading,
                     chunk.page_number, chunk.content, chunk.classification or document.classification,
                     json.dumps(roles), json.dumps(chunk.embedding), chunk.content,
                     json.dumps(chunk.metadata), chunk.created_at.isoformat()),
                )

    def insert_chunk(self, chunk: ChunkRecord) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """INSERT INTO document_chunks(id,document_id,tenant_id,department,chunk_index,section_heading,page_number,
                   content,classification,allowed_roles_json,embedding_json,search_tsv,metadata_json,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (chunk.id, chunk.document_id, chunk.tenant_id, chunk.department, chunk.chunk_index, chunk.section_heading,
                 chunk.page_number, chunk.content, chunk.classification, json.dumps(chunk.allowed_roles),
                 json.dumps(chunk.embedding), chunk.content, json.dumps(chunk.metadata), chunk.created_at.isoformat()),
            )

    def delete_document(self, document_id: str, tenant_id: str) -> bool:
        """Delete one tenant-owned document; foreign-key cascade also updates FTS5 triggers."""
        with self._lock, self._conn:
            cur = self._conn.execute(
                "DELETE FROM documents WHERE id=? AND tenant_id=?", (document_id, tenant_id)
            )
            return cur.rowcount == 1

    def delete_handbook_documents(self, tenant_id: str) -> int:
        """Remove this tenant's indexed Handbook corpus; chunk FTS rows cascade via triggers."""
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM documents WHERE tenant_id=? AND source_type='gitlab_handbook'", (tenant_id,)
            )
            return cursor.rowcount

    def get_embedding_mode(self) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT value FROM thalven_metadata WHERE key='handbook_embedding_mode'"
            ).fetchone()
        return str(row[0]) if row else None

    def set_embedding_mode(self, mode: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO thalven_metadata(key,value,updated_at) VALUES('handbook_embedding_mode',?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP",
                (mode,),
            )

    def query_authorized_chunks(self, query: str, identity: Identity, limit: int = 10) -> list[dict[str, Any]]:
        allowed_classes = sorted(ROLE_CLASSIFICATIONS[identity.role])
        terms = list(dict.fromkeys(re.findall(r"[\w-]+", query, flags=re.UNICODE)))[:12]
        if not terms or limit < 1:
            return []
        fts_query = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)
        class_marks = ",".join("?" for _ in allowed_classes)
        sql = f"""SELECT c.id,c.document_id,c.tenant_id,c.department,c.chunk_index,c.section_heading,c.page_number,c.content,
                         c.classification,c.allowed_roles_json,c.embedding_json,c.metadata_json,d.title,d.source_type,
                         bm25(chunks_fts) AS lexical_rank
                  FROM document_chunks c JOIN documents d ON d.id=c.document_id
                  JOIN chunks_fts ON chunks_fts.chunk_id=c.id
                  WHERE c.tenant_id=? AND d.tenant_id=? AND c.department=? AND d.department=?
                    AND EXISTS (SELECT 1 FROM json_each(c.allowed_roles_json) r WHERE r.value=?)
                    AND EXISTS (SELECT 1 FROM json_each(d.allowed_roles_json) r WHERE r.value=?)
                    AND c.classification IN ({class_marks}) AND d.classification IN ({class_marks})
                    AND chunks_fts MATCH ?
                  ORDER BY lexical_rank ASC LIMIT ?"""
        params: list[Any] = [identity.tenant_id, identity.tenant_id, identity.department, identity.department, identity.role, identity.role,
                             *allowed_classes, *allowed_classes, fts_query, min(limit, 50)]
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [{**dict(row), "allowed_roles": json.loads(row["allowed_roles_json"]),
                 "embedding": json.loads(row["embedding_json"]), "metadata": json.loads(row["metadata_json"])}
                for row in rows]

    def authorized_candidate_chunks(self, identity: Identity, limit: int = 200) -> list[dict[str, Any]]:
        """Return only authorized tenant chunks; callers may rank this bounded result afterward."""
        allowed_classes = sorted(ROLE_CLASSIFICATIONS[identity.role])
        marks = ",".join("?" for _ in allowed_classes)
        sql = f"""SELECT c.id,c.document_id,c.tenant_id,c.department,c.chunk_index,c.section_heading,c.page_number,c.content,
                         c.classification,c.allowed_roles_json,c.embedding_json,c.metadata_json,d.title,d.source_type
                  FROM document_chunks c JOIN documents d ON d.id=c.document_id
                  WHERE c.tenant_id=? AND d.tenant_id=? AND c.department=? AND d.department=?
                    AND EXISTS (SELECT 1 FROM json_each(c.allowed_roles_json) r WHERE r.value=?)
                    AND EXISTS (SELECT 1 FROM json_each(d.allowed_roles_json) r WHERE r.value=?)
                    AND c.classification IN ({marks}) AND d.classification IN ({marks})
                  ORDER BY d.title,c.chunk_index,c.id LIMIT ?"""
        params: list[Any] = [identity.tenant_id, identity.tenant_id, identity.department, identity.department, identity.role, identity.role,
                             *allowed_classes, *allowed_classes, min(max(limit, 1), 1000)]
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [{**dict(row), "allowed_roles": json.loads(row["allowed_roles_json"]),
                 "embedding": json.loads(row["embedding_json"]), "metadata": json.loads(row["metadata_json"])}
                for row in rows]

    def quick_prompt_sources(self, identity: Identity, limit: int = 3) -> list[dict[str, str]]:
        """Return a few authorized heading/title pairs for evidence-based quick prompts."""
        allowed_classes = sorted(ROLE_CLASSIFICATIONS[identity.role])
        class_marks = ",".join("?" for _ in allowed_classes)
        sql = f"""SELECT c.section_heading,d.title,d.metadata_json,c.metadata_json
                  FROM document_chunks c JOIN documents d ON d.id=c.document_id
                  WHERE c.tenant_id=? AND d.tenant_id=? AND c.department=? AND d.department=?
                    AND EXISTS (SELECT 1 FROM json_each(c.allowed_roles_json) r WHERE r.value=?)
                    AND EXISTS (SELECT 1 FROM json_each(d.allowed_roles_json) r WHERE r.value=?)
                    AND c.classification IN ({class_marks}) AND d.classification IN ({class_marks})
                  GROUP BY c.section_heading,d.title,d.metadata_json
                  ORDER BY d.title,c.section_heading LIMIT ?"""
        params = [identity.tenant_id, identity.tenant_id, identity.department, identity.department,
                  identity.role, identity.role, *allowed_classes, *allowed_classes, min(max(limit, 1), 100)]
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        result: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for row in rows:
            document_metadata = json.loads(row[2])
            chunk_metadata = json.loads(row[3])
            heading, title = str(row[0] or ""), str(row[1] or "Handbook section")
            key = (heading, title)
            if key in seen:
                continue
            seen.add(key)
            result.append({"heading": heading, "title": title,
                           "source_path": str(chunk_metadata.get("source_path", document_metadata.get("source_path", "")))})
        return result

    def find_document_by_hash(self, tenant_id: str, content_hash: str, department: str | None = None) -> dict[str, Any] | None:
        department_clause = " AND department=?" if department is not None else ""
        params = (tenant_id, content_hash, department) if department is not None else (tenant_id, content_hash)
        with self._lock:
            row = self._conn.execute(
                f"SELECT id,title,source_type,classification,content_hash,created_at FROM documents WHERE tenant_id=? AND content_hash=?{department_clause}",
                params,
            ).fetchone()
        return dict(row) if row else None

    def list_authorized_documents(
        self, identity: Identity, source_type: str | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        allowed_classes = sorted(ROLE_CLASSIFICATIONS[identity.role])
        marks = ",".join("?" for _ in allowed_classes)
        sql = f"""SELECT id,tenant_id,title,department,source_type,classification,allowed_roles_json,
                         metadata_json,created_at,
                         (SELECT count(*) FROM document_chunks c WHERE c.document_id=documents.id) AS chunk_count
                  FROM documents WHERE tenant_id=?
                    AND department=?
                    AND EXISTS (SELECT 1 FROM json_each(allowed_roles_json) r WHERE r.value=?)
                    AND classification IN ({marks})
                    AND (? IS NULL OR source_type=?)
                  ORDER BY created_at DESC LIMIT ?"""
        args = [identity.tenant_id, identity.department, identity.role, *allowed_classes, source_type, source_type,
                min(max(limit, 1), 500)]
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [{**dict(row), "metadata": json.loads(row["metadata_json"]),
                 "allowed_roles": json.loads(row["allowed_roles_json"])} for row in rows]

    def list_guardrail_events(self, identity: Identity, limit: int = 50) -> list[dict[str, Any]]:
        """Return only sanitized guardrail events matching this signed user department."""
        with self._lock:
            rows = self._conn.execute(
                """SELECT decision,guardrail_layer,created_at FROM audit_logs
                   WHERE tenant_id=? AND action='guardrail_event'
                     AND json_extract(metadata_json,'$.department')=?
                   ORDER BY created_at DESC LIMIT ?""",
                (identity.tenant_id, identity.department, min(max(limit, 1), 100)),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["event"] = item.pop("decision")
            item["layer"] = item.pop("guardrail_layer")
            item["occurred_at"] = int(datetime.fromisoformat(item.pop("created_at")).timestamp())
            result.append(item)
        return result

    def write_audit_log(self, entry: AuditLogEntry) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """INSERT INTO audit_logs(trace_id,tenant_id,user_id,role,channel,action,guardrail_layer,
                   decision,reason,metadata_json,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (entry.trace_id, entry.tenant_id, entry.user_id, entry.role, entry.channel, entry.action,
                 entry.guardrail_layer, entry.decision, entry.reason, json.dumps(entry.metadata),
                 entry.created_at.isoformat()),
            )

    def read_audit_logs(self, identity: Identity, limit: int = 100) -> list[dict[str, Any]]:
        if identity.role not in ("admin", "auditor"):
            raise PermissionError("Audit logs are restricted to tenant admins and auditors.")
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM audit_logs WHERE tenant_id=? ORDER BY created_at DESC LIMIT ?",
                (identity.tenant_id, min(max(limit, 1), 500)),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["metadata"] = json.loads(item.pop("metadata_json"))
            result.append(item)
        return result

    def close(self) -> None:
        with self._lock:
            self._conn.close()
