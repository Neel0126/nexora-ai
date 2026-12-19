"""Google sign-in with OpenID Connect, PKCE, state and nonce.

Week 2 asks only for identity scopes. Gmail and Calendar read-only scopes are
requested later (Weeks 3 and 6), when their encrypted token storage exists.
No Google access or refresh token is stored in Week 2.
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
GOOGLE_ISSUERS = {"https://accounts.google.com", "accounts.google.com"}
SIGN_IN_SCOPES = ("openid", "email", "profile")
# Requested in later weeks with incremental authorization. Never send or modify scopes.
READ_ONLY_SCOPES = (
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
)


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
        "scopes": list(SIGN_IN_SCOPES),
    }


def pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def build_authorization_url(settings: Settings, state: str, code_verifier: str, nonce: str) -> str:
    query = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": " ".join(SIGN_IN_SCOPES),
        "state": state,
        "nonce": nonce,
        "code_challenge": pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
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
        self._transport = transport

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
            with httpx.Client(transport=self._transport, timeout=10) as client:
                response = client.post(TOKEN_ENDPOINT, data=data)
            response.raise_for_status()
            return response.json()
        except Exception:
            raise GoogleAuthError("token_exchange_failed") from None
