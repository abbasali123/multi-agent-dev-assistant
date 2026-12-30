"""Typed, validated application settings loaded from environment / .env."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Provider = Literal["openai", "google_genai"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # LLM
    llm_provider: Provider = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_temperature: float = Field(0.2, ge=0.0, le=2.0)
    openai_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None

    # Workflow limits
    max_review_rounds: int = Field(2, ge=0, le=5)  # developer<->reviewer revision loops
    max_test_fixes: int = Field(2, ge=0, le=5)  # developer<->tester fix loops
    max_tasks: int = Field(8, ge=1, le=15)
    max_files: int = Field(40, ge=1, le=200)
    max_file_kb: int = Field(64, ge=1, le=512)
    max_concurrent_runs: int = Field(2, ge=1, le=16)

    # Sandbox for running generated tests
    sandbox: Literal["subprocess", "docker"] = "subprocess"
    sandbox_image: str = "devteam-sandbox:latest"
    sandbox_timeout_s: int = Field(60, ge=5, le=600)
    sandbox_memory_mb: int = Field(256, ge=64, le=4096)

    # GitHub publishing (optional)
    github_token: SecretStr | None = None
    github_api_url: str = "https://api.github.com"

    # Database
    database_url: str = "sqlite:///data/devteam.db"
    auto_create_tables: bool = True

    # API
    api_key: SecretStr | None = None
    cors_origins: str = "http://localhost:5173"

    # LangSmith
    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_project: str = "multi-agent-dev-assistant"
    langsmith_endpoint: str = "https://api.smith.langchain.com"

    log_level: str = "INFO"
    demo_mode: bool = False

    @field_validator(
        "openai_api_key", "google_api_key", "github_token", "api_key", "langsmith_api_key",
        mode="before",
    )  # fmt: skip
    @classmethod
    def _blank_is_none(cls, value):
        """`KEY=` in .env means 'not set', not an empty value."""
        return None if isinstance(value, str) and not value.strip() else value

    def missing_credentials(self) -> list[str]:
        if self.demo_mode:
            return []
        problems: list[str] = []
        if self.llm_provider == "openai" and not self.openai_api_key:
            problems.append("OPENAI_API_KEY is not set")
        if self.llm_provider == "google_genai" and not self.google_api_key:
            problems.append("GOOGLE_API_KEY is not set")
        if self.langsmith_tracing and not self.langsmith_api_key:
            problems.append("LANGSMITH_TRACING is true but LANGSMITH_API_KEY is not set")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()


def configure_environment(settings: Settings) -> None:
    """Export keys that LangChain / LangSmith SDKs read from os.environ."""
    logging.basicConfig(
        level=settings.log_level.upper(),
        format="%(asctime)s %(levelname)-8s %(name)s: %(message)s",
    )
    for name, secret in {
        "OPENAI_API_KEY": settings.openai_api_key,
        "GOOGLE_API_KEY": settings.google_api_key,
        "LANGSMITH_API_KEY": settings.langsmith_api_key,
    }.items():
        if secret:
            os.environ[name] = secret.get_secret_value()
    os.environ["LANGSMITH_TRACING"] = "true" if settings.langsmith_tracing else "false"
    os.environ["LANGSMITH_PROJECT"] = settings.langsmith_project
    os.environ["LANGSMITH_ENDPOINT"] = settings.langsmith_endpoint
