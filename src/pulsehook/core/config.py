"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from pulsehook import __version__


class Settings(BaseSettings):
    """Runtime settings for the PulseHook API."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "PulseHook API"
    service_slug: str = "pulsehook-api"
    app_version: str = __version__
    environment: Literal["development", "staging", "production", "test"] = "development"
    api_prefix: str = "/api/v1"
    docs_enabled: bool = True
    database_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
