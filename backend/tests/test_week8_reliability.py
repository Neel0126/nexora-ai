"""Restart survival, storage failures, retries and concurrency."""

from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qs, urlparse
from uuid import uuid4
import unittest

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from pymongo import MongoClient
from pymongo.errors import AutoReconnect

from app.core.config import Settings
from app.core.sessions import SessionStore
from app.core.token_store import TokenStore
from app.database.state_store import MongoStateStore, session_key
from app.main import create_app
from tests.test_mongo_tasks import HAS_MONGO, URI
from tests.test_week3_gmail import CLIENT_ID, REFRESH, FakeGoogle

BASE = "/api/v1"
ITEM = {"title": "Send it", "source_type": "email", "source_message_id": "m1", "suggestion_id": "s1",
        "source_sentence": "Please send it."}


class Flaky:
    """A storage backend that always fails, like a database that went away."""

    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise AutoReconnect("down")
        return fail


@unittest.skipUnless(HAS_MONGO, "MongoDB is not running")
class RestartTests(unittest.TestCase):
    """Each 'restart' builds a brand-new app on the same database."""

    def setUp(self):
        self.db = "nexora_test_" + uuid4().hex[:10]
        self.key = Fernet.generate_key().decode()

    def tearDown(self):
        client = MongoClient(URI)
        client.drop_database(self.db)
        client.close()

    def boot(self, mode="dev", key="same", **extra):
        settings = Settings(
            environment="development", auth_mode_setting=mode, mongodb_uri=URI, mongodb_db=self.db,
            token_encryption_key=self.key if key == "same" else (key or ""),
            google_client_id=CLIENT_ID, google_client_secret="s", allowed_test_users_setting="test1@nexora.test",
            **extra)
        app = create_app(settings)
        return app, TestClient(app, follow_redirects=False)

    def login(self, client):
        client.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})

    def test_a_signed_in_user_and_their_tasks_survive_a_restart(self):
        _, first = self.boot()
        self.login(first)
        first.post(BASE + "/tasks", json=ITEM)
        cookie = first.cookies.get("nexora_session")
        _, second = self.boot()
        second.cookies.set("nexora_session", cookie)
        self.assertEqual(second.get(BASE + "/auth/session").status_code, 200)
        self.assertEqual([t["title"] for t in second.get(BASE + "/tasks").json()], ["Send it"])

    def test_signing_out_ends_the_session_for_good(self):
        _, first = self.boot()
        self.login(first)
        cookie = first.cookies.get("nexora_session")
        first.post(BASE + "/auth/logout")
        _, second = self.boot()
        second.cookies.set("nexora_session", cookie)
        self.assertEqual(second.get(BASE + "/auth/session").status_code, 401)

    def test_the_database_never_holds_a_usable_session_id(self):
        _, first = self.boot()
        self.login(first)
        cookie = first.cookies.get("nexora_session")
        raw = MongoClient(URI)[self.db]["sessions"].find_one()
        self.assertNotIn(cookie, str(raw))
        self.assertEqual(raw["_id"], session_key(cookie))

    def test_an_expired_session_is_not_revived(self):
        app, first = self.boot()
        self.login(first)
        cookie = first.cookies.get("nexora_session")
        from datetime import UTC, datetime, timedelta
        MongoClient(URI)[self.db]["sessions"].update_many({}, {"$set": {"expires_at": datetime.now(UTC) - timedelta(minutes=1)}})
        _, second = self.boot()
        second.cookies.set("nexora_session", cookie)
        self.assertEqual(second.get(BASE + "/auth/session").status_code, 401)

    def test_delete_my_data_removes_stored_sessions_and_tokens(self):
        app, client = self.boot(mode="google")
        google = FakeGoogle()
        app.state.google_oauth = google
        q = parse_qs(urlparse(client.get(BASE + "/auth/google/login").headers["location"]).query)
        google.nonce = app.state.sessions._pending[q["state"][0]].nonce
        client.get(BASE + "/auth/google/callback", params={"code": "ok", "state": q["state"][0]})
        app.state.tokens.save("google:g-1", REFRESH, "s", "gmail")
        app.state.tokens.save("google:g-1", REFRESH, "s", "calendar")
        mongo = MongoClient(URI)[self.db]
        self.assertEqual((mongo["sessions"].count_documents({}), mongo["provider_tokens"].count_documents({})), (1, 2))
        client.delete(BASE + "/account/data")
        self.assertEqual((mongo["sessions"].count_documents({}), mongo["provider_tokens"].count_documents({})), (0, 0))

    def test_tokens_survive_a_restart_with_the_same_key_and_not_with_another(self):
        first, _ = self.boot(mode="google")
        first.state.tokens.save("google:g-1", REFRESH, "scope", "calendar")
        again, _ = self.boot(mode="google")
        self.assertEqual(again.state.tokens.get("google:g-1", "calendar").refresh_token, REFRESH)
        self.assertTrue(again.state.tokens.has("google:g-1", "calendar"))
        other, _ = self.boot(mode="google", key=Fernet.generate_key().decode())
        self.assertIsNone(other.state.tokens.get("google:g-1", "calendar"))  # cannot decrypt: disconnected
        self.assertFalse(MongoClient(URI)[self.db]["provider_tokens"].count_documents({}))  # and the unreadable record is removed

    def test_tokens_are_stored_encrypted(self):
        app, _ = self.boot(mode="google")
        app.state.tokens.save("google:g-1", "SECRET-REFRESH-TOKEN", "scope", "gmail")
        self.assertNotIn(b"SECRET-REFRESH-TOKEN", bytes(MongoClient(URI)[self.db]["provider_tokens"].find_one()["blob"]))

    def test_without_a_configured_key_tokens_are_not_saved_at_all(self):
        app, _ = self.boot(mode="google", key="")
        app.state.tokens.save("google:g-1", REFRESH, "scope", "gmail")
        self.assertEqual(MongoClient(URI)[self.db]["provider_tokens"].count_documents({}), 0)

    def test_health_reports_a_reachable_database(self):
        _, client = self.boot()
        body = client.get("/health").json()
        self.assertEqual((body["status"], body["database"]["driver"], body["database"]["reachable"]), ("ok", "mongodb", True))

    def test_a_retried_confirmation_from_two_tabs_saves_one_task(self):
        _, client = self.boot()
        self.login(client)
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _: client.post(BASE + "/tasks", json=ITEM), range(16)))
        self.assertEqual({r.status_code for r in results}, {201})
        self.assertEqual(len({r.json()["id"] for r in results}), 1)
        self.assertEqual(len(client.get(BASE + "/tasks").json()), 1)


class FailureTests(unittest.TestCase):
    def test_sessions_keep_working_in_memory_when_storage_fails(self):
        store = SessionStore(8, Flaky())
        session = store.create("u1", "a@b.c", "A", "dev")
        self.assertEqual(store.get(session.id).user_id, "u1")
        self.assertIsNone(store.get("never-issued"))  # a failed lookup never grants access

    def test_a_logout_sticks_even_when_storage_cannot_record_it(self):
        store = SessionStore(8, Flaky())
        session = store.create("u1", "a@b.c", "A", "dev")
        store.delete(session.id)
        self.assertIsNone(store.get(session.id))

    def test_deleting_a_users_sessions_sticks_when_storage_fails(self):
        store = SessionStore(8, Flaky())
        a, b = store.create("u1", "a@b.c", "A", "dev"), store.create("u2", "x@y.z", "X", "dev")
        self.assertEqual(store.delete_user("u1"), 1)
        self.assertIsNone(store.get(a.id))
        self.assertIsNotNone(store.get(b.id))

    def test_tokens_keep_working_in_memory_and_removal_sticks_when_storage_fails(self):
        store = TokenStore(Fernet.generate_key().decode(), Flaky())
        store.save("u1", REFRESH, "scope", "gmail")
        self.assertEqual(store.get("u1").refresh_token, REFRESH)
        store.delete("u1")
        self.assertFalse(store.has("u1"))
        self.assertIsNone(store.get("u1"))
        self.assertFalse(TokenStore(Fernet.generate_key().decode(), Flaky()).has("nobody"))  # failed lookup: not connected

    def test_a_database_outage_mid_request_is_a_plain_503_without_details(self):
        app = create_app(Settings(environment="development", auth_mode_setting="local"))

        class Down:
            def __getattr__(self, name):
                def fail(*a, **k):
                    raise AutoReconnect("mongodb://user:PASSWORD@host:27017 refused")
                return fail
        app.state.tasks = Down()
        client = TestClient(app)
        for response in (client.get(BASE + "/tasks"), client.post(BASE + "/tasks", json={"title": "x"})):
            self.assertEqual((response.status_code, response.json()), (503, {"detail": "storage_unavailable"}))
            self.assertNotIn("PASSWORD", response.text)

    def test_health_says_degraded_when_the_database_is_down(self):
        app = create_app(Settings(environment="development", auth_mode_setting="local"))

        class Down:
            def ping(self):
                raise AutoReconnect("down")
        app.state.tasks = Down()
        body = TestClient(app).get("/health").json()
        self.assertEqual((body["status"], body["database"]["reachable"]), ("degraded", False))

    def test_memory_storage_health_is_ok(self):
        body = TestClient(create_app(Settings(environment="development", auth_mode_setting="local"))).get("/health").json()
        self.assertEqual(body["status"], "ok")


class ConcurrencyTests(unittest.TestCase):
    def test_parallel_users_never_see_each_others_tasks(self):
        app = create_app(Settings(environment="development", auth_mode_setting="dev"))
        clients = []
        for email in ("test1@nexora.test", "test2@nexora.test"):
            client = TestClient(app)
            client.post(BASE + "/auth/dev/login", json={"email": email})
            clients.append(client)

        def work(n):
            client = clients[n % 2]
            client.post(BASE + "/tasks", json={"title": f"user{n % 2}-task{n}"})
            return [t["title"] for t in client.get(BASE + "/tasks").json()]

        with ThreadPoolExecutor(8) as pool:
            seen = list(pool.map(work, range(60)))
        for n, titles in enumerate(seen):
            self.assertTrue(all(t.startswith(f"user{n % 2}-") for t in titles), titles)
        self.assertEqual(sum(len(c.get(BASE + "/tasks").json()) for c in clients), 60)

    def test_deleting_data_while_another_user_works_leaves_them_alone(self):
        app = create_app(Settings(environment="development", auth_mode_setting="dev"))
        one, two = TestClient(app), TestClient(app)
        one.post(BASE + "/auth/dev/login", json={"email": "test1@nexora.test"})
        two.post(BASE + "/auth/dev/login", json={"email": "test2@nexora.test"})
        two.post(BASE + "/tasks", json={"title": "keep"})
        with ThreadPoolExecutor(4) as pool:
            jobs = [pool.submit(one.delete, BASE + "/account/data")] + [pool.submit(two.get, BASE + "/tasks") for _ in range(10)]
            codes = [job.result().status_code for job in jobs]
        self.assertEqual(codes[0], 200)
        self.assertEqual(set(codes[1:]), {200})
        self.assertEqual([t["title"] for t in two.get(BASE + "/tasks").json()], ["keep"])


if __name__ == "__main__":
    unittest.main()
