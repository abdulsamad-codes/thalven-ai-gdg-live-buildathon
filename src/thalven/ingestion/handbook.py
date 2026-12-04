"""Deterministic stratified GitLab Handbook loader with source provenance."""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

from thalven.ingestion.chunking import TextChunk, chunk_pages
from thalven.ingestion.embeddings import EmbeddingProvider
from thalven.ingestion.parsers import parse_document
from thalven.schemas import ChunkRecord, DocumentRecord

DEPARTMENT_PATHS = {
    "Engineering": ("content/handbook/engineering",),
    "Finance": ("content/handbook/finance",),
    "Legal": ("content/handbook/legal",),
    "People": ("content/handbook/people-group", "content/handbook/people-policies"),
    "Security": ("content/handbook/security",),
}
HANDBOOK_URL = "https://handbook.gitlab.com/"


@dataclass(frozen=True)
class HandbookFile:
    path: Path
    department: str
    relative_path: str
    source_url: str


def discover_handbook_files(source: Path) -> dict[str, list[HandbookFile]]:
    """Find only Markdown under the five trusted department roots and PDFs under matching areas."""
    root = Path(source).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Handbook source directory does not exist: {root}")
    selected: dict[str, list[HandbookFile]] = {department: [] for department in DEPARTMENT_PATHS}
    selected["Unclassified"] = []
    classified_paths: set[Path] = set()
    for department, relative_roots in DEPARTMENT_PATHS.items():
        for relative_root in relative_roots:
            directory = root / Path(relative_root)
            if directory.is_dir():
                files = list(_walk_files(directory, {".md"}))
                classified_paths.update(files)
                selected[department].extend(_record(root, department, p) for p in files)
    handbook_root = root / "content/handbook"
    if handbook_root.is_dir():
        selected["Unclassified"].extend(
            _record(root, "Unclassified", p) for p in _walk_files(handbook_root, {".md"})
            if p not in classified_paths
        )
    pdf_root = root / "static/pdfs"
    if pdf_root.is_dir():
        for path in _walk_files(pdf_root, {".pdf"}):
            relative = path.relative_to(root).as_posix().casefold()
            department = "Legal" if relative.startswith("static/pdfs/legal/") else "Unclassified"
            selected[department].append(_record(root, department, path))
    for files in selected.values():
        files.sort(key=lambda item: item.relative_path.casefold())
    return selected


def _record(root: Path, department: str, path: Path) -> HandbookFile:
    relative = path.relative_to(root).as_posix()
    return HandbookFile(path, department, relative, HANDBOOK_URL + quote(relative, safe="/.-_"))


def _walk_files(directory: Path, suffixes: set[str], *, limit: int | None = None) -> Iterable[Path]:
    """Yield files in deterministic path order and stop once an optional cap is met."""
    if not directory.is_dir() or limit == 0:
        return
    yielded = 0
    try:
        scan = os.scandir(directory)
    except OSError:
        return
    with scan:
        for entry in scan:
            path = Path(entry.path)
            try:
                if entry.is_dir(follow_symlinks=False):
                    remaining = None if limit is None else limit - yielded
                    for child in _walk_files(path, suffixes, limit=remaining):
                        yield child
                        yielded += 1
                        if limit is not None and yielded >= limit:
                            return
                elif entry.is_file(follow_symlinks=False) and path.suffix.casefold() in suffixes:
                    yield path
                    yielded += 1
                    if limit is not None and yielded >= limit:
                        return
            except OSError:
                continue


def select_handbook_files(source: Path, *, limit: int = 50, full: bool = False) -> list[HandbookFile]:
    """Select up to limit Markdown files per department plus one representative PDF; --full selects all."""
    if limit < 1:
        raise ValueError("The per-department limit must be positive.")
    root = Path(source).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Handbook source directory does not exist: {root}")
    picked: list[HandbookFile] = []
    classified_roots: list[str] = []
    for department, relative_roots in DEPARTMENT_PATHS.items():
        paths: list[Path] = []
        for relative_root in relative_roots:
            classified_roots.append(relative_root.rstrip("/") + "/")
            remaining = None if full else max(limit - len(paths), 0)
            paths.extend(_walk_files(root / relative_root, {".md"}, limit=remaining))
            if not full and len(paths) >= limit:
                break
        picked.extend(_record(root, department, path) for path in paths)

    if full:
        handbook_root = root / "content/handbook"
        for path in _walk_files(handbook_root, {".md"}):
            relative = path.relative_to(root).as_posix()
            if not any(relative.startswith(prefix) for prefix in classified_roots):
                picked.append(_record(root, "Unclassified", path))

    pdf_root = root / "static/pdfs"
    if full:
        pdfs = _walk_files(pdf_root, {".pdf"})
    else:
        pdfs = _walk_files(pdf_root / "legal", {".pdf"}, limit=1)
    for path in pdfs:
        relative = path.relative_to(root).as_posix()
        department = "Legal" if relative.casefold().startswith("static/pdfs/legal/") else "Unclassified"
        picked.append(_record(root, department, path))
    return picked


def ingest_handbook(
    repository: object,
    source: Path,
    embedder: EmbeddingProvider,
    *,
    limit: int = 50,
    full: bool = False,
    refresh: bool = False,
    tenant_id: str = "gitlab-handbook",
    created_by: str = "handbook-ingestion",
) -> dict[str, int]:
    """Parse, structure-chunk, embed, and persist the selected public handbook corpus."""
    files = select_handbook_files(source, limit=limit, full=full)
    if refresh:
        delete_corpus = getattr(repository, "delete_handbook_documents", None)
        if not callable(delete_corpus):
            raise TypeError("Repository does not support safe Handbook corpus refresh.")
        delete_corpus(tenant_id)
    total_chunks = 0
    pending: list[tuple[DocumentRecord, list[TextChunk]]] = []
    pending_chunk_count = 0

    def flush_pending() -> None:
        nonlocal total_chunks, pending_chunk_count
        if not pending:
            return
        texts = [chunk.content for _, chunks in pending for chunk in chunks]
        vectors = embedder.embed(texts)
        if len(vectors) != len(texts):
            raise ValueError("Embedding provider returned a different number of vectors than chunks.")
        offset = 0
        for document, chunks in pending:
            metadata = document.metadata
            records = [ChunkRecord(
                id=f"{document.id}:{chunk.chunk_index}", document_id=document.id, tenant_id=document.tenant_id,
                department=document.department, chunk_index=chunk.chunk_index,
                section_heading=chunk.section_heading, page_number=chunk.page_number, content=chunk.content,
                classification=document.classification, allowed_roles=document.allowed_roles,
                embedding=vectors[offset + index], metadata=metadata,
            ) for index, chunk in enumerate(chunks)]
            offset += len(chunks)
            repository.insert_document(document, records)
            total_chunks += len(records)
        pending.clear()
        pending_chunk_count = 0

    for item in files:
        data = item.path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        document_id = "handbook_" + digest[:32]
        if repository.find_document_by_hash(tenant_id, digest, item.department):
            continue
        pages = parse_document(item.path.name, data)
        chunks = chunk_pages(pages)
        if not chunks:
            continue
        metadata = {"source_path": item.relative_path, "source_url": item.source_url,
                    "department": item.department, "corpus": "GitLab Handbook"}
        document = DocumentRecord(
            id=document_id, tenant_id=tenant_id, title=item.path.stem.replace("-", " ").replace("_", " "),
            source_type="gitlab_handbook", department=item.department, classification="internal",
            allowed_roles=["admin", "manager", "employee", "auditor"], content_hash=digest,
            metadata=metadata, created_by=created_by,
        )
        pending.append((document, chunks))
        pending_chunk_count += len(chunks)
        if pending_chunk_count >= 64:
            flush_pending()
    flush_pending()
    return {"files_selected": len(files), "chunks_indexed": total_chunks,
            "departments": len(DEPARTMENT_PATHS), "full_corpus": int(full)}


def answer_with_citations(query: str, chunks: Iterable[dict[str, object]], *, min_overlap: float = 0.2) -> dict[str, object]:
    """Provide a bounded extractive answer with citations, or abstain when evidence is absent."""
    terms = {word.casefold() for word in __import__("re").findall(r"[\w-]+", query) if len(word) > 2}
    ranked = []
    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        metadata = metadata if isinstance(metadata, dict) else {}
        source_path = metadata.get("source_path")
        valid_path = isinstance(source_path, str) and (
            source_path.startswith("content/handbook/") or source_path.startswith("static/pdfs/")
        )
        source_url = metadata.get("source_url")
        if not valid_path or not isinstance(source_url, str) or not source_url.startswith(HANDBOOK_URL):
            continue
        content = str(chunk.get("content", ""))
        content_terms = {word.casefold() for word in __import__("re").findall(r"[\w-]+", content) if len(word) > 2}
        score = len(terms & content_terms) / max(len(terms), 1)
        if score >= min_overlap:
            ranked.append((score, chunk))
    if not ranked:
        return {"answer": "I don't have enough information in the authorized handbook sources to answer that.", "citations": []}
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    evidence = ranked[0][1]
    metadata = evidence.get("metadata", {})
    metadata = metadata if isinstance(metadata, dict) else {}
    citation = {"source_url": metadata.get("source_url"), "source_path": metadata.get("source_path"),
                "department": evidence.get("department"), "heading": evidence.get("section_heading", ""),
                "page": evidence.get("page_number", 1), "chunk_id": evidence.get("id")}
    return {"answer": str(evidence.get("content", "")), "citations": [citation]}
