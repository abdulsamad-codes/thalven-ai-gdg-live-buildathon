"""Validated runtime settings for the enterprise assistant."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings; local operation is the safe default."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
        populate_by_name=True,
    )

    app_env: Literal["development", "demo", "test", "production"] = Field(
        default="development", validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"),
    )
    database_url: str = Field(
        default="sqlite:///./thalven.db", validation_alias=AliasChoices("DATABASE_URL", "POSTGRES_DSN"),
    )
    database_admin_url: str = Field(default="", validation_alias="DATABASE_ADMIN_URL")
    migrator_postgres_dsn: str = ""
    mcp_postgres_dsn: str = ""
    postgres_admin_password: SecretStr = SecretStr("")
    db_app_user: str = "thalven_app"
    db_app_password: SecretStr = SecretStr("")
    db_mcp_user: str = "thalven_readonly"
    db_mcp_password: SecretStr = SecretStr("")
    mcp_broker_url: str = Field(
        default="http://127.0.0.1:5000/mcp",
        validation_alias=AliasChoices("MCP_BROKER_URL", "MCP_TOOLBOX_URL"),
    )
    mcp_bearer_token: SecretStr = SecretStr("")
    jwt_secret_key: SecretStr = Field(
        default=SecretStr("thalven-local-development-key-change-before-deployment"),
        validation_alias=AliasChoices("JWT_SECRET_KEY", "SESSION_SIGNING_SECRET"),
    )
    gemini_api_key: SecretStr = Field(
        default=SecretStr(""), validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )
    cookie_secure: bool | None = None
    llm_model: str = "gemini-3.8-flash"
    fast_model: str = "gemini-3.5-flash-lite"
    embedding_model: str = "gemini-embedding-2"
    embedding_dim: int = Field(default=768, ge=128, le=3072)
    voice_stt_provider: str = "offline"
    voice_tts_provider: str = "offline"
    offline_test_mode: bool = True
    max_upload_mb: int = Field(default=10, ge=1, le=100)
    rate_limit_rpm: int = Field(default=60, ge=1, le=10000)
    gcp_project_id: str = ""
    gcp_region: str = "us-central1"
    demo_tenant_id: str = "gitlab-handbook"
    demo_user_id: str = "handbook-demo-user"
    demo_role: Literal["employee", "manager", "admin", "auditor"] = "employee"
    demo_department: Literal["Engineering", "Finance", "Legal", "People", "Security"] = "Engineering"

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env == "production":
            jwt_secret = self.jwt_secret_key.get_secret_value()
            if (len(jwt_secret) < 32 or jwt_secret == "thalven-local-development-key-change-before-deployment"
                    or jwt_secret.casefold().startswith(("replace-with", "change-me"))):
                raise ValueError("Set a unique SESSION_SIGNING_SECRET of at least 32 characters in production.")
            if self.database_url.startswith("sqlite:"):
                raise ValueError("Production DATABASE_URL must use PostgreSQL, not SQLite.")
            if self.offline_test_mode:
                raise ValueError("OFFLINE_TEST_MODE must be false in production.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one cached settings object for dependency injection."""
    return Settings()
