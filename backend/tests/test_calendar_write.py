"""Adding task events to a separate Nexora tasks calendar. Google is a mock, so nothing real is touched."""

import json
import unittest
from urllib.parse import parse_qs, urlparse

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import httpx

from app.core.config import Settings
from app.integrations.google_auth import CALENDAR_SCOPE, CALENDAR_WRITE_SCOPE, GMAIL_SCOPE, GoogleAuthError
from app.main import create_app
from tests.test_week3_gmail import CLIENT_ID, REFRESH, FakeGoogle

BASE = "/api/v1"
BLOCK = {"scheduled_start": "2026-12-21T10:00:00+05:30", "scheduled_end": "2026-12-21T11:00:00+05:30"}
TZ = {"time_zone": "Asia/Kolkata"}


class FakeCalendarApi:
    """Stands in for the Google Calendar API and records every call."""

    def __init__(self):
        self.calls: list[tuple[str, str, dict | None]] = []
        self.calendars = 0
        self.events = 0
        self.fail: int | None = None
        self.gone_events: set[str] = set()
        self.gone_calendars: set[str] = set()

    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        path = request.url.path.removeprefix("/calendar/v3")
        self.calls.append((request.method, path, body))
        if self.fail:
            return httpx.Response(self.fail, json={"error": "x"})
        parts = path.strip("/").split("/")  # calendars[/id[/events[/id]]]
        if request.method == "POST" and parts == ["calendars"]:
            self.calendars += 1
            return httpx.Response(200, json={"id": f"cal-{self.calendars}"})
        if len(parts) >= 2 and parts[1] in self.gone_calendars:
            return httpx.Response(404, json={})
        if request.method == "POST" and parts[2:] == ["events"]:
            self.events += 1
            return httpx.Response(200, json={"id": f"evt-{self.events}"})
        if request.method == "PATCH" and len(parts) == 4:
            if parts[3] in self.gone_events:
                return httpx.Response(404, json={})
            return httpx.Response(200, json={"id": parts[3]})
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(400, json={})

    def methods(self, method):
        return [c for c in self.calls if c[0] == method]


class CalendarWriteTests(unittest.TestCase):
    def setUp(self):
        settings = Settings(environment="development", auth_mode_setting="google", google_client_id=CLIENT_ID,
                            google_client_secret="s", allowed_test_users_setting="test1@nexora.test",
                            token_encryption_key=Fernet.generate_key().decode())
        self.app = create_app(settings)
        self.google, self.api = FakeGoogle(), FakeCalendarApi()
        self.app.state.google_oauth = self.google
        self.app.state.calendar_transport = httpx.MockTransport(self.api)
        self.client = self.sign_in("g-1")
        self.task = self.client.post(BASE + "/tasks", json={"title": "Write the report"}).json()

    def sign_in(self, sub):
        client = TestClient(self.app, follow_redirects=False)
        keep = self.google.scope, self.google.refresh
        self.google.sub, self.google.scope, self.google.refresh = sub, "openid email profile", None
        q = parse_qs(urlparse(client.get(BASE + "/auth/google/login").headers["location"]).query)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        self.google.scope, self.google.refresh = keep
        return client

    def allow(self, client=None, scope=f"openid email {CALENDAR_WRITE_SCOPE}", sub="g-1"):
        client = client or self.client
        self.google.sub, self.google.scope, self.google.refresh = sub, scope, REFRESH
        response = client.get(BASE + "/auth/calendar-write/connect")
        q = parse_qs(urlparse(response.headers["location"]).query)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        return q, client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})

    def schedule(self, client=None, task=None):
        return (client or self.client).patch(f"{BASE}/tasks/{(task or self.task)['id']}", json=BLOCK)

    def put(self, client=None, task=None):
        return (client or self.client).put(f"{BASE}/tasks/{(task or self.task)['id']}/calendar", params=TZ)

    def test_the_permission_asks_for_the_narrow_scope_alone(self):
        q, done = self.allow()
        self.assertEqual(q["scope"][0].split(), ["openid", "email", "profile", CALENDAR_WRITE_SCOPE])
        for wider in (GMAIL_SCOPE, CALENDAR_SCOPE):
            self.assertNotIn(wider, q["scope"][0])
        self.assertNotIn("include_granted_scopes", q)
        self.assertIn("calendar_write=connected", done.headers["location"])
        status = self.client.get(BASE + "/auth/calendar-write/status").json()
        self.assertEqual((status["connected"], status["sample"]), (True, False))
        self.assertFalse(self.client.get(BASE + "/auth/gmail/status").json()["connected"])
        self.assertFalse(self.client.get(BASE + "/auth/calendar/status").json()["connected"])

    def test_signing_in_never_asks_for_it(self):
        q = parse_qs(urlparse(self.client.get(BASE + "/auth/google/login").headers["location"]).query)
        self.assertNotIn(CALENDAR_WRITE_SCOPE, q["scope"][0])
        # Even if Google granted it anyway, sign-in does not keep it.
        self.google.scope, self.google.refresh = f"openid email {CALENDAR_WRITE_SCOPE}", REFRESH
        client = TestClient(self.app, follow_redirects=False)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        self.assertFalse(self.app.state.tokens.has("google:g-1", "calendar_write"))

    def test_a_grant_without_the_scope_or_from_another_account_is_refused(self):
        _, done = self.allow(scope="openid email")
        self.assertIn("calendar_write_scope_missing", done.headers["location"])
        _, done = self.allow(sub="g-2")
        self.assertIn("calendar_write_wrong_account", done.headers["location"])
        self.assertFalse(self.client.get(BASE + "/auth/calendar-write/status").json()["connected"])

    def test_nothing_is_added_without_permission_or_a_time_block(self):
        self.assertEqual(self.put().json()["detail"], "schedule_required")
        self.schedule()
        r = self.put()
        self.assertEqual((r.status_code, r.json()["detail"]), (409, "calendar_write_not_connected"))
        self.assertEqual(self.api.calls, [])

    def test_the_first_event_creates_the_calendar_and_later_ones_reuse_it(self):
        self.allow()
        self.schedule()
        r = self.put()
        self.assertEqual((r.status_code, r.json()["calendar_event_id"]), (200, "evt-1"))
        second = self.client.post(BASE + "/tasks", json={"title": "Call Meera"}).json()
        self.schedule(task=second)
        self.put(task=second)
        self.assertEqual(self.api.calendars, 1)
        self.assertEqual([c[1] for c in self.api.methods("POST")],
                         ["/calendars", "/calendars/cal-1/events", "/calendars/cal-1/events"])

    def test_the_event_carries_only_the_title_and_time(self):
        self.allow()
        task = self.client.post(BASE + "/tasks", json={
            "title": "Send the slides", "source_type": "email", "source_message_id": "m1",
            "source_sentence": "Please send the slides by Thursday. SECRET-BODY"}).json()
        self.schedule(task=task)
        self.put(task=task)
        event = next(c[2] for c in self.api.calls if c[1].endswith("/events"))
        self.assertEqual(event["summary"], "Send the slides")
        self.assertEqual(event["start"], {"dateTime": BLOCK["scheduled_start"], "timeZone": "Asia/Kolkata"})
        self.assertNotIn("SECRET-BODY", json.dumps(self.api.calls))
        self.assertNotIn("attendees", event)

    def test_only_the_nexora_calendar_is_touched_never_the_primary_one(self):
        self.allow()
        self.schedule()
        self.put()
        self.client.delete(f"{BASE}/tasks/{self.task['id']}/calendar")
        for _, path, _ in self.api.calls:
            self.assertTrue(path.startswith("/calendars"), path)
            self.assertNotIn("primary", path)
        self.assertNotIn("/calendars/primary", [c[1] for c in self.api.calls])

    def test_changing_the_time_updates_the_same_event(self):
        self.allow()
        self.schedule()
        self.put()
        self.client.patch(f"{BASE}/tasks/{self.task['id']}", json={
            "scheduled_start": "2026-12-21T15:00:00+05:30", "scheduled_end": "2026-12-21T15:30:00+05:30"})
        r = self.put()
        self.assertEqual(r.json()["calendar_event_id"], "evt-1")
        patched = self.api.methods("PATCH")
        self.assertEqual(len(patched), 1)
        self.assertEqual(patched[0][2]["start"]["dateTime"], "2026-12-21T15:00:00+05:30")
        self.assertEqual(self.api.events, 1)  # no second event

    def test_an_event_removed_in_google_is_added_again(self):
        self.allow()
        self.schedule()
        self.put()
        self.api.gone_events.add("evt-1")
        self.assertEqual(self.put().json()["calendar_event_id"], "evt-2")

    def test_a_calendar_removed_in_google_is_created_again(self):
        self.allow()
        self.schedule()
        self.put()
        self.api.gone_calendars.add("cal-1")
        self.api.gone_events.add("evt-1")
        self.assertEqual(self.put().status_code, 200)
        self.assertEqual(self.api.calendars, 2)
        self.assertEqual(self.app.state.tokens.get("google:g-1", "calendar_write").extra, "cal-2")

    def test_removing_from_the_calendar_keeps_the_task_and_its_time_block(self):
        self.allow()
        self.schedule()
        self.put()
        r = self.client.delete(f"{BASE}/tasks/{self.task['id']}/calendar").json()
        self.assertEqual((r["calendar_event_id"], r["scheduled_start"], r["title"]),
                         (None, BLOCK["scheduled_start"], "Write the report"))
        self.assertEqual(len(self.api.methods("DELETE")), 1)
        # Removing again does nothing and calls nobody.
        self.client.delete(f"{BASE}/tasks/{self.task['id']}/calendar")
        self.assertEqual(len(self.api.methods("DELETE")), 1)

    def test_the_time_block_cannot_be_cleared_while_an_event_exists(self):
        self.allow()
        self.schedule()
        self.put()
        r = self.client.patch(f"{BASE}/tasks/{self.task['id']}", json={"scheduled_start": None, "scheduled_end": None})
        self.assertEqual((r.status_code, r.json()["detail"]), (409, "remove_from_calendar_first"))

    def test_deleting_a_task_removes_its_event_and_still_works_if_google_is_down(self):
        self.allow()
        self.schedule()
        self.put()
        self.assertEqual(self.client.delete(f"{BASE}/tasks/{self.task['id']}").status_code, 204)
        self.assertEqual(len(self.api.methods("DELETE")), 1)
        other = self.client.post(BASE + "/tasks", json={"title": "Second"}).json()
        self.schedule(task=other)
        self.put(task=other)
        self.api.fail = 500
        self.assertEqual(self.client.delete(f"{BASE}/tasks/{other['id']}").status_code, 204)
        self.assertEqual(self.client.get(BASE + "/tasks").json(), [])

    def test_a_google_failure_changes_nothing_and_says_so(self):
        self.allow()
        self.schedule()
        self.api.fail = 500
        r = self.put()
        self.assertEqual((r.status_code, r.json()["detail"]), (502, "calendar_unavailable"))
        self.assertIsNone(self.client.get(BASE + "/tasks").json()[0]["calendar_event_id"])

    def test_a_withdrawn_permission_asks_to_allow_again(self):
        self.allow()
        self.schedule()
        self.google.refresh_error = "invalid_grant"
        r = self.put()
        self.assertEqual((r.status_code, r.json()["detail"]), (409, "calendar_reconnect_required"))
        self.assertFalse(self.client.get(BASE + "/auth/calendar-write/status").json()["connected"])

    def test_signed_out_visitors_cannot_add_or_remove_task_events(self):
        self.allow()
        self.schedule()
        self.put()
        # Someone who is not signed in has no access to my task or its event.
        stranger = TestClient(self.app, follow_redirects=False)
        self.assertEqual(stranger.put(f"{BASE}/tasks/{self.task['id']}/calendar").status_code, 401)
        self.assertEqual(stranger.delete(f"{BASE}/tasks/{self.task['id']}/calendar").status_code, 401)

    def test_disconnecting_revokes_the_permission_and_leaves_added_events_alone(self):
        self.allow()
        self.schedule()
        self.put()
        calls = len(self.api.calls)
        self.assertEqual(self.client.post(BASE + "/auth/calendar-write/disconnect").json(),
                         {"connected": False, "revoked": True})
        self.assertEqual(self.google.revoked, [REFRESH])
        self.assertEqual(len(self.api.calls), calls)  # nothing was deleted in Google
        r = self.put()
        self.assertEqual(r.json()["detail"], "calendar_write_not_connected")

    def test_deleting_my_data_removes_the_nexora_calendar_then_revokes(self):
        self.allow()
        self.schedule()
        self.put()
        r = self.client.delete(BASE + "/account/data").json()
        self.assertEqual((r["calendar_write_disconnected"], r["calendar_write_revoked"], r["task_calendar_removed"]),
                         (True, True, True))
        self.assertIn("/calendars/cal-1", [c[1] for c in self.api.methods("DELETE")])
        self.assertFalse(self.app.state.tokens.has("google:g-1", "calendar_write"))

    def test_test_users_get_a_labelled_stand_in_that_sends_nothing(self):
        app = create_app(Settings(environment="development", auth_mode_setting="dev"))
        calls = []
        app.state.calendar_transport = httpx.MockTransport(lambda request: calls.append(request) or httpx.Response(500))
        client = TestClient(app)
        client.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        status = client.get(BASE + "/auth/calendar-write/status").json()
        self.assertEqual((status["connected"], status["sample"]), (True, True))
        task = client.post(BASE + "/tasks", json={"title": "Sample task"}).json()
        client.patch(f"{BASE}/tasks/{task['id']}", json=BLOCK)
        r = client.put(f"{BASE}/tasks/{task['id']}/calendar", params=TZ).json()
        self.assertEqual(r["calendar_event_id"], f"sample-{task['id']}")
        self.assertEqual(calls, [])
        self.assertEqual(client.get(BASE + "/auth/calendar-write/connect", follow_redirects=False).status_code, 404)

    def test_expired_google_error_is_not_leaked(self):
        self.allow()
        self.schedule()
        self.api.fail = 500
        self.assertNotIn(REFRESH, self.put().text)


if __name__ == "__main__":
    unittest.main()
