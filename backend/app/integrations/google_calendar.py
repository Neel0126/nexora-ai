"""Read-only Google Calendar client (calendar.readonly only; no event is ever created, changed or deleted).

An access token is fetched from the stored refresh token for each request and is not kept.
Only the fields needed for a schedule view are requested: no description, attendees or links.
Event titles are untrusted text. They are shown as text and never acted on.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import httpx

from app.core.config import Settings
from app.core.token_store import TokenStore
from app.integrations.google_auth import GoogleAuthError, GoogleOAuthClient
from app.schemas.briefing import CalendarEventSummary

API = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
MAX_EVENTS = 50
MAX_RANGE_EVENTS = 250
MAX_RANGE_DAYS = 42  # a month view: six weeks
TITLE_LENGTH = 200


class CalendarReconnectRequired(Exception):
    """Permission was revoked or expired. The user must connect Calendar again."""


class CalendarUnavailable(Exception):
    """Calendar could not be reached or refused for a reason a reconnect will not fix."""


def day_bounds(local_date: date, zone: ZoneInfo) -> tuple[datetime, datetime]:
    start = datetime.combine(local_date, time.min, zone)
    return start, datetime.combine(local_date + timedelta(days=1), time.min, zone)


def _title(item: dict) -> str:
    return " ".join(str(item.get("summary") or "").split())[:TITLE_LENGTH] or "(no title)"


def to_summary(item: dict) -> CalendarEventSummary | None:
    """One Google event as a summary, or None for cancelled or malformed events."""
    if item.get("status") == "cancelled" or not item.get("id"):
        return None
    start, end = item.get("start") or {}, item.get("end") or {}
    if "dateTime" in start and "dateTime" in end:
        return CalendarEventSummary(id=str(item["id"]), title=_title(item),
                                    start_iso=str(start["dateTime"]), end_iso=str(end["dateTime"]))
    if "date" in start and "date" in end:
        return CalendarEventSummary(id=str(item["id"]), title=_title(item), is_all_day=True,
                                    start_iso=str(start["date"]), end_iso=str(end["date"]))
    return None


class GoogleCalendarClient:
    source = "google"

    def __init__(
        self, settings: Settings, oauth: GoogleOAuthClient, tokens: TokenStore, user_id: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings, self._oauth, self._tokens, self._user_id = settings, oauth, tokens, user_id
        self._transport = transport

    def _access_token(self) -> str:
        stored = self._tokens.get(self._user_id, "calendar")
        if stored is None:
            raise CalendarReconnectRequired
        try:
            return str(self._oauth.refresh_access_token(self._settings, stored.refresh_token)["access_token"])
        except GoogleAuthError as exc:
            if str(exc) == "invalid_grant":
                self._tokens.delete(self._user_id, "calendar")  # permission was revoked at Google
                raise CalendarReconnectRequired from None
            raise CalendarUnavailable from None

    def list_events_for_day(self, local_date: date, zone: ZoneInfo) -> list[CalendarEventSummary]:
        return self._list(local_date, local_date + timedelta(days=1), zone, MAX_EVENTS)

    def list_events_between(self, first: date, last_exclusive: date, zone: ZoneInfo) -> list[CalendarEventSummary]:
        """Events from the start of `first` up to the start of `last_exclusive`, in the person's zone."""
        return self._list(first, last_exclusive, zone, MAX_RANGE_EVENTS)

    def _list(self, first: date, last_exclusive: date, zone: ZoneInfo, limit: int) -> list[CalendarEventSummary]:
        begins = datetime.combine(first, time.min, zone)
        ends = datetime.combine(last_exclusive, time.min, zone)
        params = {
            "timeMin": begins.isoformat(), "timeMax": ends.isoformat(), "singleEvents": "true",
            "orderBy": "startTime", "maxResults": limit, "timeZone": str(zone),
            "fields": "items(id,status,summary,start,end)",
        }
        try:
            with httpx.Client(transport=self._transport, timeout=10,
                              headers={"Authorization": "Bearer " + self._access_token()}) as client:
                response = client.get(API, params=params)
        except httpx.HTTPError:
            raise CalendarUnavailable from None
        if response.status_code == 401:
            raise CalendarReconnectRequired
        if response.status_code != 200:
            raise CalendarUnavailable
        try:
            body = response.json()
        except ValueError:
            raise CalendarUnavailable from None
        items = body.get("items") if isinstance(body, dict) else None
        if not isinstance(items, list):
            if isinstance(body, dict) and "items" not in body:
                items = []  # Google omits "items" when there are no events
            else:
                raise CalendarUnavailable
        events = [event for item in items if isinstance(item, dict) and (event := to_summary(item))]
        return events


class SampleCalendar:
    """Synthetic, clearly labelled events for development test users. Never shown as a real calendar."""

    source = "sample"

    def list_events_between(self, first: date, last_exclusive: date, zone: ZoneInfo) -> list[CalendarEventSummary]:
        """A few labelled samples: a stand-up on Mondays, a review on Thursdays and a holiday on the 25th."""
        events: list[CalendarEventSummary] = []
        day = first
        while day < last_exclusive:
            def at(hour: int, minute: int = 0, day=day) -> str:
                return datetime.combine(day, time(hour, minute), zone).isoformat()
            if day.weekday() == 0:
                events.append(CalendarEventSummary(id=f"sample-standup-{day}", title="Team stand-up (sample)",
                                                   start_iso=at(10), end_iso=at(10, 30)))
            if day.weekday() == 3:
                events.append(CalendarEventSummary(id=f"sample-review-{day}", title="Design review (sample)",
                                                   start_iso=at(14), end_iso=at(15, 30)))
            if day.day == 25:
                events.append(CalendarEventSummary(id=f"sample-holiday-{day}", title="Campus holiday (sample)",
                                                   is_all_day=True, start_iso=day.isoformat(),
                                                   end_iso=(day + timedelta(days=1)).isoformat()))
            day += timedelta(days=1)
        return events

    def list_events_for_day(self, local_date: date, zone: ZoneInfo) -> list[CalendarEventSummary]:
        def at(hour: int, minute: int = 0) -> str:
            return datetime.combine(local_date, time(hour, minute), zone).isoformat()

        return [
            CalendarEventSummary(id="sample-1", title="Team stand-up (sample)", start_iso=at(10), end_iso=at(10, 30)),
            CalendarEventSummary(id="sample-2", title="Design review (sample)", start_iso=at(14), end_iso=at(15, 30)),
            CalendarEventSummary(id="sample-3", title="Campus holiday (sample)", is_all_day=True,
                                 start_iso=local_date.isoformat(), end_iso=(local_date + timedelta(days=1)).isoformat()),
        ]
