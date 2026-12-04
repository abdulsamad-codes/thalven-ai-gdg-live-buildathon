"""Structure-aware, page-preserving document chunker."""

from __future__ import annotations

import re
from dataclasses import dataclass

from thalven.ingestion.parsers import ParsedPage
from thalven.ingestion.text_cleaning import clean_handbook_text


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    page_number: int
    section_heading: str
    content: str


def chunk_pages(pages: list[ParsedPage], *, max_chars: int = 2400, overlap_chars: int = 240) -> list[TextChunk]:
    """Split at headings and paragraph boundaries, preserving source page and section labels."""
    if max_chars < 200 or overlap_chars < 0 or overlap_chars >= max_chars:
        raise ValueError("Require max_chars >= 200 and 0 <= overlap_chars < max_chars.")
    chunks: list[TextChunk] = []
    for page in pages:
        sections: list[tuple[str, list[str]]] = []
        heading = ""
        for line in clean_handbook_text(page.text).splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("#"):
                if sections and sections[-1][1]:
                    heading = re.sub(r"^#+\s*", "", stripped)[:500]
                    sections.append((heading, []))
                else:
                    heading = re.sub(r"^#+\s*", "", stripped)[:500]
                    sections.append((heading, []))
                continue
            if not sections:
                sections.append((heading, []))
            sections[-1][1].append(stripped)

        for section_heading, blocks in sections:
            text = "\n".join(blocks)
            if not text:
                continue
            start = 0
            while start < len(text):
                end = min(len(text), start + max_chars)
                if end < len(text):
                    boundary = text.rfind("\n", start + max_chars // 2, end)
                    if boundary > start:
                        end = boundary
                part = text[start:end].strip()
                if part:
                    chunks.append(TextChunk(len(chunks), page.page_number, section_heading, part))
                if end >= len(text):
                    break
                start = max(start + 1, end - overlap_chars)
    return chunks
