"""Deterministic stratified GitLab Handbook loader with source provenance."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

from thalven.ingestion.chunking import chunk_pages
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
    root = source.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Handbook source directory does not exist: {root}")
    selected: dict[str, list[HandbookFile]] = {department: [] for department in DEPARTMENT_PATHS}
    selected["Unclassified"] = []
    classified_paths: set[Path] = set()
    for department, relative_roots in DEPARTMENT_PATHS.items():
        for relative_root in relative_roots:
            directory = root / Path(relative_root)
            if directory.is_dir():
                files = [p.resolve() for p in directory.rglob("*.md") if p.is_file()]
                classified_paths.update(files)
                selected[department].extend(_record(root, department, p) for p in files)
    handbook_root = root / "content/handbook"
    if handbook_root.is_dir():
        selected["Unclassified"].extend(
            _record(root, "Unclassified", p) for p in handbook_root.rglob("*.md")
            if p.is_file() and p.resolve() not in classified_paths
        )
    pdf_root = root / "static/pdfs"
    if pdf_root.is_dir():
        for path in (p.resolve() for p in pdf_root.rglob("*.pdf") if p.is_file()):
            relative = path.relative_to(root).as_posix().casefold()
            department = "Legal" if relative.startswith("static/pdfs/legal/") else "Unclassified"
            selected[department].append(_record(root, department, path))
    for files in selected.values():
        files.sort(key=lambda item: item.relative_path.casefold())
    return selected


def _record(root: Path, department: str, path: Path) -> HandbookFile:
    relative = path.resolve().relative_to(root).as_posix()
    return HandbookFile(path.resolve(), department, relative, HANDBOOK_URL + quote(relative, safe="/.-_"))


def select_handbook_files(source: Path, *, limit: int = 50, full: bool = False) -> list[HandbookFile]:
    """Select up to limit Markdown files per department plus one representative PDF; --full selects all."""
    if limit < 1:
        raise ValueError("The per-department limit must be positive.")
    groups = discover_handbook_files(source)
    picked: list[HandbookFile] = []
    for department, files in groups.items():
        if department == "Unclassified" and not full:
            continue
        markdown = [item for item in files if item.path.suffix.lower() == ".md"]
        pdfs = [item for item in files if item.path.suffix.lower() == ".pdf"]
        picked.extend(markdown if full or department == "Unclassified" else markdown[:limit])
        picked.extend(pdfs if full else pdfs[:1])
    return picked


def ingest_handbook(
    repository: object,
    source: Path,
    embedder: EmbeddingProvider,
    *,
    limit: int = 50,
    full: bool = False,
    tenant_id: str = "gitlab-handbook",
    created_by: str = "handbook-ingestion",
) -> dict[str, int]:
    """Parse, structure-chunk, embed, and persist the selected public handbook corpus."""
    files = select_handbook_files(source, limit=limit, full=full)
    total_chunks = 0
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
        vectors = embedder.embed([chunk.content for chunk in chunks])
        metadata = {"source_path": item.relative_path, "source_url": item.source_url,
                    "department": item.department, "corpus": "GitLab Handbook"}
        document = DocumentRecord(
            id=document_id, tenant_id=tenant_id, title=item.path.stem.replace("-", " ").replace("_", " "),
            source_type="gitlab_handbook", department=item.department, classification="internal",
            allowed_roles=["admin", "manager", "employee", "auditor"], content_hash=digest,
            metadata=metadata, created_by=created_by,
        )
        records = [ChunkRecord(
            id=f"{document_id}:{chunk.chunk_index}", document_id=document_id, tenant_id=tenant_id,
            department=item.department, chunk_index=chunk.chunk_index, section_heading=chunk.section_heading,
            page_number=chunk.page_number, content=chunk.content, classification="internal",
            allowed_roles=["admin", "manager", "employee", "auditor"], embedding=vector, metadata=metadata,
        ) for chunk, vector in zip(chunks, vectors, strict=True)]
        repository.insert_document(document, records)
        total_chunks += len(records)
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
