"""Thalven AI ADK Agent, McpToolset boundary, and Runner assembly."""

from __future__ import annotations

from typing import Any

from thalven.config import ThalvenConfig, validate_generate_config_kwargs
from thalven.auth.tokens import Identity, decode_access_token
from thalven.security.plugins import (
    ArmorClientProtocol,
    CallerScopePlugin,
    ModelArmorScreenPlugin,
    PolicyCheckPlugin,
    GroundedOutputPlugin,
    GoogleModelArmorAdapter,
)
from thalven.tools.regex_sandbox import validate_regex

ALLOWED_MCP_TOOLS = [
    "search_documents_mrl",
    "get_customer_record",
    "get_document_by_id",
]
HANDBOOK_MCP_TOOLS = ["search_handbook"]


def build_thalven_plugins(
    armor_client: ArmorClientProtocol | None = None,
    *,
    verified_identity: Identity | None = None,
    require_grounded_output: bool = False,
) -> list[Any]:
    """Return the three-layer ADK BasePlugin stack in strict execution order."""
    return [
        PolicyCheckPlugin(),
        CallerScopePlugin(verified_identity=verified_identity),
        ModelArmorScreenPlugin(armor_client=armor_client),
        *([GroundedOutputPlugin()] if require_grounded_output else []),
    ]


def build_mcp_toolset(config: ThalvenConfig) -> Any:
    """Create a least-privilege McpToolset over Streamable HTTP with explicit allowlist."""
    from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

    headers: dict[str, str] = {}
    if config.mcp_bearer_token:
        headers["Authorization"] = f"Bearer {config.mcp_bearer_token}"

    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=config.mcp_toolbox_url,
            headers=headers,
            timeout=8.0,
            sse_read_timeout=10.0,
        ),
        tool_filter=ALLOWED_MCP_TOOLS,
    )


def build_thalven_runner(
    config: ThalvenConfig | None = None,
    armor_client: ArmorClientProtocol | None = None,
    include_mcp: bool = True,
) -> Any:
    """Construct the Thalven AI ADK Runner with tiered Gemini models and 3-layer plugins."""
    from google.adk.agents import LlmAgent
    from google.adk.apps import App
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.adk.tools import FunctionTool
    from google.genai import types

    cfg = config or ThalvenConfig()
    gen_kwargs: dict[str, Any] = {"max_output_tokens": cfg.max_output_tokens}
    validate_generate_config_kwargs(gen_kwargs)
    gen_config = types.GenerateContentConfig(**gen_kwargs)

    regex_agent = LlmAgent(
        name="thalven_regex_specialist",
        model=cfg.regex_model,
        description="Generates, explains, refactors, and validates regular expressions using validate_regex.",
        instruction=(
            "You are the Thalven AI regex specialist. Always verify patterns with validate_regex "
            "before returning them to the user."
        ),
        tools=[FunctionTool(validate_regex)],
        generate_content_config=gen_config,
    )

    tools: list[Any] = [FunctionTool(validate_regex)]
    if include_mcp:
        tools.append(build_mcp_toolset(cfg))

    root_agent = LlmAgent(
        name="thalven_orchestrator",
        model=cfg.orchestrator_model,
        description="Thalven AI enterprise assistant for hybrid RAG and regex engineering.",
        instruction=(
            "You are Thalven AI. Answer enterprise queries using verified RAG tools and delegate "
            "complex regex tasks to thalven_regex_specialist."
        ),
        tools=tools,
        sub_agents=[regex_agent],
        generate_content_config=gen_config,
    )

    app = App(
        name="thalven_ai", root_agent=root_agent,
        plugins=build_thalven_plugins(armor_client=armor_client),
    )
    return Runner(
        app=app,
        session_service=InMemorySessionService(),
    )


def build_handbook_runner(
    caller_token: str,
    token_secret: str,
    config: ThalvenConfig | None = None,
    armor_client: ArmorClientProtocol | None = None,
) -> Any:
    """Build a per-caller ADK runner; verified identity is forwarded only as MCP HTTP auth."""
    from google.adk.agents import LlmAgent
    from google.adk.apps import App
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types

    cfg = config or ThalvenConfig()
    if not caller_token or len(token_secret) < 32:
        raise ValueError("A signed caller token and valid identity verification secret are required.")
    identity = decode_access_token(caller_token, token_secret)
    headers = {"Authorization": f"Bearer {caller_token}"}
    if cfg.mcp_bearer_token:
        headers["X-Thalven-MCP-Token"] = cfg.mcp_bearer_token
    from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

    handbook_toolset = McpToolset(
        connection_params=StreamableHTTPConnectionParams(url=cfg.mcp_toolbox_url, headers=headers,
                                                         timeout=8.0, sse_read_timeout=10.0),
        tool_filter=HANDBOOK_MCP_TOOLS,
    )
    agent = LlmAgent(
        name="thalven_handbook_assistant", model=cfg.router_model,
        description="Answers questions from department-authorized GitLab Handbook sources.",
        instruction=(
            "Use search_handbook for handbook questions. Answer only from returned passages. "
            "Each passage has a turn-local citation_ref such as S1 or S2. For each factual claim, "
            "cite only that exact reference in square brackets, for example [S1]. Never emit chunk IDs, "
            "source paths, URLs, or any other citation format. Never invent or alter an S reference. "
            "If retrieval yields no relevant evidence, say you do not have enough information and abstain. "
            "Never infer or override the caller's department."
        ),
        tools=[handbook_toolset],
        generate_content_config=types.GenerateContentConfig(max_output_tokens=cfg.max_output_tokens),
    )
    effective_armor = armor_client
    if effective_armor is None and cfg.model_armor_template:
        effective_armor = GoogleModelArmorAdapter(cfg.model_armor_template)
    app = App(
        name="thalven_handbook", root_agent=agent,
        plugins=build_thalven_plugins(
            armor_client=effective_armor, verified_identity=identity, require_grounded_output=True,
        ),
    )
    return Runner(app=app, session_service=InMemorySessionService())
