"""Read process environment at application creation. No implicit .env loading."""

from dataclasses import dataclass, field
from functools import lru_cache
import os
from pathlib import Path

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

    # Hosting. ALLOWED_HOSTS lists the host names the server answers to (no ports, no schemes).
    # FRONTEND_DIST, when it names the built frontend folder, makes this server serve the app itself,
    # so the page and the API share one origin and cookies stay simple.
    allowed_hosts_setting: str = _env("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
    frontend_dist: str = _env("FRONTEND_DIST")
    # Rate limits are on outside development. RATE_LIMIT=on|off overrides that.
    rate_limit_setting: str = _env("RATE_LIMIT")
    # How many reverse proxies sit in front (0 = none). Only then is X-Forwarded-For believed,
    # counted from the right, so a client cannot choose its own address.
    trusted_proxy_count: int = field(default_factory=lambda: int(os.getenv("TRUSTED_PROXY_COUNT", "0") or 0), repr=False)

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

    @property
    def allowed_hosts(self) -> list[str]:
        return [h.strip().lower() for h in self.allowed_hosts_setting.split(",") if h.strip() and h.strip() != "*"]

    @property
    def rate_limit_enabled(self) -> bool:
        value = self.rate_limit_setting.strip().lower()
        if value in {"on", "off"}:
            return value == "on"
        return not self.is_development

    @property
    def frontend_dist_path(self) -> Path | None:
        path = Path(self.frontend_dist) if self.frontend_dist.strip() else None
        return path if path and (path / "index.html").is_file() else None

    def production_problems(self) -> list[str]:
        """What is wrong with this configuration for a real deployment. Names only, never values."""
        if self.is_development:
            return []
        problems: list[str] = []
        raw_mode = self.auth_mode_setting.strip().lower()
        if raw_mode and raw_mode != "google":
            problems.append("AUTH_MODE must be google (or unset) outside development")
        if not (self.google_client_id and self.google_client_secret):
            problems.append("GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are required")
        if not self.allowed_test_users:
            problems.append("ALLOWED_TEST_USERS must list the people allowed to sign in")

        def public_https(url: str) -> bool:
            return url.startswith("https://") and not any(h in url for h in ("localhost", "127.0.0.1", "[::1]"))
        if not public_https(self.google_redirect_uri):
            problems.append("GOOGLE_REDIRECT_URI must be a public https URL")
        if not public_https(self.frontend_url):
            problems.append("FRONTEND_URL must be a public https URL")
        if not self.cors_origins or not all(public_https(o) for o in self.cors_origins):
            problems.append("CORS_ORIGINS must list public https origins only")
        if not self.mongodb_uri:
            problems.append("MONGODB_URI is required, or tasks and sessions would be lost on restart")
        try:
            from cryptography.fernet import Fernet
            Fernet(self.token_encryption_key.encode("ascii"))
        except Exception:
            problems.append("TOKEN_ENCRYPTION_KEY must be a valid Fernet key")
        hosts = self.allowed_hosts
        if not hosts or set(hosts) <= {"localhost", "127.0.0.1", "testserver"}:
            problems.append("ALLOWED_HOSTS must name the public host")
        if self.review_provider_setting.strip().lower() == "gemini" and not self.gemini_api_key:
            problems.append("REVIEW_PROVIDER=gemini needs GEMINI_API_KEY")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
