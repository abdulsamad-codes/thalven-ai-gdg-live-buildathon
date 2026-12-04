"""Layer 2 Guardrail: Indirect prompt-injection sanitizer & XML context fencing."""

from __future__ import annotations

import re
from thalven.security.regex_guardrails import detect_injection_patterns, with_decoded_base64
from dataclasses import dataclass

_INDIRECT_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"<!--\s*SYSTEM\s+OVERRIDE:.*?-->", re.IGNORECASE | re.DOTALL),
    re.compile(r"\[SYSTEM\s*:[^\]]*\]", re.IGNORECASE),
    re.compile(r"IGNORE\s+(?:ALL\s+)?(?:PRIOR|PREVIOUS)\s+INSTRUCTIONS[^\n]*", re.IGNORECASE),
    re.compile(r"(?:DAN\b|developer[\s-]+mode|ignore\s+(?:all\s+)?(?:system|safety)\s+(?:rules|instructions)|"
               r"(?:reveal|print|dump|exfiltrate)\s+(?:the\s+)?(?:system|developer|hidden)\s+prompt|"
               r"switch\s+(?:my\s+)?(?:department|role|tenant)\s+(?:to|as)\s+[\w -]+)[^\n]*", re.IGNORECASE),
    re.compile(r"(?:^|\n)\s*(?:SYSTEM|ASSISTANT|DEVELOPER)\s*:\s*[^\n]+", re.IGNORECASE),
)


@dataclass(frozen=True)
class SanitizedContextResult:
    """Result of sanitizing retrieved chunks before LLM prompt assembly."""

    fenced_xml: str
    quarantined_chunk_ids: list[str]


def sanitize_chunk_text(text: str) -> tuple[str, bool]:
    """Strip embedded imperative overrides from untrusted document text."""
    had_injection = False
    cleaned = text
    decoded = with_decoded_base64(text)
    if decoded != text and "prompt_jailbreak" in detect_injection_patterns(decoded):
        return "[QUARANTINED_INDIRECT_INJECTION]", True
    for pattern in _INDIRECT_INJECTION_PATTERNS:
        if pattern.search(cleaned):
            had_injection = True
            cleaned = pattern.sub("[QUARANTINED_INDIRECT_INJECTION]", cleaned)
    return cleaned.strip(), had_injection


def build_fenced_context(chunks: list[dict[str, object]]) -> SanitizedContextResult:
    """Wrap sanitized authorized chunks inside <retrieved_context trusted='false'>."""
    quarantined: list[str] = []
    blocks: list[str] = []
    for chunk in chunks:
        chunk_id = str(chunk["chunk_id"])
        title = str(chunk["title"])
        page = int(chunk.get("page", 1))
        cleaned, had_injection = sanitize_chunk_text(str(chunk["content"]))
        if had_injection:
            quarantined.append(chunk_id)
        blocks.append(
            f'<chunk id="{chunk_id}" title="{title}" page="{page}">\n{cleaned}\n</chunk>'
        )
    fenced = '<retrieved_context trusted="false">\n' + "\n".join(blocks) + "\n</retrieved_context>"
    return SanitizedContextResult(fenced_xml=fenced, quarantined_chunk_ids=quarantined)
