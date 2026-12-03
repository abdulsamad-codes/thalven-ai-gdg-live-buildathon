"""Regex extraction restricted to chunks authorized by the repository query layer."""

from __future__ import annotations

from typing import Any

from thalven.auth.tokens import Identity
from thalven.db.sqlite import SQLiteRepository
from thalven.tools.regex_sandbox import validate_regex


def regex_extract_authorized_docs(
    repository: SQLiteRepository,
    identity: Identity,
    pattern: str,
    *,
    document_scope: list[str] | None = None,
    max_matches: int = 50,
    timeout_seconds: float = 2.0,
) -> dict[str, Any]:
    """Run a bounded pattern over only tenant/role/classification-authorized chunk content."""
    if not 1 <= max_matches <= 200:
        return {"valid": False, "error": "max_matches must be between 1 and 200.", "matches": []}
    authorized = repository.authorized_candidate_chunks(identity, limit=1000)
    if document_scope is not None:
        scope = set(document_scope)
        authorized = [chunk for chunk in authorized if chunk["document_id"] in scope]
    results: list[dict[str, Any]] = []
    for item in authorized:
        if len(results) >= max_matches:
            break
        checked = validate_regex(pattern, [item["content"]], timeout_seconds=timeout_seconds)
        if not checked["valid"]:
            return {"valid": False, "error": checked["error"], "matches": []}
        match = checked["results"][0]
        if match["matched"] and match["span"]:
            results.append({
                "doc_id": item["document_id"], "chunk_id": item["id"],
                "title": item["title"], "page_number": item["page_number"],
                "text": item["content"][match["span"][0]:match["span"][1]],
            })
    return {"valid": True, "error": None, "matches": results}
