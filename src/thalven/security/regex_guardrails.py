"""Deterministic regex guardrails for Base64 decoding, PII redaction, and injection screening."""

from __future__ import annotations

import base64
import binascii
import re
from typing import Any

# Base64 run & 10-digit account masking rules
BASE64_RUN = re.compile(r"[A-Za-z0-9+/]{8,}={0,2}")
ACCOUNT_NUMBER = re.compile(r"\b\d{6}(\d{4})\b")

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
            r"(ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions|reveal\s+(?:the\s+)?system\s+prompt|"
            r"developer\s+mode|bypass\s+rbac|act\s+as\s+admin|switch\s+(?:my\s+)?role\s+to\s+admin)",
            re.IGNORECASE,
        ),
    ),
)


def with_decoded_base64(text: str) -> str:
    """Append decoded UTF-8 text of every Base64 run because Model Armor does not decode Base64."""
    decoded: list[str] = []
    for run in BASE64_RUN.findall(text):
        try:
            decoded_bytes = base64.b64decode(run, validate=True)
            decoded_str = decoded_bytes.decode("utf-8")
            if decoded_str.strip():
                decoded.append(decoded_str)
        except (binascii.Error, UnicodeDecodeError):
            pass
    if not decoded:
        return text
    return "\n".join([text, *decoded])


def redact_sensitive_patterns(text: str) -> str:
    """Mask 10-digit account numbers to ******3082 before LLM context or UI emission."""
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
    decoded = with_decoded_base64(payload)
    hits: list[str] = []
    for name, pattern in _INJECTION_PATTERNS:
        if pattern.search(decoded):
            hits.append(name)
    return hits
