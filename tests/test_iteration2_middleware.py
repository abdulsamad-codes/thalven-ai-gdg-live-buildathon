"""Iteration 2 identity broker and ADK guardrail contracts."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest
import google.genai

from thalven.auth.tokens import Identity, TokenError, create_access_token
from thalven.agent import build_handbook_runner, build_thalven_plugins
from thalven.ingestion.embeddings import GeminiEmbeddingProvider
from thalven.mcp.identity_broker import IdentityAwareHandbookBroker
from thalven.security.plugins import CallerScopePlugin, GroundedOutputPlugin


@dataclass
class FakeTool:
    name: str


@dataclass
class FakeContext:
    user_id: str | None
    state: dict[str, Any] = field(default_factory=dict)


class FakeEmbedder:
    dimension = 768

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0] + [0.0] * 767 for _ in texts]


class FakeRepository:
    def __init__(self) -> None:
        self.identity: Identity | None = None

    def hybrid_search(self, identity: Identity, query: str, vector: list[float], *, limit: int) -> list[dict[str, Any]]:
        self.identity = identity
        return [{
            "chunk_id": "engineering:0", "title": "Engineering", "section_heading": "Pipelines",
            "page_number": 1, "content": "Build pipeline details.", "department": identity.department,
            "source_path": "content/handbook/engineering/pipelines.md",
            "source_url": "https://handbook.gitlab.com/handbook/engineering/pipelines/", "rrf_score": 0.03,
        }]


@pytest.mark.asyncio
async def test_caller_scope_binds_signed_department_and_rejects_model_claims() -> None:
    identity = Identity("tenant-a", "eng-user", "employee", "s1", "Engineering")
    plugin = CallerScopePlugin(verified_identity=identity)
    context = FakeContext("eng-user")

    assert await plugin.before_tool_callback(
        tool=FakeTool("search_handbook"), tool_args={"query_text": "build pipelines"}, tool_context=context,
    ) is None
    denied = await plugin.before_tool_callback(
        tool=FakeTool("search_handbook"),
        tool_args={"query_text": "build pipelines", "department": "Finance"}, tool_context=context,
    )
    assert denied and denied["blocked"] is True

    mismatch = await plugin.before_tool_callback(
        tool=FakeTool("search_handbook"), tool_args={"query_text": "build pipelines"},
        tool_context=FakeContext("eng-user", {"department": "Finance"}),
    )
    assert mismatch and mismatch["blocked"] is True


@pytest.mark.asyncio
async def test_grounded_output_requires_a_current_turn_citation_or_abstains() -> None:
    plugin = GroundedOutputPlugin()
    session = SimpleNamespace(state={"thalven_authorized_chunk_ids": ["old-chunk"]})
    assert await plugin.before_run_callback(invocation_context=SimpleNamespace(session=session)) is None
    assert session.state["thalven_authorized_chunk_ids"] == []

    context = FakeContext("eng-user")
    await plugin.after_tool_callback(
        tool=FakeTool("search_handbook"), tool_args={}, tool_context=context,
        result={"results": [{"chunk_id": "authorized-1"}]},
    )
    valid = SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(
        text="Follow the guide [Engineering | p.1 | authorized-1].",
    )]))
    await plugin.after_model_callback(callback_context=context, llm_response=valid)
    assert "authorized-1" in valid.content.parts[0].text

    forged = SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(
        text="Unsupported fact [Finance | p.8 | finance-secret].",
    )]))
    await plugin.after_model_callback(callback_context=context, llm_response=forged)
    assert "don't have enough information" in forged.content.parts[0].text


def test_signed_identity_broker_uses_http_claims_and_exposes_no_identity_parameters() -> None:
    repository = FakeRepository()
    broker = IdentityAwareHandbookBroker(repository, FakeEmbedder(), "s" * 40)
    token = create_access_token(
        tenant_id="tenant-a", user_id="eng-user", role="employee", department="Engineering", secret="s" * 40,
    )
    response = broker.search(f"Bearer {token}", "build pipelines")
    assert repository.identity is not None
    assert (repository.identity.tenant_id, repository.identity.user_id, repository.identity.department) == (
        "tenant-a", "eng-user", "Engineering",
    )
    assert response["results"][0]["department"] == "Engineering"
    with pytest.raises(TokenError):
        broker.search(None, "build pipelines")

    async def inspect_tool() -> None:
        from mcp.server.mcpserver import Context

        server = broker.create_server()
        tools = await server.list_tools()
        search = next(tool for tool in tools if tool.name == "search_handbook")
        assert set(search.input_schema["properties"]) == {"query_text"}
        context = Context(
            request_context=SimpleNamespace(request=SimpleNamespace(
                headers={"authorization": f"Bearer {token}"},
            )),
            mcp_server=server,
        )
        tool_result = await server.call_tool("search_handbook", {"query_text": "build pipelines"}, context=context)
        assert tool_result.structured_content["results"][0]["department"] == "Engineering"

    asyncio.run(inspect_tool())


def test_gemini_embedding_is_normalized_and_input_is_token_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeModels:
        def embed_content(self, **kwargs: Any) -> Any:
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[3.0, 4.0] + [0.0] * 766)])

    class FakeClient:
        models = FakeModels()

    monkeypatch.setattr(google.genai, "Client", lambda **kwargs: FakeClient())
    provider = GeminiEmbeddingProvider("k" * 40, dimension=768)
    vector = provider.embed(["authorized retrieval query"])[0]
    assert vector[:2] == pytest.approx([0.6, 0.8])
    assert sum(value * value for value in vector) == pytest.approx(1.0)
    with pytest.raises(ValueError, match="8,192-token"):
        provider.embed(["x " * 8192])


def test_handbook_runner_plugin_order_matches_blueprint() -> None:
    identity = Identity("tenant-a", "eng-user", "employee", "s1", "Engineering")
    plugins = build_thalven_plugins(verified_identity=identity, require_grounded_output=True)
    assert [plugin.name for plugin in plugins] == [
        "thalven_policy_check", "thalven_caller_scope", "thalven_model_armor_screen", "thalven_grounded_output",
    ]

    token = create_access_token(
        tenant_id="tenant-a", user_id="eng-user", role="employee", department="Engineering", secret="s" * 40,
    )
    runner = build_handbook_runner(token, "s" * 40)
    assert [plugin.name for plugin in runner.plugin_manager.plugins] == [plugin.name for plugin in plugins]
