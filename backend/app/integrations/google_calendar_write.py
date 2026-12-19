"""Adds, updates and removes task events in a separate "Nexora tasks" calendar.

This is the only place Nexora writes to Google Calendar. It uses the narrow calendar.app.created
permission, which reaches only calendars Nexora created. The person's own calendars cannot be read or
changed through it. Every call here starts from a button the person pressed. Email text never reaches it.

An event carries only the task title and its time block. The source sentence and the email are never sent.
An access token is fetched for each request and is not kept.
"""

import httpx

from app.core.config import Settings
from app.core.token_store import TokenStore
from app.integrations.google_auth import GoogleAuthError, GoogleOAuthClient
from app.integrations.google_calendar import CalendarReconnectRequired, CalendarUnavailable

API = "https://www.googleapis.com/calendar/v3/calendars"
CALENDAR_NAME = "Nexora tasks"
SERVICE = "calendar_write"
EVENT_NOTE = "Added from Nexora. You can change or remove it here or in Nexora."


class GoogleCalendarWriter:
    source = "google"

    def __init__(
        self, settings: Settings, oauth: GoogleOAuthClient, tokens: TokenStore, user_id: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings, self._oauth, self._tokens, self._user_id = settings, oauth, tokens, user_id
        self._transport = transport

    def _access_token(self) -> str:
        stored = self._tokens.get(self._user_id, SERVICE)
        if stored is None:
            raise CalendarReconnectRequired
        try:
            return str(self._oauth.refresh_access_token(self._settings, stored.refresh_token)["access_token"])
        except GoogleAuthError as exc:
            if str(exc) == "invalid_grant":
                self._tokens.delete(self._user_id, SERVICE)  # permission was withdrawn at Google
                raise CalendarReconnectRequired from None
            raise CalendarUnavailable from None

    def _send(self, client: httpx.Client, method: str, url: str, **kwargs) -> httpx.Response:
        try:
            response = client.request(method, url, **kwargs)
        except httpx.HTTPError:
            raise CalendarUnavailable from None
        if response.status_code == 401:
            raise CalendarReconnectRequired
        return response

    def _client(self) -> httpx.Client:
        return httpx.Client(transport=self._transport, timeout=10,
                            headers={"Authorization": "Bearer " + self._access_token()})

    @staticmethod
    def _json(response: httpx.Response) -> dict:
        try:
            body = response.json()
        except ValueError:
            raise CalendarUnavailable from None
        if not isinstance(body, dict):
            raise CalendarUnavailable
        return body

    def _calendar_id(self, client: httpx.Client, zone_name: str, fresh: bool = False) -> str:
        stored = self._tokens.get(self._user_id, SERVICE)
        if stored is None:
            raise CalendarReconnectRequired
        if stored.extra and not fresh:
            return stored.extra
        response = self._send(client, "POST", API, json={"summary": CALENDAR_NAME, "timeZone": zone_name})
        if response.status_code not in (200, 201):
            raise CalendarUnavailable
        calendar_id = self._json(response).get("id")
        if not isinstance(calendar_id, str) or not calendar_id:
            raise CalendarUnavailable
        self._tokens.save(self._user_id, stored.refresh_token, stored.scope, SERVICE, extra=calendar_id)
        return calendar_id

    @staticmethod
    def _body(title: str, start_iso: str, end_iso: str, zone_name: str, task_id: str) -> dict:
        return {
            "summary": title[:200],
            "description": EVENT_NOTE,
            "start": {"dateTime": start_iso, "timeZone": zone_name},
            "end": {"dateTime": end_iso, "timeZone": zone_name},
            "reminders": {"useDefault": False},
            "extendedProperties": {"private": {"nexora_task": task_id}},
        }

    def upsert_event(self, task_id: str, title: str, start_iso: str, end_iso: str, zone_name: str,
                     event_id: str | None) -> str:
        """Create the event, or update it if event_id is known. Returns the event's id."""
        body = self._body(title, start_iso, end_iso, zone_name, task_id)
        with self._client() as client:
            calendar_id = self._calendar_id(client, zone_name)
            recreated = False
            for _ in range(3):
                if event_id:
                    response = self._send(client, "PATCH", f"{API}/{calendar_id}/events/{event_id}", json=body)
                    if response.status_code in (404, 410):
                        event_id = None  # removed in Google Calendar (or its calendar was), so add it again
                        continue
                else:
                    response = self._send(client, "POST", f"{API}/{calendar_id}/events", json=body)
                    if response.status_code == 404 and not recreated:
                        calendar_id = self._calendar_id(client, zone_name, fresh=True)  # the calendar was deleted
                        recreated = True
                        continue
                if response.status_code not in (200, 201):
                    raise CalendarUnavailable
                saved = self._json(response).get("id")
                if not isinstance(saved, str) or not saved:
                    raise CalendarUnavailable
                return saved
        raise CalendarUnavailable

    def delete_event(self, event_id: str) -> None:
        stored = self._tokens.get(self._user_id, SERVICE)
        if stored is None:
            raise CalendarReconnectRequired
        if not stored.extra:
            return  # no calendar was ever created, so there is nothing to remove
        with self._client() as client:
            response = self._send(client, "DELETE", f"{API}/{stored.extra}/events/{event_id}")
        if response.status_code not in (200, 204, 404, 410):
            raise CalendarUnavailable

    def delete_calendar(self) -> None:
        """Removes the whole Nexora tasks calendar. Used when the person deletes their data."""
        stored = self._tokens.get(self._user_id, SERVICE)
        if stored is None or not stored.extra:
            return
        with self._client() as client:
            response = self._send(client, "DELETE", f"{API}/{stored.extra}")
        if response.status_code not in (200, 204, 404, 410):
            raise CalendarUnavailable


class SampleCalendarWriter:
    """For synthetic test users. Nothing is sent anywhere, and the interface says so."""

    source = "sample"

    def upsert_event(self, task_id: str, title: str, start_iso: str, end_iso: str, zone_name: str,
                     event_id: str | None) -> str:
        return event_id or f"sample-{task_id}"

    def delete_event(self, event_id: str) -> None:
        return None

    def delete_calendar(self) -> None:
        return None
