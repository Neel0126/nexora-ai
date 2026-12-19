"""Read-only Gmail client (gmail.readonly only; send, modify and delete are never requested).

An access token is fetched from the stored refresh token for each request and is not kept.
Message bodies are cleaned to text, returned to the caller, and never stored or logged.
"""

import base64
from datetime import UTC, datetime
from email.utils import parseaddr
from html import unescape

import httpx

from app.core.config import Settings
from app.core.token_store import TokenStore
from app.integrations.fake_inbox import InboxMessage, InboxMessageSummary
from app.integrations.google_auth import GoogleAuthError, GoogleOAuthClient
from app.utils.email_text import clean_body, html_to_text

API = "https://gmail.googleapis.com/gmail/v1/users/me"
SNIPPET_LENGTH = 120


class GmailReconnectRequired(Exception):
    """Permission was revoked or expired. The user must connect Gmail again."""


class GmailUnavailable(Exception):
    """Gmail could not be reached or refused for a reason a reconnect will not fix."""


def _decode(data: str) -> str:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def extract_body(payload: dict) -> str:
    """Prefer text/plain. Fall back to converted HTML. Attachments are ignored."""
    plain: list[str] = []
    html: list[str] = []

    def walk(part: dict, depth: int = 0) -> None:
        if depth > 8 or part.get("filename"):
            return
        mime, data = part.get("mimeType", ""), (part.get("body") or {}).get("data")
        if data and mime == "text/plain":
            plain.append(_decode(data))
        elif data and mime == "text/html":
            html.append(_decode(data))
        for child in part.get("parts") or []:
            walk(child, depth + 1)

    walk(payload)
    if any(chunk.strip() for chunk in plain):
        return clean_body("\n".join(plain))
    return clean_body(html_to_text("\n".join(html)))


def _header(payload: dict, name: str) -> str:
    for item in payload.get("headers") or []:
        if str(item.get("name", "")).lower() == name.lower():
            return str(item.get("value", ""))
    return ""


def _received(internal_date: str | None) -> str:
    try:
        return datetime.fromtimestamp(int(internal_date) / 1000, UTC).isoformat()
    except (TypeError, ValueError):
        return datetime.now(UTC).isoformat()


def _sender(value: str) -> str:
    name, address = parseaddr(value)
    return f"{name} <{address}>" if name and address else (address or value)[:200]


class GmailInbox:
    """Same methods as FakeInbox, backed by the signed-in user's Gmail."""

    source = "gmail"

    def __init__(
        self, settings: Settings, oauth: GoogleOAuthClient, tokens: TokenStore, user_id: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings, self._oauth, self._tokens, self._user_id = settings, oauth, tokens, user_id
        self._transport = transport

    def _access_token(self) -> str:
        stored = self._tokens.get(self._user_id)
        if stored is None:
            raise GmailReconnectRequired
        try:
            return str(self._oauth.refresh_access_token(self._settings, stored.refresh_token)["access_token"])
        except GoogleAuthError as exc:
            if str(exc) == "invalid_grant":
                self._tokens.delete(self._user_id)  # permission was revoked at Google
                raise GmailReconnectRequired from None
            raise GmailUnavailable from None

    def _get(self, client: httpx.Client, path: str, params: dict) -> dict | None:
        try:
            response = client.get(API + path, params=params)
        except httpx.HTTPError:
            raise GmailUnavailable from None
        if response.status_code == 401:
            raise GmailReconnectRequired
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise GmailUnavailable
        try:
            return response.json()
        except ValueError:
            raise GmailUnavailable from None

    def _client(self) -> httpx.Client:
        return httpx.Client(
            transport=self._transport, timeout=10,
            headers={"Authorization": "Bearer " + self._access_token()},
        )

    def list_recent_messages(self, max_results: int = 10) -> list[InboxMessageSummary]:
        with self._client() as client:
            listing = self._get(client, "/messages", {
                "maxResults": max_results, "labelIds": "INBOX", "fields": "messages/id",
            }) or {}
            summaries = []
            for item in listing.get("messages") or []:
                meta = self._get(client, "/messages/" + item["id"], {
                    "format": "metadata", "metadataHeaders": ["From", "Subject"],
                    "fields": "id,threadId,snippet,internalDate,payload/headers",
                })
                if meta:
                    summaries.append(self._summary(meta))
            return summaries

    def get_message(self, message_id: str) -> InboxMessage | None:
        with self._client() as client:
            message = self._get(client, "/messages/" + message_id, {"format": "full"})
        if message is None:
            return None
        body = extract_body(message.get("payload") or {})
        return InboxMessage(**self._summary(message).model_dump(), body=body)

    @staticmethod
    def _summary(message: dict) -> InboxMessageSummary:
        payload = message.get("payload") or {}
        return InboxMessageSummary(
            id=str(message["id"]), thread_id=str(message.get("threadId", message["id"])),
            sender=_sender(_header(payload, "From")),
            subject=(_header(payload, "Subject") or "(no subject)")[:300],
            snippet=" ".join(unescape(str(message.get("snippet", ""))).split())[:SNIPPET_LENGTH],
            received_at=_received(message.get("internalDate")), source="gmail",
        )
