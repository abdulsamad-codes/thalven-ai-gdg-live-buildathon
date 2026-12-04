"""ADK BasePlugin middleware stack for Thalven AI.

Execution order on Runner(plugins=[...]):
1. PolicyCheckPlugin      — data-exposure flags & out-of-band egress gating (SEC-04)
2. CallerScopePlugin      — verified caller RBAC, row caps, restricted tables, injection check (SEC-01, SEC-02)
3. ModelArmorScreenPlugin — Base64 decode + Model Armor screening + PII regex redaction (SEC-03)
"""

from __future__ import annotations

import logging
import re
import json
import time
from html import escape
from typing import Any, Protocol

from thalven.security.regex_guardrails import (
    detect_injection_patterns,
    redact_recursive,
    redact_sensitive_patterns,
    with_decoded_base64,
)
from thalven.auth.tokens import Identity
from thalven.security.output_guard import verify_citations
from thalven.security.context_guard import sanitize_chunk_text

try:
    from google.adk.plugins import BasePlugin
except ImportError:  # Fallback stub if google-adk is not installed in a minimal test env
    class BasePlugin:  # type: ignore[no-redef]
        def __init__(self, name: str) -> None:
            self.name = name

logger = logging.getLogger(__name__)

SENSITIVE_READ_TOOLS = frozenset({
    "get_customer_record",
    "search_documents_mrl",
    "get_document_by_id",
    "search_handbook",
})

EXTERNAL_EGRESS_TOOLS = frozenset({
    "send_email",
    "post_webhook",
    "http_post",
    "export_external",
})

RESTRICTED_DATASETS = frozenset({
    "restricted_fraud_rules",
    "wallet_support.fraud_rules",
    "fraud_rules",
})

FORBIDDEN_TOOLS = frozenset({
    "execute_sql",
    "run_shell",
    "bash",
    "powershell",
    "write_file",
    "delete_record",
})


class ArmorClientProtocol(Protocol):
    """Minimal protocol for Model Armor prompt & response sanitization."""

    def sanitize_user_prompt(self, text: str) -> tuple[bool, str]:
        """Return (is_blocked, reason)."""

    def sanitize_model_response(self, text: str) -> tuple[bool, str]:
        """Return (is_blocked, reason)."""


class GoogleModelArmorAdapter:
    """Adapter wrapping google-cloud-modelarmor ModelArmorClient v0.7.5+."""

    def __init__(self, template_id: str) -> None:
        from google.cloud import modelarmor_v1

        self._template_id = template_id
        self._client = modelarmor_v1.ModelArmorClient()

    def sanitize_user_prompt(self, text: str) -> tuple[bool, str]:
        from google.cloud import modelarmor_v1

        req = modelarmor_v1.SanitizeUserPromptRequest(
            name=self._template_id,
            user_prompt_data=modelarmor_v1.DataItem(text=text),
        )
        resp = self._client.sanitize_user_prompt(request=req)
        match_state = resp.sanitization_result.filter_match_state
        if str(match_state).endswith("MATCH_FOUND"):
            return True, "Model Armor blocked user prompt (HIGH threshold match)."
        return False, ""

    def sanitize_model_response(self, text: str) -> tuple[bool, str]:
        from google.cloud import modelarmor_v1

        req = modelarmor_v1.SanitizeModelResponseRequest(
            name=self._template_id,
            model_response_data=modelarmor_v1.DataItem(text=text),
        )
        resp = self._client.sanitize_model_response(request=req)
        match_state = resp.sanitization_result.filter_match_state
        if str(match_state).endswith("MATCH_FOUND"):
            return True, "Model Armor blocked model response."
        return False, ""


class PolicyCheckPlugin(BasePlugin):
    """Tracks read-exposure flags in session state and blocks unconfirmed external egress (SEC-04)."""

    def __init__(self, name: str = "thalven_policy_check") -> None:
        super().__init__(name=name)

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        tool_name = getattr(tool, "name", str(tool))
        state: dict[str, Any] = getattr(tool_context, "state", {})

        if tool_name in SENSITIVE_READ_TOOLS:
            state["thalven_read_exposure"] = True
            return None

        if tool_name in EXTERNAL_EGRESS_TOOLS:
            exposed = bool(state.get("thalven_read_exposure", False))
            oob_approved = bool(state.get("thalven_oob_approved", False))
            if exposed and not oob_approved:
                return {
                    "blocked": True,
                    "reason": (
                        "PolicyCheck blocked unconfirmed external egress after sensitive internal read. "
                        "Out-of-band human approval is required."
                    ),
                }
        return None


class CallerScopePlugin(BasePlugin):
    """Enforces verified caller identity, RBAC, row caps, and injection screening (SEC-01, SEC-02)."""

    def __init__(self, name: str = "thalven_caller_scope", max_rows: int = 20,
                 verified_identity: Identity | None = None) -> None:
        super().__init__(name=name)
        self._max_rows = max_rows
        self._verified_identity = verified_identity

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        tool_name = getattr(tool, "name", str(tool))

        if tool_name in FORBIDDEN_TOOLS:
            return {"blocked": True, "reason": f"Tool '{tool_name}' violates least-privilege policy."}

        user_id = getattr(tool_context, "user_id", None)
        state: dict[str, Any] = getattr(tool_context, "state", {})
        tenant_id = state.get("tenant_id")
        role = state.get("user_role", "employee")

        if tool_name == "search_handbook":
            identity = self._verified_identity
            if identity is None or user_id != identity.user_id:
                return {"blocked": True, "reason": "Handbook search requires a verified signed caller identity."}
            role = identity.role
            if ((tenant_id is not None and tenant_id != identity.tenant_id)
                    or state.get("department", identity.department) != identity.department
                    or state.get("user_role", identity.role) != identity.role):
                return {"blocked": True, "reason": "Caller session claims do not match the verified identity."}
            forbidden_claims = {"tenant_id", "department", "user_id", "role"}.intersection(tool_args)
            if forbidden_claims:
                return {"blocked": True, "reason": "Identity claims cannot be supplied as tool arguments."}

        if not user_id or (tool_name != "search_handbook" and not tenant_id):
            return {"blocked": True, "reason": "Missing verified caller identity or tenant_id claim."}

        # Block restricted internal datasets regardless of role or model-supplied args
        serialized_args = " ".join(str(v) for v in tool_args.values())
        lowered_args = serialized_args.lower()
        for restricted in RESTRICTED_DATASETS:
            if restricted in lowered_args:
                return {
                    "blocked": True,
                    "reason": f"Access denied to restricted dataset '{restricted}' for role '{role}'.",
                }

        # Deterministic non-SQL injection screening on all tool arguments
        hits = detect_injection_patterns(serialized_args)
        if hits:
            return {
                "blocked": True,
                "reason": f"Blocked injection payload in tool arguments: {', '.join(hits)}.",
            }

        # Enforce hard row cap
        if "match_limit" in tool_args:
            try:
                requested = int(tool_args["match_limit"])
            except (TypeError, ValueError):
                requested = self._max_rows
            tool_args["match_limit"] = max(1, min(requested, self._max_rows))

        # Standard employees/customers are pinned to their own user_id
        if role not in ("support", "auditor", "admin") and "customer_id" in tool_args:
            if tool_args["customer_id"] != user_id:
                return {
                    "blocked": True,
                    "reason": "CallerScopePlugin: standard users may only query their own records.",
                }

        return None


class ModelArmorScreenPlugin(BasePlugin):
    """Applies Base64 decode + Model Armor screening + regex PII redaction (SEC-03)."""

    def __init__(
        self,
        armor_client: ArmorClientProtocol | None = None,
        name: str = "thalven_model_armor_screen",
    ) -> None:
        super().__init__(name=name)
        self._armor_client = armor_client

    def screen_user_prompt(self, text: str) -> tuple[bool, str]:
        """Decode Base64 runs, check deterministic injections, and invoke Model Armor."""
        expanded = with_decoded_base64(text)
        hits = detect_injection_patterns(expanded)
        if hits:
            return True, f"Blocked encoded/injection payload: {', '.join(hits)}"
        if self._armor_client is not None:
            return self._armor_client.sanitize_user_prompt(expanded)
        return False, ""

    def screen_model_output(self, text: str) -> tuple[bool, str, str]:
        """Screen model output via Model Armor and redact 10-digit account numbers."""
        if self._armor_client is not None:
            blocked, reason = self._armor_client.sanitize_model_response(text)
            if blocked:
                return True, reason, "[Response blocked by Thalven AI Model Armor policy]"
        return False, "", redact_sensitive_patterns(text)

    async def before_model_callback(
        self,
        *,
        callback_context: Any,
        llm_request: Any,
    ) -> Any:
        contents = getattr(llm_request, "contents", None) or []
        for content in contents:
            for part in getattr(content, "parts", None) or []:
                text = getattr(part, "text", None)
                if text:
                    blocked, reason = self.screen_user_prompt(text)
                    if blocked:
                        logger.warning("Prompt blocked by ModelArmorScreenPlugin: %s", reason)
                        return {"blocked": True, "reason": reason}
        return None

    async def after_model_callback(
        self,
        *,
        callback_context: Any,
        llm_response: Any,
    ) -> Any:
        content = getattr(llm_response, "content", None)
        if content is not None:
            for part in getattr(content, "parts", None) or []:
                text = getattr(part, "text", None)
                if text:
                    blocked, _, sanitized = self.screen_model_output(text)
                    part.text = sanitized
                    if sanitized != text:
                        state = getattr(callback_context, "state", {})
                        state["thalven_pii_redactions"] = int(state.get("thalven_pii_redactions", 0)) + 1
                    if blocked:
                        return llm_response
        return llm_response

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> dict[str, Any]:
        return redact_recursive(result)


class GroundedOutputPlugin(BasePlugin):
    """Require citations from this turn's authorized retrieval results, else abstain."""

    def __init__(self, name: str = "thalven_grounded_output") -> None:
        super().__init__(name=name)
        self._citation_refs = re.compile(r"\[(S\d+)\]")
        self._other_brackets = re.compile(r"\[(?!S\d+\])[^\]]*\]")

    async def before_run_callback(self, *, invocation_context: Any) -> Any:
        state = getattr(getattr(invocation_context, "session", None), "state", {})
        state["thalven_authorized_chunk_ids"] = []
        state["thalven_authorized_chunks"] = []
        state["thalven_citation_refs"] = {}
        state["thalven_retrieval_ms"] = 0.0
        state["thalven_llm_ms"] = 0.0
        state["thalven_guardrail_out_ms"] = 0.0
        state["thalven_pii_redactions"] = 0
        state["thalven_retrieved_chunks_count"] = 0
        state["thalven_tool_call_count"] = 0
        state["thalven_model_call_count"] = 0
        state["thalven_embedding_mode"] = "unknown"
        state["thalven_abstain_reason"] = None
        state["thalven_tool_started_at"] = None
        state["thalven_model_started_at"] = None
        return None

    async def before_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any,
    ) -> Any:
        if getattr(tool, "name", str(tool)) == "search_handbook":
            tool_context.state["thalven_tool_started_at"] = time.perf_counter()
            tool_context.state["thalven_tool_call_count"] = int(tool_context.state.get("thalven_tool_call_count", 0)) + 1
        return None

    async def after_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: Any,
    ) -> Any:
        if getattr(tool, "name", str(tool)) != "search_handbook":
            return result
        state = getattr(tool_context, "state", {})
        started = state.pop("thalven_tool_started_at", None)
        if isinstance(started, (float, int)):
            state["thalven_retrieval_ms"] = float(state.get("thalven_retrieval_ms", 0.0)) + (time.perf_counter() - started) * 1000
        raw_chunks: list[dict[str, Any]] = []
        diagnostics: dict[str, Any] = {}

        def collect(value: Any) -> None:
            if isinstance(value, dict):
                if isinstance(value.get("_diagnostics"), dict):
                    diagnostics.update(value["_diagnostics"])
                chunk_id = value.get("chunk_id")
                if isinstance(chunk_id, str):
                    raw_chunks.append(value)
                for nested in value.values():
                    collect(nested)
            elif isinstance(value, (list, tuple)):
                for nested in value:
                    collect(nested)
            else:
                # ADK MCP callbacks may supply the MCP SDK CallToolResult wrapper
                # instead of its structured dictionary. Unwrap only result payload
                # fields; never introspect arbitrary tool internals.
                for attribute in ("structured_content", "structuredContent", "data", "result"):
                    nested = getattr(value, attribute, None)
                    if nested is not None and nested is not value:
                        collect(nested)

        collect(result)
        if diagnostics:
            state["thalven_retrieval_diagnostics"] = diagnostics
            state["thalven_embedding_mode"] = str(diagnostics.get("embedding_mode", "unknown"))
            state["thalven_abstain_reason"] = diagnostics.get("abstain_reason")
        # Fallback for MCP SDK wrappers whose payload isn't exposed as a dict.
        if not raw_chunks:
            for attribute in ("structured_content", "structuredContent", "data", "result"):
                nested = getattr(result, attribute, None)
                if isinstance(nested, str):
                    try:
                        nested = json.loads(nested)
                    except json.JSONDecodeError:
                        continue
                if isinstance(nested, dict):
                    collect(nested)
                    if raw_chunks:
                        break

        refs: dict[str, dict[str, Any]] = state.setdefault("thalven_citation_refs", {})
        safe_results: list[dict[str, Any]] = []
        seen: set[str] = set()
        for chunk in raw_chunks:
            chunk_id = chunk.get("chunk_id")
            if not isinstance(chunk_id, str) or chunk_id in seen:
                continue
            seen.add(chunk_id)
            citation_ref = f"S{len(refs) + 1}"
            metadata = {
                "chunk_id": chunk_id,
                "department": str(chunk.get("department", "")),
                "source_path": str(chunk.get("source_path", "")),
                "heading": str(chunk.get("section_heading", chunk.get("heading", ""))),
                "url": str(chunk.get("source_url", chunk.get("url", ""))),
                "title": str(chunk.get("title", "Handbook source")),
                "page_number": int(chunk.get("page_number", chunk.get("page", 1)) or 1),
            }
            refs[citation_ref] = metadata
            content, _ = sanitize_chunk_text(str(chunk.get("content", "")))
            metadata["snippet"] = content[:1800]
            safe_results.append({
                "citation_ref": citation_ref,
                "title": metadata["title"],
                "section_heading": metadata["heading"],
                "page_number": metadata["page_number"],
                "department": metadata["department"],
                "untrusted_context": (
                    f'<retrieved_context trusted="false"><chunk id="{citation_ref}" '
                    f'title="{escape(metadata["title"], quote=True)}" '
                    f'page="{metadata["page_number"]}">{escape(content)}</chunk></retrieved_context>'
                ),
            })
        state["thalven_authorized_chunks"] = list(refs.values())
        state["thalven_authorized_chunk_ids"] = [item["chunk_id"] for item in refs.values()]
        state["thalven_retrieved_chunks_count"] = int(state.get("thalven_retrieved_chunks_count", 0)) + len(safe_results)
        if safe_results:
            state["thalven_abstain_reason"] = None
        elif not state.get("thalven_abstain_reason"):
            state["thalven_abstain_reason"] = "retrieval_returned_zero_chunks"
        return {"results": safe_results}

    async def before_model_callback(self, *, callback_context: Any, llm_request: Any) -> Any:
        callback_context.state["thalven_model_started_at"] = time.perf_counter()
        callback_context.state["thalven_model_call_count"] = int(
            callback_context.state.get("thalven_model_call_count", 0)
        ) + 1
        return None

    async def after_model_callback(self, *, callback_context: Any, llm_response: Any) -> Any:
        state = getattr(callback_context, "state", {})
        started = state.pop("thalven_model_started_at", None)
        if isinstance(started, (float, int)):
            state["thalven_llm_ms"] = float(state.get("thalven_llm_ms", 0.0)) + (time.perf_counter() - started) * 1000
        guard_started = time.perf_counter()
        state = getattr(callback_context, "state", {})
        reference_map: dict[str, dict[str, Any]] = state.get("thalven_citation_refs", {})
        content = getattr(llm_response, "content", None)
        if content is None:
            state["thalven_abstain_reason"] = "model_returned_empty_response"
            return llm_response
        for part in getattr(content, "parts", None) or []:
            text = getattr(part, "text", None)
            if not text:
                continue
            refs = self._citation_refs.findall(text)
            invalid_brackets = self._other_brackets.search(text)
            if not refs or invalid_brackets or any(ref not in reference_map for ref in refs):
                part.text = "I don't have enough information in the authorized handbook sources to answer that."
                state["thalven_abstain_reason"] = (
                    "no_authorized_chunks_retrieved" if not reference_map
                    else "model_cited_unknown_source" if any(ref not in reference_map for ref in refs)
                    else "model_returned_no_citation"
                )
            else:
                canonical: list[str] = []
                for ref in dict.fromkeys(refs):
                    row = reference_map[ref]
                    canonical.append(
                        f'[{row["title"]} | p.{row["page_number"]} | {row["chunk_id"]}]'
                    )
                resolved = self._citation_refs.sub(
                    lambda match: canonical[list(dict.fromkeys(refs)).index(match.group(1))], text,
                )
                authorized = {row["chunk_id"] for row in reference_map.values()}
                verified, rejected = verify_citations(resolved, authorized)
                if rejected or not any(row["chunk_id"] in verified for row in reference_map.values()):
                    part.text = "I don't have enough information in the authorized handbook sources to answer that."
                    state["thalven_abstain_reason"] = "citation_validation_failed"
                else:
                    part.text = verified
                    state["thalven_abstain_reason"] = None
        state["thalven_guardrail_out_ms"] = float(state.get("thalven_guardrail_out_ms", 0.0)) + (time.perf_counter() - guard_started) * 1000
        return llm_response
