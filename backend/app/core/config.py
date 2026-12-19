"""Read process environment at application creation. No implicit .env loading."""

from dataclasses import dataclass, field
from functools import lru_cache
import os

AUTH_MODES = ("local", "dev", "google")
REVIEW_PROVIDERS = ("local", "gemini")
DEV_TEST_USERS = "test1@nexora.test,test2@nexora.test"


def _env(name: str, default: str = ""):
    return field(default_factory=lambda: os.getenv(name, default), repr=False)


def _float_env(name: str, default: float):
    def read() -> float:
        try:
            return float(os.getenv(name, str(default)))
        except ValueError:
            return default
    return field(default_factory=read, repr=False)


def _origins() -> list[str]:
    defaults = "http://localhost:5173,http://127.0.0.1:5173"
    return [item.strip() for item in os.getenv("CORS_ORIGINS", defaults).split(",")
            if item.strip() and item.strip() != "*"]


@dataclass(frozen=True)
class Settings:
    app_name: str = _env("APP_NAME", "Nexora")
    app_version: str = _env("APP_VERSION", "0.2.0")
    environment: str = _env("ENVIRONMENT", "development")
    api_v1_prefix: str = _env("API_V1_PREFIX", "/api/v1")
    cors_origins: list[str] = field(default_factory=_origins)
    frontend_url: str = _env("FRONTEND_URL", "http://127.0.0.1:5173")
    mongodb_db: str = _env("MONGODB_DB", "productivity_copilot")
    # Empty means tasks stay in memory and are lost on restart. Set it to save tasks in MongoDB.
    mongodb_uri: str = _env("MONGODB_URI")

    # Authentication. Empty AUTH_MODE resolves to "local" in development and "google" elsewhere.
    auth_mode_setting: str = _env("AUTH_MODE")
    allowed_test_users_setting: str = _env("ALLOWED_TEST_USERS")
    session_ttl_hours: float = _float_env("SESSION_TTL_HOURS", 8)
    google_client_id: str = _env("GOOGLE_CLIENT_ID")
    google_client_secret: str = _env("GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = _env(
        "GOOGLE_REDIRECT_URI", "http://127.0.0.1:5173/api/v1/auth/google/callback"
    )

    # Gmail read-only access. Refresh tokens are encrypted with this Fernet key before storage.
    # Generate one with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # In development a throwaway key is used when this is empty (tokens are in memory anyway).
    token_encryption_key: str = _env("TOKEN_ENCRYPTION_KEY")

    # AI review. Keys stay on the server and are never returned or logged.
    review_provider_setting: str = _env("REVIEW_PROVIDER", "local")
    gemini_api_key: str = _env("GEMINI_API_KEY")
    gemini_model: str = _env("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_timeout_seconds: float = _float_env("GEMINI_TIMEOUT_SECONDS", 12)

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def auth_mode(self) -> str:
        mode = self.auth_mode_setting.strip().lower()
        if not mode:
            return "local" if self.is_development else "google"
        if mode not in AUTH_MODES or (mode in {"local", "dev"} and not self.is_development):
            # Unknown values and development shortcuts outside development fail closed.
            return "google"
        return mode

    @property
    def allowed_test_users(self) -> frozenset[str]:
        raw = self.allowed_test_users_setting
        if not raw.strip() and self.auth_mode == "dev":
            raw = DEV_TEST_USERS
        return frozenset(item.strip().lower() for item in raw.split(",") if item.strip())

    @property
    def review_provider(self) -> str:
        value = self.review_provider_setting.strip().lower()
        return value if value in REVIEW_PROVIDERS else "local"

    @property
    def secure_cookies(self) -> bool:
        return not self.is_development


@lru_cache
def get_settings() -> Settings:
    return Settings()
