"""Environment-backed application configuration."""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.providers.base import ProviderName


class Environment(StrEnum):
    """Supported application runtime profiles."""

    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"


class Settings(BaseSettings):
    """Validated VizMind application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="VIZMIND_",
        case_sensitive=False,
        extra="ignore",
    )

    service_name: str = "VizMind"
    version: str = "0.1.0"
    environment: Environment = Environment.DEVELOPMENT
    log_level: str = "INFO"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    llm_provider: ProviderName = ProviderName.OLLAMA
    llm_request_timeout_seconds: float = Field(default=60.0, gt=0.0)
    nvidia_api_key: SecretStr | None = None
    nvidia_base_url: str = "https://integrate.api.nvidia.com"
    nvidia_model: str = "meta/llama-3.1-8b-instruct"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"


@lru_cache
def load_settings() -> Settings:
    """Load and cache settings from environment variables and an optional .env."""
    return Settings()
