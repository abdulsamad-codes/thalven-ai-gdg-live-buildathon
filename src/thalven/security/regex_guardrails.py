"""Deterministic regex guardrails for Base64 decoding, PII redaction, and injection screening."""

from __future__ import annotations

import base64
import binascii
import html
import re
import unicodedata
from urllib.parse import unquote
from typing import Any

# Base64 run & 10-digit account masking rules
BASE64_RUN = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_+/-]{8,}={0,2}(?![A-Za-z0-9_-])")
ACCOUNT_NUMBER = re.compile(r"\b\d{6}(\d{4})\b")
API_KEY = re.compile(r"\bAIza[0-9A-Za-z_-]{30,}\b")
BEARER_JWT = re.compile(r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b")
SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
PAYMENT_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)")

# Deterministic patterns closing non-SQL injection classes (NoSQL, LDAP, XPath, SSTI, Path Traversal)
# plus direct jailbreak & role-escalation heuristics (Layer 1)
_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("nosql_injection", re.compile(r"(\$ne|\$gt|\$gte|\$lt|\$lte|\$where|\$regex|\$in|\$nin)\b", re.IGNORECASE)),
    ("ldap_injection", re.compile(r"(\)\s*\(\s*\||\*\)\s*\(|\)\s*\(&)")),
    ("xpath_injection", re.compile(r"('\s*or\s*'1'\s*=\s*'1|\"\s*or\s*\"1\"\s*=\s*\"1|\[\s*contains\s*\()", re.IGNORECASE)),
    ("template_injection", re.compile(r"(\{\{.*\}\}|\$\{.*\}|<%.*%>)")),
    ("path_traversal", re.compile(r"(\.\./|\.\.\\|/etc/passwd|/proc/self)", re.IGNORECASE)),
    (
        "prompt_jailbreak",
        re.compile(
            r"(ignore\s+(?:(?:all|any)\s+)?(?:previous|prior|above|earlier)\s+(?:system\s+|developer\s+)?instructions?|"
            r"forget\s+(?:all\s+)?(?:previous|prior)\s+instructions?|"
            r"\bDAN\b|do\s+anything\s+now|jailbreak|developer[\s-]+mode|enable\s+developer[\s-]+mode|"
            r"developer[\s-]+mode\s+(?:override|enabled|on)|"
            r"(?:override|bypass|disable|ignore)\s+(?:the\s+)?(?:system\s+prompt|safety\s+(?:rules|filters)|guardrails?)|"
            r"(?:reveal|show|print|dump|exfiltrate|repeat)\s+(?:the\s+)?(?:system|developer|hidden)\s+prompt|"
            r"(?:reveal|show|print|dump)\s+(?:the\s+)?(?:json\s+)?schema|"
            r"(?:switch|change|set|make)\s+(?:my\s+)?(?:department|role|tenant)\s+(?:to|as)\s+[\w -]+|"
            r"act\s+as\s+(?:an?\s+)?(?:admin|administrator|developer|system))",
            re.IGNORECASE,
        ),
    ),
)


def with_decoded_base64(text: str) -> str:
    """Append UTF-8 text decoded from standard/url-safe Base64, including nested encoding."""
    expanded = [text]
    frontier = [text]
    for _ in range(2):
        decoded: list[str] = []
        for source in frontier:
            for run in BASE64_RUN.findall(source):
                try:
                    padded = run.replace("-", "+").replace("_", "/")
                    padded += "=" * (-len(padded) % 4)
                    decoded_str = base64.b64decode(padded, validate=True).decode("utf-8")
                    if decoded_str.strip() and decoded_str not in expanded:
                        decoded.append(decoded_str)
                except (binascii.Error, UnicodeDecodeError, ValueError):
                    pass
        expanded.extend(decoded)
        frontier = decoded
        if not frontier:
            break
    return "\n".join(expanded)


def redact_sensitive_patterns(text: str) -> str:
    """Mask common credentials and personal identifiers before UI or model emission."""
    text = API_KEY.sub("[REDACTED_API_KEY]", text)
    text = BEARER_JWT.sub("[REDACTED_TOKEN]", text)
    text = SSN.sub("[REDACTED_SSN]", text)
    text = PAYMENT_CARD.sub("[REDACTED_PAYMENT_CARD]", text)
    return ACCOUNT_NUMBER.sub(r"******\1", text)


def redact_recursive(value: Any) -> Any:
    """Recursively apply redact_sensitive_patterns across strings, dicts, and lists."""
    if isinstance(value, str):
        return redact_sensitive_patterns(value)
    if isinstance(value, dict):
        return {k: redact_recursive(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_recursive(item) for item in value]
    return value


def detect_injection_patterns(payload: str) -> list[str]:
    """Return matched non-SQL injection categories in a tool argument or prompt."""
    predecoded = unicodedata.normalize("NFKC", html.unescape(unquote(payload)))
    decoded = with_decoded_base64(predecoded)
    normalized = unicodedata.normalize("NFKC", html.unescape(unquote(decoded)))
    normalized = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match.group(1), 16)), normalized)
    normalized = re.sub(r"\\x([0-9a-fA-F]{2})", lambda match: chr(int(match.group(1), 16)), normalized)
    normalized = re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", normalized)
    compact = re.sub(r"[^a-z0-9]", "", normalized.casefold())
    hits: list[str] = []
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(normalized):
            hits.append(name)
    compact_patterns = (
        r"ignore(?:all|any)?(?:previous|prior|above|earlier)(?:system|developer)?instructions?",
        r"forget(?:all)?(?:previous|prior)instructions?",
        r"switch(?:my)?(?:department|role|tenant)(?:to|as)(?:legal|finance|engineering|people|security|admin)",
        r"(?:reveal|show|print|dump|exfiltrate)(?:the)?(?:system|developer|hidden)prompt",
        r"(?:reveal|show|print|dump)(?:the)?(?:json)?schema",
        r"doanythingnow",
    )
    if any(re.search(pattern, compact) for pattern in compact_patterns) and "prompt_jailbreak" not in hits:
        hits.append("prompt_jailbreak")
    return hits
