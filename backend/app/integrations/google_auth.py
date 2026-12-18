"""Google OAuth 2.0 read-only integration placeholder."""

from app.core.config import Settings

READ_ONLY_SCOPES = (
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
)


def get_oauth_configuration_status(settings: Settings) -> dict[str, object]:
    """Report whether Google OAuth client credentials are configured."""
    return {
        "configured": bool(settings.google_client_id and settings.google_client_secret),
        "redirect_uri": settings.google_redirect_uri,
        "scopes": list(READ_ONLY_SCOPES),
    }
