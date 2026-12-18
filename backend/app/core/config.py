"""Read process environment at application creation. No implicit .env loading."""

from dataclasses import dataclass, field
from functools import lru_cache
import os


def _env(name: str, default: str = ""):
    return field(default_factory=lambda: os.getenv(name, default), repr=False)


def _origins() -> list[str]:
    defaults = "http://localhost:5173,http://127.0.0.1:5173"
    return [item.strip() for item in os.getenv("CORS_ORIGINS", defaults).split(",")
            if item.strip() and item.strip() != "*"]


@dataclass(frozen=True)
class Settings:
    app_name: str = _env("APP_NAME", "Nexora")
    app_version: str = _env("APP_VERSION", "0.1.0")
    environment: str = _env("ENVIRONMENT", "development")
    api_v1_prefix: str = _env("API_V1_PREFIX", "/api/v1")
    cors_origins: list[str] = field(default_factory=_origins)
    mongodb_db: str = _env("MONGODB_DB", "productivity_copilot")
    google_client_id: str = _env("GOOGLE_CLIENT_ID")
    google_client_secret: str = _env("GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = _env("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/v1/auth/google/callback")
    gemini_api_key: str = _env("GEMINI_API_KEY")


@lru_cache
def get_settings() -> Settings:
    return Settings()
