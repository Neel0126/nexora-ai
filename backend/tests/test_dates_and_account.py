from datetime import datetime
from urllib.parse import parse_qs, urlparse
from uuid import uuid4
import unittest

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pymongo import MongoClient
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.main import create_app
from app.repositories.mongo_task_repository import MongoTaskRepository
from app.utils.dates import resolve_deadline
from tests.test_mongo_tasks import HAS_MONGO, URI, email_task
from tests.test_week3_gmail import REFRESH, FakeGoogle, CLIENT_ID

BASE = "/api/v1"
IST, NY = ZoneInfo("Asia/Kolkata"), ZoneInfo("America/New_York")
FRIDAY_EVENING = datetime.fromisoformat("2026-12-18T22:30:00+05:30")  # Fri 18 Dec in Kolkata


def day(text, arrived=FRIDAY_EVENING, zone=IST):
    found = resolve_deadline(text, arrived, zone)
    return found.isoformat() if found else None


class DateResolutionTests(unittest.TestCase):
    def test_today_and_tomorrow_follow_the_arrival_day(self):
        self.assertEqual(day("today"), "2026-12-18")
        self.assertEqual(day("tomorrow"), "2026-12-19")
        self.assertEqual(day("by tomorrow"), "2026-12-19")

    def test_the_arrival_day_is_judged_in_the_users_time_zone(self):
        arrived = datetime.fromisoformat("2026-12-18T20:00:00+00:00")  # 01:30 on the 19th in Kolkata
        self.assertEqual(day("today", arrived, IST), "2026-12-19")
        self.assertEqual(day("today", arrived, NY), "2026-12-18")
        self.assertEqual(day("tomorrow", arrived, NY), "2026-12-19")

    def test_weekdays_resolve_to_the_next_one_and_ignore_the_time(self):
        self.assertEqual(day("by Monday"), "2026-12-21")
        self.assertEqual(day("by Thursday 5 PM"), "2026-12-24")
        self.assertEqual(day("this Saturday"), "2026-12-19")

    def test_full_dates(self):
        self.assertEqual(day("2026-12-31"), "2026-12-31")
        self.assertEqual(day("Friday, 25 December 2026 at 5 PM"), "2026-12-25")
        self.assertEqual(day("15th January"), "2027-01-15")  # already past this year
        self.assertEqual(day("December 25, 2026"), "2026-12-25")

    def test_unclear_phrases_stay_unset(self):
        for text in ["Friday", "next Friday", "by 5 PM", "Friday, 26 December 2026",
                     "31 February 2026", "Monday or Tuesday", "soon", "", None]:
            self.assertIsNone(day(text), text)

    def test_naive_arrival_time_is_read_as_local(self):
        self.assertEqual(day("tomorrow", datetime(2026, 12, 18, 23, 0)), "2026-12-19")


class ReviewDateTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(Settings(environment="development", auth_mode_setting="local")))

    def review(self, body, **extra):
        return self.client.post(BASE + "/emails/review", json={"body": body, **extra})

    def test_message_received_yesterday_saying_tomorrow_proposes_today(self):
        # The demo: it arrived on the 18th, so "tomorrow" is the 19th, which is today.
        r = self.review("Please send the notes by tomorrow.", received_at="2026-12-18T22:30:00+05:30",
                        time_zone="Asia/Kolkata").json()
        item = r["suggestions"][0]
        self.assertEqual((item["deadline_text"], item["due_date"]), ("by tomorrow", "2026-12-19"))

    def test_unclear_deadline_stays_unset_and_keeps_its_wording(self):
        r = self.review("Please send the notes by next Friday.", received_at="2026-12-16T09:00:00+05:30").json()
        item = r["suggestions"][0]
        self.assertEqual((item["deadline_text"], item["due_date"]), ("by next Friday", None))

    def test_default_zone_and_missing_arrival_time_still_work(self):
        item = self.review("Please send the notes today.").json()["suggestions"][0]
        self.assertRegex(item["due_date"], r"^\d{4}-\d{2}-\d{2}$")

    def test_bad_time_inputs_are_rejected(self):
        for extra in [{"time_zone": "Mars/Base"}, {"received_at": "yesterday"}, {"received_at": "x" * 41}]:
            self.assertEqual(self.review("Please send the notes.", **extra).status_code, 422, extra)

    def test_confirming_keeps_the_date_and_a_user_can_set_or_clear_it(self):
        item = self.review("Please send the notes by next Friday.",
                           received_at="2026-12-16T09:00:00+05:30").json()["suggestions"][0]
        task = self.client.post(BASE + "/tasks", json=item).json()
        self.assertEqual((task["due_date"], task["deadline_text"], task["needs_deadline_review"]),
                         (None, "by next Friday", False))
        path = BASE + "/tasks/" + task["id"]
        confirmed = self.client.patch(path, json={"due_date": "2026-12-25"}).json()
        self.assertEqual((confirmed["due_date"], confirmed["deadline_text"]), ("2026-12-25", "by next Friday"))
        cleared = self.client.patch(path, json={"due_date": None, "deadline_text": None}).json()
        self.assertEqual((cleared["due_date"], cleared["needs_deadline_review"]), (None, True))
        for bad in ["2026-02-31", "25/12/2026", "tomorrow", 5]:
            self.assertEqual(self.client.patch(path, json={"due_date": bad}).status_code, 422, bad)

    def test_a_task_with_no_deadline_and_no_date_needs_review(self):
        task = self.client.post(BASE + "/tasks", json={"title": "Buy stamps"}).json()
        self.assertTrue(task["needs_deadline_review"])
        dated = self.client.post(BASE + "/tasks", json={"title": "Pay rent", "due_date": "2026-12-31"}).json()
        self.assertFalse(dated["needs_deadline_review"])


@unittest.skipUnless(HAS_MONGO, "MongoDB is not running")
class MongoDateTests(unittest.TestCase):
    def setUp(self):
        self.db = "nexora_test_" + uuid4().hex[:10]
        self.repo = MongoTaskRepository(URI, self.db)
        self.repo.ensure_schema()

    def tearDown(self):
        self.repo.close()
        client = MongoClient(URI)
        client.drop_database(self.db)
        client.close()

    def test_due_date_is_stored_updated_and_validated(self):
        from dataclasses import replace
        task = self.repo.save(replace(email_task(), due_date="2026-12-19"))
        self.assertEqual(self.repo.get_by_id(task.id, "u1").due_date, "2026-12-19")
        self.assertEqual(self.repo.update(task.id, "u1", {"due_date": None}).due_date, None)
        client = MongoClient(URI)
        raw = client[self.db]["tasks"].find_one()
        from pymongo.errors import WriteError
        with self.assertRaises(WriteError):  # the collection refuses anything but YYYY-MM-DD
            client[self.db]["tasks"].update_one({"_id": raw["_id"]}, {"$set": {"due_date": "next week"}})
        client.close()

    def test_tasks_saved_before_due_dates_existed_still_load_and_update(self):
        task = self.repo.save(email_task())
        client = MongoClient(URI, tz_aware=True)
        client[self.db]["tasks"].update_one({"_id": task.id}, {"$unset": {"due_date": ""}})  # an older document
        client.close()
        self.assertIsNone(self.repo.get_by_id(task.id, "u1").due_date)
        self.assertTrue(self.repo.update(task.id, "u1", {"completed": True}).completed)


class AccountDeletionTests(unittest.TestCase):
    def setUp(self):
        s = Settings(environment="development", auth_mode_setting="google", google_client_id=CLIENT_ID,
                     google_client_secret="s", allowed_test_users_setting="test1@nexora.test",
                     token_encryption_key=Fernet.generate_key().decode())
        self.app = create_app(s)
        self.google = FakeGoogle()
        self.app.state.google_oauth = self.google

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

    def connect(self, client):
        q = parse_qs(urlparse(client.get(BASE + "/auth/gmail/connect").headers["location"]).query)
        self.google.nonce = self.app.state.sessions._pending[q["state"][0]].nonce
        client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})

    def test_summary_reports_what_is_held(self):
        one = self.sign_in()
        self.assertEqual(one.get(BASE + "/account/summary").json(),
                         {"email": "test1@nexora.test", "task_count": 0, "gmail_connected": False,
                          "calendar_connected": False, "calendar_write_connected": False,
                          "external_ai_available": False, "storage": "in-memory"})
        one.post(BASE + "/tasks", json={"title": "A"})
        self.connect(one)
        data = one.get(BASE + "/account/summary").json()
        self.assertEqual((data["task_count"], data["gmail_connected"]), (1, True))

    def test_delete_removes_tasks_token_and_sessions_and_revokes_gmail(self):
        one = self.sign_in()
        other_device = self.sign_in()  # a second session for the same account
        for title in ("A", "B"):
            one.post(BASE + "/tasks", json={"title": title})
        self.connect(one)
        result = one.delete(BASE + "/account/data").json()
        self.assertEqual(result, {"tasks_deleted": 2, "gmail_disconnected": True, "gmail_revoked": True,
                                  "calendar_disconnected": False, "calendar_revoked": False,
                                  "calendar_write_disconnected": False, "calendar_write_revoked": False,
                                  "task_calendar_removed": False, "signed_out": True})
        self.assertEqual(self.google.revoked, [REFRESH])
        self.assertIsNone(self.app.state.tokens.get("google:g-1"))
        self.assertEqual(self.app.state.tasks.list_by_user("google:g-1"), [])
        for client in (one, other_device):
            self.assertEqual(client.get(BASE + "/tasks").status_code, 401)  # every session ended

    def test_delete_does_not_touch_another_account(self):
        one, two = self.sign_in("g-1"), self.sign_in("g-2")
        two.post(BASE + "/tasks", json={"title": "Keep me"})
        task = one.post(BASE + "/tasks", json={"title": "Mine"}).json()
        self.assertEqual(two.patch(BASE + f"/tasks/{task['id']}", json={"completed": True}).status_code, 404)
        self.assertEqual(two.delete(BASE + f"/tasks/{task['id']}").status_code, 404)
        one.delete(BASE + "/account/data")
        self.assertEqual([t["title"] for t in two.get(BASE + "/tasks").json()], ["Keep me"])

    def test_delete_works_when_google_cannot_be_reached(self):
        one = self.sign_in()
        self.connect(one)
        self.google.revoke_ok = False
        result = one.delete(BASE + "/account/data").json()
        self.assertEqual((result["gmail_disconnected"], result["gmail_revoked"]), (True, False))
        self.assertIsNone(self.app.state.tokens.get("google:g-1"))

    def test_signed_out_requests_are_refused(self):
        anon = TestClient(self.app)
        self.assertEqual(anon.delete(BASE + "/account/data").status_code, 401)
        self.assertEqual(anon.get(BASE + "/account/summary").status_code, 401)

    def test_a_deleted_suggestion_can_be_confirmed_again_afterwards(self):
        one = self.sign_in()
        item = {"title": "Send it", "source_type": "email", "source_message_id": "m1", "suggestion_id": "s1",
                "source_sentence": "Please send it."}
        first = one.post(BASE + "/tasks", json=item).json()
        one.delete(BASE + "/account/data")
        again = self.sign_in().post(BASE + "/tasks", json=item).json()
        self.assertNotEqual(first["id"], again["id"])


if __name__ == "__main__":
    unittest.main()
