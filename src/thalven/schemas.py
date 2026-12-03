"""Pydantic v2 request, response, identity, and persistence schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CampusRole = Literal["public", "student", "faculty", "admin"]
EnterpriseRole = Literal["admin", "manager", "employee", "auditor"]
Role = Literal["public", "student", "faculty", "admin", "manager", "employee", "auditor"]
Classification = Literal["public", "internal", "confidential", "restricted"]
Department = Literal["Engineering", "Finance", "Legal", "People", "Security", "Unclassified"]


class DocumentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=128)
    department: Department = "Unclassified"
    title: str = Field(min_length=1, max_length=500)
    source_type: str = Field(default="upload", min_length=1, max_length=40)
    classification: Classification = "internal"
    allowed_roles: list[Role] = Field(default_factory=lambda: ["employee"])
    content_hash: str = Field(default="", max_length=64)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_by: str = Field(min_length=1, max_length=128)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ChunkRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=160)
    document_id: str = Field(min_length=1, max_length=128)
    tenant_id: str = Field(min_length=1, max_length=128)
    department: Department = "Unclassified"
    chunk_index: int = Field(ge=0)
    section_heading: str = Field(default="", max_length=500)
    page_number: int = Field(default=1, ge=1)
    content: str = Field(min_length=1)
    classification: Classification = "internal"
    allowed_roles: list[Role] = Field(default_factory=lambda: ["employee"])
    embedding: list[float] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Citation(BaseModel):
    doc_id: str
    title: str
    page_number: int = Field(ge=1)
    chunk_index: int = Field(ge=0)
    snippet: str = ""


class SecurityTrace(BaseModel):
    trace_id: str
    tenant_id: str
    user_id: str
    role: Role
    layer1_passed: bool = True
    layer2_authorized: bool = True
    layer3_passed: bool = True
    decisions: list[str] = Field(default_factory=list)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=12000)
    session_id: str | None = Field(default=None, max_length=128)

    @field_validator("message")
    @classmethod
    def reject_blank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("message must not be blank")
        return value


class ChatResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)
    guardrail_summary: dict[str, bool] = Field(default_factory=dict)
    trace_id: str


class IngestResponse(BaseModel):
    document_id: str
    tenant_id: str
    chunks_indexed: int = Field(ge=0)
    deduplicated: bool = False
    trace_id: str


class AuditLogEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trace_id: str
    tenant_id: str
    user_id: str
    role: Role
    channel: str = "text"
    action: str
    guardrail_layer: str = "system"
    decision: str
    reason: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
