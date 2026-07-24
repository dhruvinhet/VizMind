"""Environment-backed application configuration."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path
from tempfile import gettempdir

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
    version: str = "1.0.0"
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
    data_directory: Path = Field(default_factory=lambda: Path(gettempdir()) / "vizmind")
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, ge=1024)
    max_dataset_rows: int = Field(default=100_000, ge=1)
    max_dataset_columns: int = Field(default=500, ge=1)
    max_dataset_cells: int = Field(default=5_000_000, ge=1)
    max_cell_characters: int = Field(default=1_000_000, ge=1)
    max_xlsx_entries: int = Field(default=10_000, ge=1)
    max_xlsx_expanded_bytes: int = Field(default=250 * 1024 * 1024, ge=1024)
    max_xlsx_compression_ratio: float = Field(default=100.0, ge=1.0)
    upload_ttl_seconds: int = Field(default=86_400, ge=60)
    workflow_ttl_seconds: int = Field(default=2_592_000, ge=60)
    health_check_timeout_seconds: float = Field(default=2.0, gt=0.0, le=30.0)
    max_concurrent_workflows: int = Field(default=4, ge=1, le=64)


@lru_cache
def load_settings() -> Settings:
    """Load and cache settings from environment variables and an optional .env."""
    return Settings()
