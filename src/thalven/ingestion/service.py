"""Tenant-bound ingestion orchestration with hashing, chunking, and embedding."""

from __future__ import annotations

import hashlib
import uuid
from typing import Sequence

from thalven.auth.tokens import Identity
from thalven.db.sqlite import SQLiteRepository
from thalven.ingestion.chunking import chunk_pages
from thalven.ingestion.embeddings import EmbeddingProvider
from thalven.ingestion.parsers import OCRHook, parse_document
from thalven.schemas import ChunkRecord, DocumentRecord, EnterpriseRole


def ingest_document_bytes(
    repository: SQLiteRepository,
    identity: Identity,
    filename: str,
    data: bytes,
    embedder: EmbeddingProvider,
    *,
    classification: str = "internal",
    allowed_roles: Sequence[EnterpriseRole] | None = None,
    max_bytes: int = 10 * 1024 * 1024,
    ocr_hook: OCRHook | None = None,
) -> dict[str, object]:
    """Parse, tenant-deduplicate, chunk, embed, and persist one uploaded document."""
    if not data:
        raise ValueError("Uploaded document is empty.")
    if len(data) > max_bytes:
        raise ValueError("Uploaded document exceeds the configured size limit.")
    if not identity.can_access(classification, [identity.role]):
        raise PermissionError("Caller cannot create documents at this classification.")
    roles = list(dict.fromkeys(allowed_roles or [identity.role]))
    if identity.role not in roles:
        raise PermissionError("Uploader role must be included in the document's allowed roles.")

    digest = hashlib.sha256(data).hexdigest()
    existing = repository.find_document_by_hash(identity.tenant_id, digest, identity.department)
    if existing:
        return {"document_id": existing["id"], "tenant_id": identity.tenant_id,
                "chunks_indexed": 0, "deduplicated": True}

    pages = parse_document(filename, data, ocr_hook=ocr_hook)
    chunks = chunk_pages(pages)
    if not chunks:
        raise ValueError("No extractable text was found in the uploaded document.")
    vectors = embedder.embed([chunk.content for chunk in chunks])
    if len(vectors) != len(chunks) or any(len(vector) != embedder.dimension for vector in vectors):
        raise ValueError("Embedding provider returned a mismatched vector count or dimension.")

    document_id = f"doc_{uuid.uuid4().hex}"
    doc = DocumentRecord(
        id=document_id, tenant_id=identity.tenant_id, title=filename, source_type="upload",
        classification=classification, allowed_roles=roles, content_hash=digest,
        metadata={"file_extension": filename.rsplit(".", 1)[-1].lower()}, created_by=identity.user_id,
    )
    records = [ChunkRecord(
        id=f"{document_id}:{chunk.chunk_index}", document_id=document_id, tenant_id=identity.tenant_id,
        chunk_index=chunk.chunk_index, section_heading=chunk.section_heading,
        page_number=chunk.page_number, content=chunk.content, classification=classification,
        allowed_roles=roles, embedding=vector,
    ) for chunk, vector in zip(chunks, vectors, strict=True)]
    repository.insert_document(doc, records)
    return {"document_id": document_id, "tenant_id": identity.tenant_id,
            "chunks_indexed": len(records), "deduplicated": False}
