"""Google sign-in with OpenID Connect, PKCE, state and nonce.

Sign-in asks Google for identity plus read-only Gmail and read-only Calendar in one consent
screen, so the person sees everything the app will use before agreeing. Google lets them untick
either one, and only what is granted is kept. The refresh token is stored encrypted
(app.core.token_store). Gmail and Calendar can also be connected later from Settings. Send and
write scopes are never requested.
"""

import base64
from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
from urllib.parse import urlencode

import httpx

from app.core.config import Settings

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"
GMAIL_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
SIGN_IN_SCOPES = ("openid", "email", "profile")
# Everything asked for at sign-in. Read-only only: never send or modify scopes.
READ_ONLY_SCOPES = (
    GMAIL_SCOPE,
    CALENDAR_SCOPE,
)
SIGN_IN_ACCESS_SCOPES = (*SIGN_IN_SCOPES, *READ_ONLY_SCOPES)
# Asked for separately, only when the person chooses to let Nexora add task events. It reaches only calendars
# that Nexora itself creates (the "Nexora tasks" calendar). It cannot see or change their other calendars.
CALENDAR_WRITE_SCOPE = "https://www.googleapis.com/auth/calendar.app.created"


class GoogleAuthError(Exception):
    """Sign-in failed. The message is a short code safe to show in a URL."""


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str
    name: str


def get_oauth_configuration_status(settings: Settings) -> dict[str, object]:
    """Report whether Google OAuth client credentials are configured."""
    return {
        "configured": bool(settings.google_client_id and settings.google_client_secret),
        "redirect_uri": settings.google_redirect_uri,
        "scopes": list(SIGN_IN_ACCESS_SCOPES),
    }


def pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def build_authorization_url(
    settings: Settings, state: str, code_verifier: str, nonce: str,
    scopes: tuple[str, ...] = SIGN_IN_SCOPES, extra: dict[str, str] | None = None,
) -> str:
    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "state": state,
        "nonce": nonce,
        "code_challenge": pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    query.update(extra or {})
    return AUTH_ENDPOINT + "?" + urlencode(query)


def _decode_segment(segment: str) -> dict:
    padded = segment + "=" * (-len(segment) % 4)
    return json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))


def identity_from_id_token(id_token: str, settings: Settings, nonce: str) -> GoogleIdentity:
    """Validate the claims of an ID token received directly from Google's token endpoint.

    OpenID Connect Core 3.1.3.7 allows the TLS connection to the token endpoint to
    authenticate the issuer instead of checking the signature. Never accept an ID token
    from the browser with this function.
    """
    try:
        claims = _decode_segment(id_token.split(".")[1])
    except Exception:
        raise GoogleAuthError("invalid_token") from None
    now = datetime.now(UTC).timestamp()
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleAuthError("invalid_token")
    audience = claims.get("aud")
    if audience != settings.google_client_id and not (
        isinstance(audience, list) and settings.google_client_id in audience
    ):
        raise GoogleAuthError("invalid_token")
    if not isinstance(claims.get("exp"), (int, float)) or claims["exp"] <= now:
        raise GoogleAuthError("invalid_token")
    if claims.get("nonce") != nonce:
        raise GoogleAuthError("invalid_token")
    if claims.get("email_verified") is not True or not claims.get("email") or not claims.get("sub"):
        raise GoogleAuthError("unverified_email")
    return GoogleIdentity(
        subject=str(claims["sub"]),
        email=str(claims["email"]).lower(),
        name=str(claims.get("name") or claims["email"])[:120],
    )


class GoogleOAuthClient:
    """Exchanges an authorization code. Replace in tests through app.state.google_oauth."""

    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self.transport = transport

    def exchange_code(self, settings: Settings, code: str, code_verifier: str) -> dict:
        data = {
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        }
        try:
            with httpx.Client(transport=self.transport, timeout=10) as client:
                response = client.post(TOKEN_ENDPOINT, data=data)
            response.raise_for_status()
            return response.json()
        except Exception:
            raise GoogleAuthError("token_exchange_failed") from None

    def refresh_access_token(self, settings: Settings, refresh_token: str) -> dict:
        """Returns {access_token, expires_in}. ``invalid_grant`` means the user must reconnect."""
        data = {
            "refresh_token": refresh_token,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "grant_type": "refresh_token",
        }
        try:
            with httpx.Client(transport=self.transport, timeout=10) as client:
                response = client.post(TOKEN_ENDPOINT, data=data)
        except Exception:
            raise GoogleAuthError("token_exchange_failed") from None
        if response.status_code in (400, 401):
            raise GoogleAuthError("invalid_grant")
        try:
            response.raise_for_status()
            result = response.json()
            if not result.get("access_token"):
                raise ValueError
            return result
        except Exception:
            raise GoogleAuthError("token_exchange_failed") from None

    def revoke(self, token: str) -> bool:
        """Ask Google to invalidate the token. False when Google could not be reached or refused."""
        try:
            with httpx.Client(transport=self.transport, timeout=10) as client:
                return client.post(REVOKE_ENDPOINT, data={"token": token}).status_code == 200
        except Exception:
            return False
