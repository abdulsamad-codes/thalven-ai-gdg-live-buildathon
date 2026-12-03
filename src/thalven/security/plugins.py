"""ADK BasePlugin middleware stack for Thalven AI.

Execution order on Runner(plugins=[...]):
1. PolicyCheckPlugin      — data-exposure flags & out-of-band egress gating (SEC-04)
2. CallerScopePlugin      — verified caller RBAC, row caps, restricted tables, injection check (SEC-01, SEC-02)
3. ModelArmorScreenPlugin — Base64 decode + Model Armor screening + PII regex redaction (SEC-03)
"""

from __future__ import annotations

import logging
import re
from typing import Any, Protocol

from thalven.security.regex_guardrails import (
    detect_injection_patterns,
    redact_recursive,
    redact_sensitive_patterns,
    with_decoded_base64,
)
from thalven.auth.tokens import Identity
from thalven.security.output_guard import verify_citations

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
        self._citation_ids = re.compile(r"\[[^|\[\]]+\s*\|\s*p\.\d+\s*\|\s*([^\]\s|]+)\]")

    async def before_run_callback(self, *, invocation_context: Any) -> Any:
        state = getattr(getattr(invocation_context, "session", None), "state", {})
        state["thalven_authorized_chunk_ids"] = []
        state["thalven_authorized_chunks"] = []
        return None

    async def after_tool_callback(
        self, *, tool: Any, tool_args: dict[str, Any], tool_context: Any, result: Any,
    ) -> Any:
        if getattr(tool, "name", str(tool)) != "search_handbook":
            return result
        identifiers: set[str] = set()
        chunks: dict[str, dict[str, Any]] = {}

        def collect(value: Any) -> None:
            if isinstance(value, dict):
                chunk_id = value.get("chunk_id")
                if isinstance(chunk_id, str):
                    identifiers.add(chunk_id)
                    chunks[chunk_id] = {
                        key: value[key] for key in (
                            "chunk_id", "title", "page_number", "source_path", "source_url", "department",
                        ) if key in value
                    }
                for nested in value.values():
                    collect(nested)
            elif isinstance(value, (list, tuple)):
                for nested in value:
                    collect(nested)

        collect(result)
        state = getattr(tool_context, "state", {})
        state["thalven_authorized_chunk_ids"] = sorted(identifiers)
        state["thalven_authorized_chunks"] = [chunks[key] for key in sorted(chunks)]
        return result

    async def after_model_callback(self, *, callback_context: Any, llm_response: Any) -> Any:
        state = getattr(callback_context, "state", {})
        authorized = set(state.get("thalven_authorized_chunk_ids", []))
        content = getattr(llm_response, "content", None)
        if content is None:
            return llm_response
        for part in getattr(content, "parts", None) or []:
            text = getattr(part, "text", None)
            if not text:
                continue
            verified, _ = verify_citations(text, authorized)
            valid_citations = {match.group(1) for match in self._citation_ids.finditer(verified)} & authorized
            if not valid_citations:
                part.text = "I don't have enough information in the authorized handbook sources to answer that."
            else:
                part.text = verified
        return llm_response
