"""Authentication endpoints (Google OAuth read-only status)."""

from fastapi import APIRouter, Depends

from app.core.config import Settings
from app.core.dependencies import get_app_settings
from app.integrations.google_auth import get_oauth_configuration_status

router = APIRouter()


@router.get("/status")
def auth_status(settings: Settings = Depends(get_app_settings)) -> dict[str, object]:
    """Return Google OAuth configuration and connection status."""
    return {
        "connected": False,
        "google_oauth": get_oauth_configuration_status(settings),
    }
