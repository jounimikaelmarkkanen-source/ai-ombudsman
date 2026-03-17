"""Application configuration using pydantic-settings.

Supports environment variables and .env file. All sensitive values
should be provided via environment, never hardcoded.
"""

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    Attributes:
        DATABASE_URL: SQLAlchemy async database URL.
        LLM_PROVIDER: Which LLM backend to use.
        LLM_BASE_URL: Base URL for Ollama or OpenAI-compatible API.
        LLM_MODEL: Model name to use for generation.
        LLM_API_KEY: API key for OpenAI-compatible providers.
        DEFAULT_LANGUAGE: Default response language.
        SUPPORTED_LANGUAGES: List of supported ISO 639-1 codes.
        APP_TITLE: Application display title.
        CORS_ORIGINS: Allowed CORS origins.
        ADMIN_API_KEY: Optional key protecting admin endpoints.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./ombudsman.db"

    # LLM provider: "ollama" | "openai" | "template"
    LLM_PROVIDER: str = "template"
    LLM_BASE_URL: str = "http://127.0.0.1:11434"
    LLM_MODEL: str = "qwen3:8b"
    LLM_API_KEY: str | None = None

    # Localisation
    DEFAULT_LANGUAGE: str = "fi"
    SUPPORTED_LANGUAGES: list[str] = ["fi", "en", "sv"]

    # App
    APP_TITLE: str = "AI-Ombudsman"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:5173",
        "http://localhost:3000",
        "http://localhost:4173",
    ]

    # Admin API key — if not set, admin endpoints are disabled
    ADMIN_API_KEY: str | None = None

    # Seed data on startup if DB is empty
    SEED_ON_STARTUP: bool = True

    # JWT authentication
    JWT_SECRET_KEY: str = "change-this-secret-in-production"
    JWT_EXPIRE_HOURS: int = 24

    # Analytics
    ANALYTICS_ENABLED: bool = True

    @field_validator("LLM_PROVIDER")
    @classmethod
    def validate_llm_provider(cls, v: str) -> str:
        """Validate that LLM_PROVIDER is one of the supported values."""
        allowed = {"ollama", "openai", "template"}
        if v not in allowed:
            raise ValueError(f"LLM_PROVIDER must be one of {allowed}, got '{v}'")
        return v

    @field_validator("DEFAULT_LANGUAGE")
    @classmethod
    def validate_default_language(cls, v: str) -> str:
        """Validate that DEFAULT_LANGUAGE is a supported language code."""
        allowed = {"fi", "en", "sv"}
        if v not in allowed:
            raise ValueError(f"DEFAULT_LANGUAGE must be one of {allowed}")
        return v


# Singleton instance used throughout the application
settings = Settings()
