from datetime import date, datetime
from urllib.parse import parse_qs, urlparse
import json
import unittest

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import httpx
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.core.token_store import TokenStore
from app.integrations.google_auth import CALENDAR_SCOPE, GMAIL_SCOPE, GoogleAuthError
from app.integrations.google_calendar import (
    CalendarReconnectRequired, CalendarUnavailable, GoogleCalendarClient, SampleCalendar, day_bounds, to_summary,
)
from app.main import create_app
from app.repositories.task_repository import InMemoryTaskRepository
from app.schemas.briefing import CalendarEventSummary
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.briefing_service import BriefingService
from app.services.task_service import TaskService
from app.utils.schedule import free_slots
from tests.test_week3_gmail import CLIENT_ID, REFRESH, FakeGoogle

BASE = "/api/v1"
IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 12, 19)


def event(start, end, id="e", title="Meeting"):
    return CalendarEventSummary(id=id, title=title, start_iso=f"2026-12-19T{start}:00+05:30",
                                end_iso=f"2026-12-19T{end}:00+05:30")


def times(slots):
    return [(s.start_iso[11:16], s.end_iso[11:16], s.minutes) for s in slots]


class FreeTimeTests(unittest.TestCase):
    def test_gaps_between_events_inside_working_hours(self):
        slots = free_slots([event("10:00", "10:30"), event("14:00", "15:30")], DAY, IST)
        self.assertEqual(times(slots), [("09:00", "10:00", 60), ("10:30", "14:00", 210), ("15:30", "18:00", 150)])

    def test_overlaps_merge_and_short_gaps_are_dropped(self):
        events = [event("09:00", "11:00"), event("10:00", "12:00"), event("12:20", "17:45")]
        self.assertEqual(times(free_slots(events, DAY, IST)), [])  # 20 and 15 minute gaps are too short

    def test_all_day_events_do_not_block_time(self):
        holiday = CalendarEventSummary(id="h", title="Holiday", is_all_day=True, start_iso="2026-12-19", end_iso="2026-12-20")
        self.assertEqual(times(free_slots([holiday], DAY, IST)), [("09:00", "18:00", 540)])

    def test_time_already_past_today_is_not_offered(self):
        now = datetime.fromisoformat("2026-12-19T13:10:40+05:30")
        self.assertEqual(times(free_slots([event("14:00", "15:00")], DAY, IST, now)),
                         [("13:10", "14:00", 50), ("15:00", "18:00", 180)])
        late = datetime.fromisoformat("2026-12-19T17:50:00+05:30")
        self.assertEqual(free_slots([], DAY, IST, late), [])

    def test_another_days_now_does_not_clip(self):
        now = datetime.fromisoformat("2026-12-18T13:00:00+05:30")
        self.assertEqual(times(free_slots([], DAY, IST, now)), [("09:00", "18:00", 540)])

    def test_events_in_another_zone_are_placed_in_the_users_zone(self):
        utc = CalendarEventSummary(id="u", title="x", start_iso="2026-12-19T05:30:00+00:00", end_iso="2026-12-19T06:30:00+00:00")
        self.assertEqual(times(free_slots([utc], DAY, IST)), [("09:00", "11:00", 120), ("12:00", "18:00", 360)])


class EventMappingTests(unittest.TestCase):
    def test_timed_all_day_cancelled_and_untitled(self):
        timed = to_summary({"id": "1", "summary": "  Stand-up \n now ", "start": {"dateTime": "2026-12-19T10:00:00+05:30"},
                            "end": {"dateTime": "2026-12-19T10:30:00+05:30"}})
        self.assertEqual((timed.title, timed.is_all_day), ("Stand-up now", False))
        allday = to_summary({"id": "2", "summary": "Holiday", "start": {"date": "2026-12-19"}, "end": {"date": "2026-12-20"}})
        self.assertTrue(allday.is_all_day)
        self.assertIsNone(to_summary({"id": "3", "status": "cancelled", "summary": "x", "start": {"date": "2026-12-19"}, "end": {"date": "2026-12-20"}}))
        self.assertEqual(to_summary({"id": "4", "start": {"date": "2026-12-19"}, "end": {"date": "2026-12-20"}}).title, "(no title)")
        self.assertIsNone(to_summary({"id": "5", "summary": "no times"}))
        self.assertEqual(len(to_summary({"id": "6", "summary": "x" * 900, "start": {"date": "2026-12-19"}, "end": {"date": "2026-12-20"}}).title), 200)

    def test_day_runs_midnight_to_midnight_in_the_users_zone(self):
        start, end = day_bounds(DAY, IST)
        self.assertEqual((start.isoformat(), end.isoformat()), ("2026-12-19T00:00:00+05:30", "2026-12-20T00:00:00+05:30"))


class Oauth:
    def __init__(self):
        self.error = None

    def refresh_access_token(self, settings, refresh_token):
        if self.error:
            raise GoogleAuthError(self.error)
        return {"access_token": "access-1"}


class CalendarClientTests(unittest.TestCase):
    def setUp(self):
        self.tokens = TokenStore(Fernet.generate_key().decode())
        self.tokens.save("u1", REFRESH, CALENDAR_SCOPE, "calendar")
        self.oauth, self.requests = Oauth(), []
        self.status, self.body = 200, {"items": [
            {"id": "a", "summary": "Stand-up", "start": {"dateTime": "2026-12-19T10:00:00+05:30"}, "end": {"dateTime": "2026-12-19T10:30:00+05:30"}},
            {"id": "b", "status": "cancelled", "summary": "Gone", "start": {"date": "2026-12-19"}, "end": {"date": "2026-12-20"}},
        ]}

    def client(self):
        def handler(request):
            self.requests.append(request)
            if isinstance(self.body, bytes):
                return httpx.Response(self.status, content=self.body)
            return httpx.Response(self.status, json=self.body)
        return GoogleCalendarClient(Settings(), self.oauth, self.tokens, "u1", httpx.MockTransport(handler))

    def test_asks_only_for_that_day_and_only_the_needed_fields(self):
        events = self.client().list_events_for_day(DAY, IST)
        self.assertEqual([e.title for e in events], ["Stand-up"])
        request = self.requests[0]
        self.assertEqual(request.method, "GET")  # read-only: nothing is ever created, changed or deleted
        self.assertEqual(request.headers["authorization"], "Bearer access-1")
        query = parse_qs(request.url.query.decode())
        self.assertEqual(query["timeMin"], ["2026-12-19T00:00:00+05:30"])
        self.assertEqual(query["timeMax"], ["2026-12-20T00:00:00+05:30"])
        self.assertEqual(query["fields"], ["items(id,status,summary,start,end)"])  # no description or attendees
        self.assertEqual(query["singleEvents"], ["true"])

    def test_no_token_or_a_gmail_only_token_means_reconnect(self):
        empty = TokenStore(Fernet.generate_key().decode())
        with self.assertRaises(CalendarReconnectRequired):
            GoogleCalendarClient(Settings(), self.oauth, empty, "u1").list_events_for_day(DAY, IST)
        empty.save("u1", "gmail-token", GMAIL_SCOPE, "gmail")
        with self.assertRaises(CalendarReconnectRequired):
            GoogleCalendarClient(Settings(), self.oauth, empty, "u1").list_events_for_day(DAY, IST)

    def test_revoked_permission_forgets_the_token(self):
        self.oauth.error = "invalid_grant"
        with self.assertRaises(CalendarReconnectRequired):
            self.client().list_events_for_day(DAY, IST)
        self.assertFalse(self.tokens.has("u1", "calendar"))

    def test_outages_are_unavailable_not_reconnect(self):
        self.oauth.error = "token_exchange_failed"
        with self.assertRaises(CalendarUnavailable):
            self.client().list_events_for_day(DAY, IST)
        self.oauth.error = None
        self.assertTrue(self.tokens.has("u1", "calendar"))
        for status in (403, 429, 500):
            self.status = status
            with self.assertRaises(CalendarUnavailable):
                self.client().list_events_for_day(DAY, IST)
        self.status = 401
        with self.assertRaises(CalendarReconnectRequired):
            self.client().list_events_for_day(DAY, IST)
        for odd in (b"not json {", "a string", [1, 2], {"items": "nope"}):
            self.status, self.body = 200, odd
            with self.assertRaises(CalendarUnavailable, msg=str(odd)):
                self.client().list_events_for_day(DAY, IST)
        self.body = {}  # no "items" key means no events
        self.assertEqual(self.client().list_events_for_day(DAY, IST), [])

    def test_calendar_and_gmail_tokens_are_separate_records(self):
        self.assertFalse(self.tokens.has("u1", "gmail"))
        self.assertIsNone(self.tokens.get("u1", "gmail"))
        self.tokens.save("u1", "gmail-token", GMAIL_SCOPE)
        self.tokens.delete("u1", "calendar")
        self.assertTrue(self.tokens.has("u1", "gmail"))
        self.assertIsNone(self.tokens.get("u1", "calendar"))
        # a record moved between services fails closed
        self.tokens.save("u1", REFRESH, CALENDAR_SCOPE, "calendar")
        self.tokens._records[self.tokens._slot("u1", "gmail")] = self.tokens._records[self.tokens._slot("u1", "calendar")]
        self.assertIsNone(self.tokens.get("u1", "gmail"))


class Down:
    source = "google"

    def __init__(self, error):
        self.error = error

    def list_events_for_day(self, local_date, zone):
        raise self.error


class BriefingTests(unittest.TestCase):
    def setUp(self):
        self.tasks = TaskService(InMemoryTaskRepository())
        mk = lambda title, **kw: self.tasks.create_task(TaskCreate(title=title, **kw), "u1")
        mk("Late one", due_date="2026-12-17", deadline_text="Thursday")
        mk("Today one", due_date="2026-12-19", deadline_text="today")
        mk("Later one", due_date="2026-12-25")
        mk("Undated", needs_deadline_review=True)
        done = mk("Finished late", due_date="2026-12-10")
        self.tasks.update_task(done.id, TaskUpdate(completed=True), "u1")
        mk("Other day's", due_date="2026-12-19", deadline_text="today")
        self.service = BriefingService(self.tasks)

    def brief(self, calendar, user="u1"):
        return self.service.build_briefing(DAY, user, calendar, IST, datetime.fromisoformat("2026-12-19T08:00:00+05:30"))

    def test_tasks_are_grouped_and_completed_ones_are_left_out(self):
        b = self.brief(SampleCalendar())
        self.assertEqual([t.title for t in b.overdue], ["Late one"])
        self.assertEqual(sorted(t.title for t in b.due_today), ["Other day's", "Today one"])
        self.assertEqual([t.title for t in b.needs_date], ["Undated"])
        self.assertEqual(len(b.tasks), 6)  # the full list stays available

    def test_only_the_owners_tasks_appear(self):
        b = self.brief(SampleCalendar(), user="someone-else")
        self.assertEqual((b.tasks, b.overdue, b.due_today, b.needs_date), ([], [], [], []))

    def test_sample_calendar_is_labelled_and_has_free_time(self):
        b = self.brief(SampleCalendar())
        self.assertEqual(b.calendar_status, "sample")
        self.assertTrue(any("sample" in w for w in b.warnings))
        self.assertTrue(all("(sample)" in e.title for e in b.events))
        self.assertEqual(times(b.free_slots), [("09:00", "10:00", 60), ("10:30", "14:00", 210), ("15:30", "18:00", 150)])
        self.assertIn("3 events", b.headline)

    def test_no_calendar_shows_tasks_and_says_so(self):
        b = self.brief(None)
        self.assertEqual((b.calendar_status, b.events, b.free_slots), ("not_connected", [], []))
        self.assertIn("Calendar is not connected.", b.warnings)
        self.assertEqual(len(b.tasks), 6)

    def test_a_calendar_failure_never_hides_the_tasks(self):
        expired = self.brief(Down(CalendarReconnectRequired()))
        self.assertEqual((expired.calendar_status, expired.events, expired.free_slots), ("reconnect_required", [], []))
        self.assertEqual(len(expired.tasks), 6)
        self.assertTrue(any("Reconnect" in w for w in expired.warnings))
        down = self.brief(Down(CalendarUnavailable()))
        self.assertEqual(down.calendar_status, "unavailable")
        self.assertEqual(len(down.due_today), 2)


class BriefingApiTests(unittest.TestCase):
    def client(self, mode, **kw):
        app = create_app(Settings(environment="development", auth_mode_setting=mode, **kw))
        client = TestClient(app)
        if mode == "dev":
            client.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        return client

    def test_dev_user_sees_labelled_samples(self):
        data = self.client("dev").get(BASE + "/briefing/today", params={"local_date": "2026-12-19", "time_zone": "Asia/Kolkata"}).json()
        self.assertEqual(data["calendar_status"], "sample")
        self.assertEqual(len(data["events"]), 3)
        self.assertEqual(len(self.client("dev").get(BASE + "/calendar/events", params={"local_date": "2026-12-19"}).json()), 3)

    def test_local_mode_has_no_calendar_and_events_say_so(self):
        client = self.client("local")
        data = client.get(BASE + "/briefing/today").json()
        self.assertEqual((data["calendar_status"], data["events"]), ("not_connected", []))
        self.assertEqual(client.get(BASE + "/calendar/events").status_code, 503)

    def test_bad_time_zone_is_refused(self):
        self.assertEqual(self.client("dev").get(BASE + "/briefing/today", params={"time_zone": "Mars/Base"}).status_code, 422)
        self.assertEqual(self.client("dev").get(BASE + "/calendar/events", params={"time_zone": "x" * 80}).status_code, 422)

    def test_signed_out_is_refused(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        for path in ("/briefing/today", "/calendar/events", "/auth/calendar/status"):
            self.assertEqual(client.get(BASE + path).status_code, 401, path)
        self.assertEqual(client.post(BASE + "/auth/calendar/disconnect").status_code, 401)


class CalendarConnectTests(unittest.TestCase):
    def setUp(self):
        s = Settings(environment="development", auth_mode_setting="google", google_client_id=CLIENT_ID,
                     google_client_secret="s", allowed_test_users_setting="test1@nexora.test",
                     token_encryption_key=Fernet.generate_key().decode())
        self.app = create_app(s)
        self.google = FakeGoogle()
        self.app.state.google_oauth = self.google
        self.events = {"items": [{"id": "a", "summary": "Interview", "start": {"dateTime": "2026-12-19T11:00:00+05:30"},
                                  "end": {"dateTime": "2026-12-19T12:00:00+05:30"}}]}
        self.calls = []

        def handler(request):
            self.calls.append(request)
            return httpx.Response(200, json=self.events)
        self.app.state.calendar_transport = httpx.MockTransport(handler)

    def sign_in(self, sub="g-1"):
        client = TestClient(self.app, follow_redirects=False)
        self.google.sub = sub
        keep = self.google.scope, self.google.refresh
        self.google.scope, self.google.refresh = "openid email profile", None  # this helper models a sign-in that keeps no access
        q = parse_qs(urlparse(client.get(BASE + "/auth/google/login").headers["location"]).query)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        self.google.scope, self.google.refresh = keep
        return client

    def connect(self, client, scope=f"openid email {CALENDAR_SCOPE}", sub=None):
        self.google.scope = scope
        if sub:
            self.google.sub = sub
        response = client.get(BASE + "/auth/calendar/connect")
        q = parse_qs(urlparse(response.headers["location"]).query)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        return q, client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})

    def test_connect_asks_for_calendar_read_only_alone(self):
        q, done = self.connect(self.sign_in())
        scopes = q["scope"][0].split()
        self.assertEqual(scopes, ["openid", "email", "profile", CALENDAR_SCOPE])
        self.assertNotIn("include_granted_scopes", q)  # so it can be disconnected on its own
        self.assertEqual(q["access_type"], ["offline"])
        self.assertIn("calendar=connected", done.headers["location"])

    def test_connected_user_sees_their_events_and_gmail_stays_unconnected(self):
        client = self.sign_in()
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])
        self.connect(client)
        self.assertTrue(client.get(BASE + "/auth/calendar/status").json()["connected"])
        self.assertFalse(client.get(BASE + "/auth/gmail/status").json()["connected"])
        data = client.get(BASE + "/briefing/today", params={"local_date": "2026-12-19"}).json()
        self.assertEqual((data["calendar_status"], [e["title"] for e in data["events"]]), ("connected", ["Interview"]))
        self.assertEqual(self.calls[0].method, "GET")
        self.assertEqual(client.get(BASE + "/calendar/events", params={"local_date": "2026-12-19"}).json()[0]["title"], "Interview")

    def test_a_grant_without_the_calendar_scope_is_refused(self):
        client = self.sign_in()
        _, done = self.connect(client, scope="openid email")
        self.assertIn("calendar_scope_missing", done.headers["location"])
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])
        _, done = self.connect(client, scope=f"openid email {GMAIL_SCOPE}")  # the wrong service's scope
        self.assertIn("calendar_scope_missing", done.headers["location"])

    def test_a_grant_from_another_google_account_is_refused(self):
        client = self.sign_in("g-1")
        _, done = self.connect(client, sub="g-2")
        self.assertIn("calendar_wrong_account", done.headers["location"])
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])

    def test_no_refresh_token_is_refused(self):
        client = self.sign_in()
        self.google.refresh = None
        _, done = self.connect(client)
        self.assertIn("calendar_no_refresh", done.headers["location"])

    def test_connect_is_for_google_sign_in_only(self):
        dev = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        dev.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        self.assertEqual(dev.get(BASE + "/auth/calendar/connect", follow_redirects=False).status_code, 404)
        self.assertEqual(dev.get(BASE + "/auth/calendar/status").json(), {
            "available": False, "connected": False, "scope": "calendar.readonly", "sample": True})

    def test_disconnect_revokes_calendar_and_leaves_gmail_alone(self):
        client = self.sign_in()
        self.app.state.tokens.save("google:g-1", "gmail-refresh", GMAIL_SCOPE)
        self.connect(client)
        self.assertEqual(client.post(BASE + "/auth/calendar/disconnect").json(), {"connected": False, "revoked": True, "shared": False})
        self.assertEqual(self.google.revoked, [REFRESH])
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])
        self.assertTrue(client.get(BASE + "/auth/gmail/status").json()["connected"])
        self.assertEqual(client.get(BASE + "/briefing/today").json()["calendar_status"], "not_connected")

    def test_disconnect_works_when_google_cannot_be_reached(self):
        client = self.sign_in()
        self.connect(client)
        self.google.revoke_ok = False
        self.assertEqual(client.post(BASE + "/auth/calendar/disconnect").json(), {"connected": False, "revoked": False, "shared": False})
        self.assertFalse(self.app.state.tokens.has("google:g-1", "calendar"))

    def test_expired_permission_keeps_the_tasks_and_asks_to_reconnect(self):
        client = self.sign_in()
        client.post(BASE + "/tasks", json={"title": "Keep me", "due_date": "2026-12-19"})
        self.connect(client)
        self.google.refresh_error = "invalid_grant"
        data = client.get(BASE + "/briefing/today", params={"local_date": "2026-12-19"}).json()
        self.assertEqual((data["calendar_status"], [t["title"] for t in data["due_today"]]), ("reconnect_required", ["Keep me"]))
        self.assertEqual(client.get(BASE + "/calendar/events").status_code, 503)  # token was forgotten
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])

    def test_one_account_never_sees_another_accounts_calendar(self):
        one, two = self.sign_in("g-1"), self.sign_in("g-2")
        self.connect(one, sub="g-1")
        self.assertEqual(two.get(BASE + "/briefing/today").json()["calendar_status"], "not_connected")
        self.assertEqual(two.get(BASE + "/calendar/events").status_code, 503)

    def test_deleting_my_data_also_disconnects_and_revokes_calendar(self):
        client = self.sign_in()
        self.app.state.tokens.save("google:g-1", "gmail-refresh", GMAIL_SCOPE)
        self.connect(client)
        self.assertTrue(client.get(BASE + "/account/summary").json()["calendar_connected"])
        result = client.delete(BASE + "/account/data").json()
        self.assertEqual((result["calendar_disconnected"], result["calendar_revoked"], result["gmail_revoked"]), (True, True, True))
        self.assertEqual(sorted(self.google.revoked), sorted([REFRESH, "gmail-refresh"]))
        self.assertFalse(self.app.state.tokens.has("google:g-1", "calendar"))
        self.assertFalse(self.app.state.tokens.has("google:g-1", "gmail"))


class SignInGrantTests(CalendarConnectTests):
    """Gmail and Calendar are asked for at sign-in. Only what Google says was granted is kept."""

    def sign_in_with(self, scope, refresh=REFRESH):
        client = TestClient(self.app, follow_redirects=False)
        self.google.scope, self.google.refresh = scope, refresh
        q = parse_qs(urlparse(client.get(BASE + "/auth/google/login").headers["location"]).query)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        done = client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        self.assertNotIn("auth_error", done.headers["location"])
        return client

    def test_ticking_both_connects_both(self):
        client = self.sign_in_with(f"openid email profile {GMAIL_SCOPE} {CALENDAR_SCOPE}")
        self.assertTrue(client.get(BASE + "/auth/gmail/status").json()["connected"])
        self.assertTrue(client.get(BASE + "/auth/calendar/status").json()["connected"])

    def test_unticking_calendar_keeps_only_gmail(self):
        client = self.sign_in_with(f"openid email profile {GMAIL_SCOPE}")
        self.assertTrue(client.get(BASE + "/auth/gmail/status").json()["connected"])
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])

    def test_unticking_both_still_signs_in_with_nothing_connected(self):
        client = self.sign_in_with("openid email profile", refresh=None)
        self.assertEqual(client.get(BASE + "/auth/session").status_code, 200)
        self.assertFalse(client.get(BASE + "/auth/gmail/status").json()["connected"])
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])

    def test_disconnecting_one_keeps_the_other_and_does_not_revoke_the_shared_permission(self):
        client = self.sign_in_with(f"openid email profile {GMAIL_SCOPE} {CALENDAR_SCOPE}")
        r = client.post(BASE + "/auth/calendar/disconnect").json()
        self.assertEqual((r["revoked"], r["shared"]), (False, True))
        self.assertEqual(self.google.revoked, [])
        self.assertTrue(client.get(BASE + "/auth/gmail/status").json()["connected"])
        self.assertFalse(client.get(BASE + "/auth/calendar/status").json()["connected"])
        # Disconnecting the last one revokes the permission at Google.
        r = client.post(BASE + "/auth/gmail/disconnect").json()
        self.assertEqual((r["revoked"], r["shared"]), (True, False))
        self.assertEqual(self.google.revoked, [REFRESH])

    def test_deleting_data_revokes_the_shared_permission_once(self):
        client = self.sign_in_with(f"openid email profile {GMAIL_SCOPE} {CALENDAR_SCOPE}")
        r = client.delete(BASE + "/account/data").json()
        self.assertEqual((r["gmail_revoked"], r["calendar_revoked"]), (True, True))
        self.assertEqual(self.google.revoked, [REFRESH])
        self.assertFalse(self.app.state.tokens.has("google:g-1"))
        self.assertFalse(self.app.state.tokens.has("google:g-1", "calendar"))


if __name__ == "__main__":
    unittest.main()