"""Task storage on real MongoDB (skipped when it is not running) and the in-memory twin."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import unittest

from fastapi.testclient import TestClient
from pymongo import MongoClient
from pymongo.errors import WriteError

from app.core.config import Settings
from app.database.mongodb import build_task_repository
from app.main import create_app
from app.models.task import TaskModel
from app.repositories.mongo_task_repository import FIELDS, OPTIONAL_FIELDS, MongoTaskRepository
from app.repositories.task_repository import InMemoryTaskRepository

URI = "mongodb://127.0.0.1:27017"
BASE = "/api/v1"


def mongo_available() -> bool:
    try:
        MongoClient(URI, serverSelectionTimeoutMS=1000).admin.command("ping")
        return True
    except Exception:
        return False


HAS_MONGO = mongo_available()


def email_task(user="u1", message="m1", suggestion="s1", title="Send the report"):
    return TaskModel(user_id=user, title=title, source_type="email", source_message_id=message,
                     suggestion_id=suggestion, source_sentence="Please send the report by Friday.",
                     deadline_text="by Friday")


class RepositoryContract:
    """Behaviour every task repository must have."""

    def make(self):
        raise NotImplementedError

    def test_confirming_twice_saves_one_task(self):
        first = self.repo.save(email_task())
        second = self.repo.save(email_task())
        self.assertEqual(first.id, second.id)
        self.assertEqual(len(self.repo.list_by_user("u1")), 1)

    def test_two_suggestions_from_one_message_both_persist(self):
        self.repo.save(email_task(suggestion="s1"))
        self.repo.save(email_task(suggestion="s2", title="Confirm the venue"))
        self.assertEqual(len(self.repo.list_by_user("u1")), 2)

    def test_same_suggestion_for_two_users_is_two_tasks(self):
        self.repo.save(email_task(user="u1"))
        self.repo.save(email_task(user="u2"))
        self.assertEqual([len(self.repo.list_by_user(u)) for u in ("u1", "u2")], [1, 1])

    def test_manual_tasks_are_not_merged(self):
        for _ in range(2):
            self.repo.save(TaskModel(user_id="u1", title="Buy stamps"))
        self.assertEqual(len(self.repo.list_by_user("u1")), 2)

    def test_other_users_cannot_read_change_or_delete_a_task(self):
        task = self.repo.save(email_task())
        self.assertIsNone(self.repo.get_by_id(task.id, "u2"))
        self.assertIsNone(self.repo.update(task.id, "u2", {"completed": True}))
        self.assertFalse(self.repo.delete(task.id, "u2"))
        self.assertEqual(self.repo.list_by_user("u2"), [])
        self.assertFalse(self.repo.get_by_id(task.id, "u1").completed)

    def test_update_and_delete_by_owner(self):
        task = self.repo.save(email_task())
        updated = self.repo.update(task.id, "u1", {"title": "Send slides", "completed": True, "deadline_text": None})
        self.assertEqual((updated.title, updated.completed, updated.deadline_text), ("Send slides", True, None))
        self.assertEqual(self.repo.get_by_id(task.id, "u1").title, "Send slides")
        self.assertTrue(self.repo.delete(task.id, "u1"))
        self.assertEqual(self.repo.list_by_user("u1"), [])
        # A deleted suggestion can be confirmed again.
        self.assertEqual(len(self.repo.list_by_user("u1")) + (1 if self.repo.save(email_task()) else 0), 1)

    def test_immutable_fields_cannot_change(self):
        task = self.repo.save(email_task())
        for field in ("user_id", "source_sentence", "suggestion_id", "id"):
            with self.assertRaises(ValueError):
                self.repo.update(task.id, "u1", {field: "x"})

    def test_concurrent_confirmations_save_one_task(self):
        with ThreadPoolExecutor(12) as pool:
            ids = {t.id for t in pool.map(lambda _: self.repo.save(email_task()), range(24))}
        self.assertEqual(len(ids), 1)
        self.assertEqual(len(self.repo.list_by_user("u1")), 1)


class InMemoryTests(RepositoryContract, unittest.TestCase):
    def setUp(self):
        self.repo = InMemoryTaskRepository()


@unittest.skipUnless(HAS_MONGO, "MongoDB is not running")
class MongoTests(RepositoryContract, unittest.TestCase):
    def setUp(self):
        self.db = "nexora_test_" + uuid4().hex[:10]
        self.repo = MongoTaskRepository(URI, self.db)
        self.repo.ensure_schema()

    def tearDown(self):
        self.repo.close()
        client = MongoClient(URI)
        client.drop_database(self.db)
        client.close()

    def test_tasks_survive_a_restart(self):
        saved = self.repo.save(email_task())
        reopened = MongoTaskRepository(URI, self.db)
        self.assertEqual(reopened.get_by_id(saved.id, "u1"), saved)
        self.assertEqual(reopened.list_by_user("u1")[0].created_at.tzinfo is not None, True)
        reopened.close()

    def test_only_the_chosen_task_is_stored_never_the_email(self):
        self.repo.save(email_task())
        raw = MongoClient(URI)[self.db]["tasks"].find_one()
        self.assertEqual(set(raw), {"_id", *FIELDS, *OPTIONAL_FIELDS})
        client = MongoClient(URI)
        with self.assertRaises(WriteError):  # the collection validator refuses extra fields
            client[self.db]["tasks"].insert_one({**raw, "_id": "other", "suggestion_id": "z", "body": "whole email"})
        client.close()

    def test_unique_index_blocks_duplicates_even_around_the_code(self):
        self.repo.save(email_task())
        client = MongoClient(URI)
        raw = client[self.db]["tasks"].find_one()
        with self.assertRaises(WriteError):
            client[self.db]["tasks"].insert_one({**raw, "_id": "dup"})
        client.close()

    def test_ensure_schema_is_repeatable(self):
        self.repo.ensure_schema()
        self.repo.ensure_schema()
        self.repo.save(email_task())
        self.assertEqual(len(self.repo.list_by_user("u1")), 1)


@unittest.skipUnless(HAS_MONGO, "MongoDB is not running")
class DemoFlowTests(unittest.TestCase):
    """Reject one suggestion, confirm another twice, reload: exactly one task remains."""

    def setUp(self):
        self.db = "nexora_test_" + uuid4().hex[:10]

    def tearDown(self):
        client = MongoClient(URI)
        client.drop_database(self.db)
        client.close()

    def app(self):
        return create_app(Settings(environment="development", auth_mode_setting="dev",
                                   mongodb_uri=URI, mongodb_db=self.db))

    def sign_in(self, app, email="test1@nexora.test"):
        client = TestClient(app)
        client.post(BASE + "/auth/dev/login", json={"email": email})
        return client

    def payload(self, suggestion, title):
        return {"title": title, "source_type": "email", "source_message_id": "m1", "suggestion_id": suggestion,
                "source_sentence": f"Please {title.lower()}.", "deadline_text": "by Friday"}

    def test_reject_confirm_twice_reload_then_second_suggestion(self):
        client = self.sign_in(self.app())
        self.assertEqual(client.get("/health").json()["database"]["driver"], "mongodb")
        # Suggestion A is rejected: nothing is ever posted. Suggestion B is confirmed twice.
        first = client.post(BASE + "/tasks", json=self.payload("b", "Send the slides"))
        again = client.post(BASE + "/tasks", json=self.payload("b", "Send the slides"))
        self.assertEqual((first.status_code, again.json()["id"]), (201, first.json()["id"]))
        # A new app process (a reload of the server) still has exactly one task.
        client = self.sign_in(self.app())
        self.assertEqual([t["title"] for t in client.get(BASE + "/tasks").json()], ["Send the slides"])
        # A second, distinct suggestion from the same email persists alongside it.
        client.post(BASE + "/tasks", json=self.payload("c", "Confirm the venue"))
        client = self.sign_in(self.app())
        self.assertEqual(sorted(t["title"] for t in client.get(BASE + "/tasks").json()),
                         ["Confirm the venue", "Send the slides"])

    def test_second_user_does_not_see_or_touch_the_first_users_tasks(self):
        app = self.app()
        one = self.sign_in(app, "test1@nexora.test")
        task = one.post(BASE + "/tasks", json=self.payload("a", "Send the slides")).json()
        two = self.sign_in(app, "test2@nexora.test")
        self.assertEqual(two.get(BASE + "/tasks").json(), [])
        self.assertEqual(two.patch(BASE + f"/tasks/{task['id']}", json={"completed": True}).status_code, 404)
        self.assertEqual(two.delete(BASE + f"/tasks/{task['id']}").status_code, 404)
        self.assertFalse(one.get(BASE + "/tasks").json()[0]["completed"])


class StorageSelectionTests(unittest.TestCase):
    def test_no_uri_means_memory(self):
        repo, status = build_task_repository(Settings(environment="development", mongodb_uri=""))
        self.assertIsInstance(repo, InMemoryTaskRepository)
        self.assertEqual(status["driver"], "in-memory")

    def test_unreachable_database_falls_back_in_development_and_stops_in_production(self):
        dead = "mongodb://127.0.0.1:1"
        with self.assertLogs("nexora.storage", "WARNING") as logs:
            repo, status = build_task_repository(Settings(environment="development", mongodb_uri=dead))
        self.assertIsInstance(repo, InMemoryTaskRepository)
        self.assertEqual(status["driver"], "in-memory-fallback")
        self.assertIn("lost on restart", status["warning"])
        self.assertNotIn("127.0.0.1", " ".join(logs.output) + str(status))  # the URI is never reported
        with self.assertRaises(RuntimeError):
            build_task_repository(Settings(environment="production", mongodb_uri=dead))


if __name__ == "__main__":
    unittest.main()
