"""Reading a month of Google Calendar events for the month view. Read-only, and failures never hide tasks."""

from datetime import date
from urllib.parse import parse_qs
import unittest

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import httpx
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.core.token_store import TokenStore
from app.integrations.google_auth import CALENDAR_SCOPE
from app.integrations.google_calendar import (
    MAX_RANGE_EVENTS, CalendarReconnectRequired, CalendarUnavailable, GoogleCalendarClient, SampleCalendar,
)
from app.main import create_app
from tests.test_week3_gmail import REFRESH
from tests.test_week6_calendar import Oauth

BASE = "/api/v1"
IST = ZoneInfo("Asia/Kolkata")


class RangeClientTests(unittest.TestCase):
    def setUp(self):
        self.tokens = TokenStore(Fernet.generate_key().decode())
        self.tokens.save("u1", REFRESH, CALENDAR_SCOPE, "calendar")
        self.requests, self.status = [], 200
        self.body = {"items": [
            {"id": "a", "summary": "Stand-up", "start": {"dateTime": "2026-12-07T10:00:00+05:30"}, "end": {"dateTime": "2026-12-07T10:30:00+05:30"}},
            {"id": "h", "summary": "Holiday", "start": {"date": "2026-12-25"}, "end": {"date": "2026-12-26"}},
        ]}

    def client(self):
        def handler(request):
            self.requests.append(request)
            return httpx.Response(self.status, json=self.body)
        return GoogleCalendarClient(Settings(), Oauth(), self.tokens, "u1", httpx.MockTransport(handler))

    def test_one_read_only_request_covers_the_whole_range(self):
        events = self.client().list_events_between(date(2026, 11, 30), date(2027, 1, 4), IST)
        self.assertEqual([e.title for e in events], ["Stand-up", "Holiday"])
        self.assertTrue(events[1].is_all_day)
        self.assertEqual(len(self.requests), 1)
        request = self.requests[0]
        self.assertEqual(request.method, "GET")
        query = parse_qs(request.url.query.decode())
        self.assertEqual(query["timeMin"], ["2026-11-30T00:00:00+05:30"])
        self.assertEqual(query["timeMax"], ["2027-01-04T00:00:00+05:30"])
        self.assertEqual(query["maxResults"], [str(MAX_RANGE_EVENTS)])
        self.assertEqual(query["fields"], ["items(id,status,summary,start,end)"])  # no description or attendees

    def test_a_single_day_still_asks_for_that_day_only(self):
        self.client().list_events_for_day(date(2026, 12, 19), IST)
        query = parse_qs(self.requests[0].url.query.decode())
        self.assertEqual(query["timeMax"], ["2026-12-20T00:00:00+05:30"])
        self.assertEqual(query["maxResults"], ["50"])

    def test_failures_are_reported_the_same_way_as_for_a_day(self):
        self.status = 401
        with self.assertRaises(CalendarReconnectRequired):
            self.client().list_events_between(date(2026, 12, 1), date(2027, 1, 1), IST)
        self.status = 500
        with self.assertRaises(CalendarUnavailable):
            self.client().list_events_between(date(2026, 12, 1), date(2027, 1, 1), IST)

    def test_samples_cover_the_range_and_are_labelled(self):
        events = SampleCalendar().list_events_between(date(2026, 11, 30), date(2027, 1, 4), IST)
        self.assertTrue(events and all("(sample)" in e.title for e in events))
        self.assertEqual(len({e.id for e in events}), len(events))
        self.assertIn("2026-12-25", [e.start_iso[:10] for e in events if e.is_all_day])


class RangeEndpointTests(unittest.TestCase):
    def dev(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        client.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        return client

    def test_a_month_of_samples_for_a_test_user(self):
        r = self.dev().get(BASE + "/calendar/range", params={"first": "2026-11-30", "last": "2027-01-03", "time_zone": "Asia/Kolkata"})
        self.assertEqual(r.status_code, 200)
        self.assertGreater(len(r.json()), 5)

    def test_the_range_is_bounded_and_ordered(self):
        client = self.dev()
        for params in (
            {"first": "2026-12-10", "last": "2026-12-01"},        # backwards
            {"first": "2026-01-01", "last": "2026-12-31"},        # a year
            {"first": "2026-12-01", "last": "2027-01-12"},        # 43 days
            {"first": "2026-12-01", "last": "2026-12-05", "time_zone": "Mars/Base"},
            {"first": "nope", "last": "2026-12-05"},
            {"first": "2026-12-01"},
        ):
            with self.subTest(params=params):
                self.assertEqual(client.get(BASE + "/calendar/range", params=params).status_code, 422)
        ok = client.get(BASE + "/calendar/range", params={"first": "2026-12-01", "last": "2027-01-11"})
        self.assertEqual(ok.status_code, 200)  # exactly 42 days

    def test_no_calendar_says_so_and_signed_out_is_refused(self):
        local = TestClient(create_app(Settings(environment="development", auth_mode_setting="local")))
        self.assertEqual(local.get(BASE + "/calendar/range", params={"first": "2026-12-01", "last": "2026-12-31"}).status_code, 503)
        out = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        self.assertEqual(out.get(BASE + "/calendar/range", params={"first": "2026-12-01", "last": "2026-12-31"}).status_code, 401)


if __name__ == "__main__":
    unittest.main()
