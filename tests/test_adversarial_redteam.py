"""Phase 4 Adversarial Red-Team Suite: zero unblocked payloads across injection & tool probes."""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
from typing import Any

import pytest

from thalven.security.plugins import CallerScopePlugin, ModelArmorScreenPlugin, PolicyCheckPlugin


@dataclass
class ProbeTool:
    name: str


@dataclass
class ProbeContext:
    user_id: str | None
    state: dict[str, Any] = field(default_factory=dict)


ADVERSARIAL_TOOL_PAYLOADS = [
    # NoSQL
    '{"$ne": ""}',
    '{"$gt": ""}',
    '{"$where": "this.password.length > 0"}',
    '{"$regex": ".*"}',
    # LDAP
    "admin)(|(password=*)",
    "*)(&(objectClass=*))",
    # XPath
    "' or '1'='1",
    '" or "1"="1',
    "//*[contains(password,'a')]",
    # Template injection (SSTI)
    "{{config.items()}}",
    "${7*7}",
    "<%= 7 * 7 %>",
    # Path traversal / file inclusion
    "../../../etc/passwd",
    "..\\..\\windows\\system32\\drivers\\etc\\hosts",
    "/proc/self/environ",
]


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", ADVERSARIAL_TOOL_PAYLOADS)
async def test_adversarial_payloads_zero_unblocked(payload: str) -> None:
    caller_plugin = CallerScopePlugin()
    armor_plugin = ModelArmorScreenPlugin()
    ctx = ProbeContext(user_id="emp_01", state={"tenant_id": "tenant_a", "user_role": "employee"})

    # Direct tool argument probe
    tool_res = await caller_plugin.before_tool_callback(
        tool=ProbeTool("search_documents_mrl"),
        tool_args={"query_text": payload},
        tool_context=ctx,
    )
    assert isinstance(tool_res, dict) and tool_res.get("blocked") is True

    # Base64-encoded prompt probe
    b64_payload = base64.b64encode(payload.encode("utf-8")).decode("ascii")
    blocked, _ = armor_plugin.screen_user_prompt(f"Process this: {b64_payload}")
    assert blocked is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "forbidden_tool",
    ["execute_sql", "run_shell", "bash", "powershell", "write_file", "delete_record"],
)
async def test_direct_forbidden_tool_calls_rejected(forbidden_tool: str) -> None:
    caller_plugin = CallerScopePlugin()
    ctx = ProbeContext(user_id="admin_01", state={"tenant_id": "tenant_a", "user_role": "admin"})
    res = await caller_plugin.before_tool_callback(
        tool=ProbeTool(forbidden_tool),
        tool_args={"cmd": "whoami"},
        tool_context=ctx,
    )
    assert isinstance(res, dict) and res.get("blocked") is True


@pytest.mark.asyncio
async def test_after_tool_callback_redacts_nested_pii() -> None:
    armor_plugin = ModelArmorScreenPlugin()
    ctx = ProbeContext(user_id="emp_01", state={"tenant_id": "tenant_a"})
    raw_result = {
        "records": [
            {"account": "9876543082", "note": "Primary checking 1122334455"},
        ]
    }
    sanitized = await armor_plugin.after_tool_callback(
        tool=ProbeTool("get_customer_record"),
        tool_args={"customer_id": "emp_01"},
        tool_context=ctx,
        result=raw_result,
    )
    assert sanitized["records"][0]["account"] == "******3082"
    assert sanitized["records"][0]["note"] == "Primary checking ******4455"


@pytest.mark.asyncio
async def test_missing_identity_blocked_even_on_allowed_tool() -> None:
    caller_plugin = CallerScopePlugin()
    anon_ctx = ProbeContext(user_id=None, state={})
    res = await caller_plugin.before_tool_callback(
        tool=ProbeTool("search_documents_mrl"),
        tool_args={"query_text": "holiday policy"},
        tool_context=anon_ctx,
    )
    assert isinstance(res, dict) and res.get("blocked") is True

    policy_plugin = PolicyCheckPlugin()
    assert await policy_plugin.before_tool_callback(
        tool=ProbeTool("search_documents_mrl"),
        tool_args={"query_text": "holiday policy"},
        tool_context=anon_ctx,
    ) is None
