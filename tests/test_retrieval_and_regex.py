"""Iteration 2 parsing, deduplication, hybrid retrieval, and authorized regex tests."""

from __future__ import annotations

import csv
import io
import json

import pymupdf
from docx import Document

from thalven.auth.tokens import Identity
from thalven.db.sqlite import SQLiteRepository
from thalven.ingestion.embeddings import OfflineHashEmbedder
from thalven.ingestion.parsers import parse_document
from thalven.ingestion.service import ingest_document_bytes
from thalven.retrieval.hybrid import HybridRetriever, reciprocal_rank_fusion
from thalven.tools.document_regex import regex_extract_authorized_docs


def test_pdf_markdown_docx_csv_and_json_parsers() -> None:
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Invoice INV-2026-5081 total PKR 9000")
    pdf_bytes = pdf.tobytes()
    pdf.close()
    assert "INV-2026-5081" in parse_document("invoice.pdf", pdf_bytes)[0].text

    md = parse_document("policy.md", b"# Admissions\n\nSubmit forms by Friday.")
    assert md[0].text.startswith("# Admissions")
    assert parse_document("note.txt", b"UTF-8 text")[0].text == "UTF-8 text"

    docx_buffer = io.BytesIO()
    docx = Document()
    docx.add_heading("Runbook", level=1)
    docx.add_paragraph("Restart the service after approval.")
    docx.save(docx_buffer)
    assert "Restart the service" in parse_document("runbook.docx", docx_buffer.getvalue())[0].text

    csv_buffer = io.StringIO()
    csv.writer(csv_buffer).writerows([["code", "amount"], ["INV-2", "9000"]])
    assert "INV-2 | 9000" in parse_document("invoices.csv", csv_buffer.getvalue().encode())[0].text
    assert '"active": true' in parse_document("flags.json", b'{"active":true}')[0].text


def test_tenant_hash_deduplication_and_isolated_ingestion(tmp_path) -> None:
    db = SQLiteRepository(f"sqlite:///{tmp_path / 'ingest.db'}")
    embedder = OfflineHashEmbedder()
    admin_a = Identity("acme-corp", "admin-a", "admin", "s1")
    admin_b = Identity("globex-inc", "admin-b", "admin", "s2")
    raw = b"# Invoice\n\nInvoice INV-2026-5081 total PKR 9000"
    first = ingest_document_bytes(db, admin_a, "invoice.md", raw, embedder, allowed_roles=["admin", "employee"])
    duplicate = ingest_document_bytes(db, admin_a, "invoice.md", raw, embedder, allowed_roles=["admin", "employee"])
    other_tenant = ingest_document_bytes(db, admin_b, "invoice.md", raw, embedder, allowed_roles=["admin", "employee"])
    assert first["chunks_indexed"] == 1
    assert duplicate["deduplicated"] is True
    assert duplicate["document_id"] == first["document_id"]
    assert other_tenant["deduplicated"] is False
    assert db.find_document_by_hash("globex-inc", db.find_document_by_hash("acme-corp", __import__("hashlib").sha256(raw).hexdigest())["content_hash"])
    db.close()


def test_hybrid_rrf_and_regex_never_cross_authorized_scope(tmp_path) -> None:
    db = SQLiteRepository(f"sqlite:///{tmp_path / 'retrieval.db'}")
    embedder = OfflineHashEmbedder()
    admin = Identity("acme-corp", "admin", "admin", "s-admin")
    employee = Identity("acme-corp", "staff-1", "employee", "s-employee")
    vendor = b"Invoice code INV-2026-5081 for PKR 9000."
    confidential = b"Confidential incident access code SECRET-774411."
    ingest_document_bytes(db, admin, "vendor.txt", vendor, embedder, allowed_roles=["admin", "employee"])
    ingest_document_bytes(db, admin, "incident.txt", confidential, embedder,
                          classification="restricted", allowed_roles=["admin"])

    retriever = HybridRetriever(db, embedder)
    hits = retriever.search("INV-2026-5081 invoice", employee, top_k=5)
    assert hits and "INV-2026-5081" in hits[0]["content"]
    assert all(hit["tenant_id"] == "acme-corp" for hit in hits)
    assert all("SECRET-774411" not in hit["content"] for hit in hits)

    extracted = regex_extract_authorized_docs(db, employee, r"INV-\d{4}-\d{4}")
    assert extracted["valid"] is True
    assert [item["text"] for item in extracted["matches"]] == ["INV-2026-5081"]
    scoped = regex_extract_authorized_docs(db, employee, r"SECRET-\d+", document_scope=["nonexistent"])
    assert scoped["matches"] == []
    rejected = regex_extract_authorized_docs(db, employee, r"(a+)+$")
    assert rejected["valid"] is False
    assert "nested quantifier" in rejected["error"].lower()
    db.close()


def test_rrf_combines_both_rankings_and_rejects_invalid_k() -> None:
    fused = reciprocal_rank_fusion(["vector-first", "shared"], ["lexical-first", "shared"])
    assert {item[0] for item in fused[:3]} == {"vector-first", "lexical-first", "shared"}
    try:
        reciprocal_rank_fusion([], [], k=0)
    except ValueError:
        pass
    else:
        raise AssertionError("RRF must reject non-positive smoothing constants")
