"""Validated runtime settings for the enterprise assistant."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-backed settings; local operation is the safe default."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "demo", "test", "production"] = "development"
    database_url: str = "sqlite:///./thalven.db"
    database_admin_url: str = ""
    jwt_secret_key: SecretStr = SecretStr("thalven-local-development-key-change-before-deployment")
    gemini_api_key: SecretStr = SecretStr("")
    llm_model: str = "gemini-3.8-flash"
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
            if len(jwt_secret) < 32:
                raise ValueError("JWT_SECRET_KEY must contain at least 32 characters in production.")
            if self.database_url.startswith("sqlite:"):
                raise ValueError("Production DATABASE_URL must use PostgreSQL, not SQLite.")
            if self.offline_test_mode:
                raise ValueError("OFFLINE_TEST_MODE must be false in production.")
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one cached settings object for dependency injection."""
    return Settings()
