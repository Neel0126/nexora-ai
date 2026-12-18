"""Google Calendar read-only client placeholder."""

from datetime import date

from app.schemas.briefing import CalendarEventSummary


class GoogleCalendarClient:
    """Placeholder read-only Google Calendar client."""

    def list_events_for_day(self, local_date: date) -> list[CalendarEventSummary]:
        return []
