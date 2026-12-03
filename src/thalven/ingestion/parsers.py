"""CPU-local parsers for supported enterprise document formats."""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class ParsedPage:
    page_number: int
    text: str


OCRHook = Callable[[bytes, str], str]


def parse_document(filename: str, data: bytes, ocr_hook: OCRHook | None = None) -> list[ParsedPage]:
    """Parse PDF, DOCX, Markdown, text, CSV, JSON, or image bytes without writing uploads to disk."""
    suffix = Path(filename).suffix.lower()
    if suffix in {".txt", ".md"}:
        return [ParsedPage(1, data.decode("utf-8-sig", errors="replace"))]
    if suffix == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise ValueError("Encrypted PDFs are not supported.")
        return [ParsedPage(i + 1, page.extract_text(extraction_mode="layout") or "")
                for i, page in enumerate(reader.pages)]
    if suffix == ".docx":
        from docx import Document

        doc = Document(io.BytesIO(data))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        tables = [" | ".join(cell.text.strip() for cell in row.cells)
                  for table in doc.tables for row in table.rows]
        return [ParsedPage(1, "\n".join([*paragraphs, *tables]))]
    if suffix == ".csv":
        rows = csv.reader(io.StringIO(data.decode("utf-8-sig", errors="replace")))
        return [ParsedPage(1, "\n".join(" | ".join(cell.strip() for cell in row) for row in rows))]
    if suffix == ".json":
        value = json.loads(data.decode("utf-8-sig"))
        return [ParsedPage(1, json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))]
    if suffix in {".png", ".jpg", ".jpeg"}:
        if ocr_hook:
            extracted = ocr_hook(data, filename)
            return [ParsedPage(1, extracted.strip())]
        # Keep a searchable, truthful marker instead of silently dropping the uploaded image.
        return [ParsedPage(1, f"Image file: {Path(filename).name}. OCR provider is not configured; visual text was not extracted.")]
    raise ValueError(f"Unsupported document type: {suffix or '[no extension]'}")
