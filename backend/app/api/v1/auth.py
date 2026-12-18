"""Authentication endpoints (Google OAuth read-only status and disconnect)."""

from fastapi import APIRouter

from app.integrations.google_auth import get_oauth_configuration_status

router = APIRouter()


@router.get("/status")
def auth_status() -> dict[str, object]:
    """Return Google OAuth configuration and connection status."""
    return {
        "connected": False,
        "google_oauth": get_oauth_configuration_status(),
    }
