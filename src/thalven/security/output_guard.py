"""Layer 3 Guardrail: Citation integrity verifier, PII redaction, and clean TTS formatter."""

from __future__ import annotations

import re

from thalven.security.regex_guardrails import redact_sensitive_patterns

_CITATION_PATTERN = re.compile(r"\[([^|\[\]]+)\s*\|\s*p\.\s*(\d+)\s*\|\s*([^\]\s|]+)\]")
_MULTI_CITATION_PATTERN = re.compile(r"\[([^|\[\]]+)\s*\|\s*p\.\s*(\d+)\s*\|\s*([^\]]+,\s*[^\]]+)\]")
_RAW_URL_PATTERN = re.compile(r"https?://\S+")
_MARKDOWN_SYMBOLS = re.compile(r"[*_`#>]+")


def verify_citations(text: str, authorized_chunk_ids: set[str]) -> tuple[str, list[str]]:
    """Strip any [DocTitle | p.X | chunk_id] citation not in authorized_chunk_ids."""
    rejected: list[str] = []
    # Models sometimes line-wrap the page marker as ``p\n. 3``. Normalize only
    # that marker before parsing so valid current-turn citations remain verifiable.
    text = re.sub(r"\bp\s*\n\s*\.", "p.", text, flags=re.IGNORECASE)

    # Some model responses group multiple chunk IDs under one title/page marker.
    # Expand them so every ID is independently checked against this turn's allowlist.
    def _expand_grouped(match: re.Match[str]) -> str:
        title, page, chunk_ids = match.groups()
        ids = [item.strip() for item in chunk_ids.split(",") if item.strip()]
        return " ".join(f"[{title.strip()} | p.{page} | {chunk_id}]" for chunk_id in ids)

    text = _MULTI_CITATION_PATTERN.sub(_expand_grouped, text)

    def _check(match: re.Match[str]) -> str:
        chunk_id = match.group(3).strip()
        if chunk_id in authorized_chunk_ids:
            return match.group(0)
        rejected.append(chunk_id)
        return ""

    verified = _CITATION_PATTERN.sub(_check, text)
    verified = re.sub(r"\s{2,}", " ", verified).strip()
    return verified, rejected


def format_spoken_summary(text: str) -> str:
    """Strip markdown, raw URLs, and bracketed chunk citations for natural TTS playback."""
    cleaned = _CITATION_PATTERN.sub("", text)
    cleaned = _RAW_URL_PATTERN.sub("", cleaned)
    cleaned = _MARKDOWN_SYMBOLS.sub("", cleaned)
    cleaned = redact_sensitive_patterns(cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()
