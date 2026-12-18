from concurrent.futures import ThreadPoolExecutor
from dataclasses import FrozenInstanceError
from datetime import timedelta
from threading import Barrier
import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.dependencies import get_current_user, get_task_repository
from app.main import create_app
from app.repositories.task_repository import InMemoryTaskRepository
from app.schemas.task import TaskCreate
from app.services.task_service import TaskService

TASKS = "/api/v1/tasks"
REVIEW = "/api/v1/emails/review"
BRIEFING = "/api/v1/briefing/today"


class TaskApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.user = "alice"
        self.app.dependency_overrides[get_current_user] = lambda: self.user
        self.client = TestClient(self.app)

    def add(self, item):
        result = self.client.post(TASKS, json=item)
        self.assertEqual(result.status_code, 201)
        return result.json()

    def test_two_actions_retries_and_identical_messages(self):
        body = "Please send the slides and confirm the room. Reply today."
        for message in ["id-1", "id-2"]:
            payload = {"body": body, "source_message_id": message}
            items = self.client.post(REVIEW, json=payload).json()["suggestions"]
            self.assertEqual(len(items), 3)
            self.assertEqual(items[0]["source_sentence"], items[1]["source_sentence"])
            for item in items:
                self.assertEqual(self.add(item), self.add(item))
        self.assertEqual(len(self.client.get(TASKS).json()), 6)

    def test_distinct_pastes_and_types(self):
        request = "Please confirm attendance."
        for body in [request, "Details attached. " + request]:
            item = self.client.post(REVIEW, json={"body": body}).json()["suggestions"][0]
            self.assertEqual(self.add(item), self.add(item))
        self.add(dict(item, source_type="email"))
        self.assertEqual(len(self.client.get(TASKS).json()), 3)

    def test_legacy_confirmations_and_independent_manual_tasks(self):
        item = dict(title="Send", source_sentence="Send and confirm.")
        self.assertEqual(self.add(item), self.add(item))
        self.add(dict(item, title="Confirm"))
        for _ in range(2):
            self.add({"title": "Manual"})
        self.assertEqual(len(self.client.get(TASKS).json()), 4)

    def test_ownership_on_every_operation(self):
        item = dict(title="Submit notes", suggestion_id="a", source_message_id="m")
        alice = self.add(item)
        self.assertNotIn("user_id", alice)
        path = TASKS + "/" + alice["id"]
        self.user = "bob"
        self.assertEqual(self.client.get(TASKS, headers={"X-User-Id": "alice"}).json(), [])
        self.assertEqual(self.client.patch(path, json={"title": "Edited"}).status_code, 404)
        self.assertEqual(self.client.delete(path).status_code, 404)
        bob = self.add(item)
        self.assertNotEqual(alice["id"], bob["id"])
        self.assertEqual(self.client.get(BRIEFING).json()["tasks"], [bob])
        self.user = "alice"
        self.assertEqual(self.client.get(TASKS).json(), [alice])
        self.assertEqual(self.client.get(BRIEFING).json()["tasks"], [alice])
        self.assertEqual(self.client.post(TASKS, json=dict(item, user_id="bob")).status_code, 422)

    def test_update_deadline_complete_delete_and_reconfirm(self):
        item = dict(title="Check notes", source_sentence="Check notes.")
        task = self.add(item)
        path = TASKS + "/" + task["id"]
        self.assertTrue(task["needs_deadline_review"])
        result = self.client.patch(path, json={"title": "Check", "deadline_text": "Monday"}).json()
        self.assertFalse(result["needs_deadline_review"])
        self.assertEqual(result["title"], "Check")
        result = self.client.patch(path, json={"completed": True, "deadline_text": None}).json()
        self.assertTrue(result["completed"])
        self.assertTrue(result["needs_deadline_review"])
        self.assertIsNone(result["deadline_text"])
        self.assertEqual(self.add(item), result)
        self.assertEqual(self.client.delete(path).status_code, 204)
        self.assertEqual(self.client.delete(path).status_code, 404)
        self.assertNotEqual(self.add(item)["id"], task["id"])

    def test_strict_create_and_patch(self):
        path = TASKS + "/" + self.add({"title": "Demo"})["id"]
        for body in [{}, {"title": " "}, {"completed": "true"}, {"completed": 1},
                     {"title": None}, {"user_id": "bob"}, {"suggestion_id": "new"}]:
            self.assertEqual(self.client.patch(path, json=body).status_code, 422)
        for fields in [{"title": "a" * 301}, {"deadline_text": " "}, {"needs_deadline_review": 1},
                       {"source_message_id": "x" * 161}, {"source_type": "email"}]:
            self.assertEqual(self.client.post(TASKS, json={"title": "x", **fields}).status_code, 422)

    def test_repository_is_app_scoped(self):
        self.add({"title": "Demo"})
        self.assertEqual(TestClient(create_app()).get(TASKS).json(), [])


class RepositoryTests(unittest.TestCase):
    def test_simultaneous_confirmations(self):
        repo = InMemoryTaskRepository()
        tasks = TaskService(repo)
        start = Barrier(12)
        payload = TaskCreate(title="Finish", source_sentence="Finish.", suggestion_id="s")

        def confirm(i):
            start.wait(timeout=10)
            return tasks.create_task(payload, str(i % 2))

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(confirm, range(12)))
        self.assertEqual(len({r.id for r in results}), 2)
        for owner in ["0", "1"]:
            self.assertEqual(len(repo.list_by_user(owner)), 1)

    def test_immutable_owned_snapshots_and_utc(self):
        repo = InMemoryTaskRepository()
        task = TaskService(repo).create_task(TaskCreate(title="Before"), "a")
        snapshot = repo.get_by_id(task.id, "a")
        self.assertEqual(snapshot.created_at.utcoffset(), timedelta(0))
        self.assertIsNone(repo.get_by_id(task.id, "b"))
        with self.assertRaises(FrozenInstanceError):
            snapshot.title = "Mutation"
        with self.assertRaises(ValueError):
            repo.update(task.id, "a", {"user_id": "b"})
        repo.update(task.id, "a", {"title": "After"})
        self.assertEqual(snapshot.title, "Before")
        self.assertEqual(repo.get_by_id(task.id, "a").title, "After")


class PrivacyTests(unittest.TestCase):
    def test_fail_closed(self):
        for environment in ["production", "staging", ""]:
            client = TestClient(create_app(Settings(environment=environment)))
            self.assertEqual(client.get(TASKS).status_code, 401)
            self.assertEqual(client.get(BRIEFING).status_code, 401)
            for path in [REVIEW, "/api/email/review"]:
                self.assertEqual(client.post(path, json={"body": "Reply."}).status_code, 401)
        remote = TestClient(create_app(), client=("192.0.2.1", 1234))
        self.assertEqual(remote.get(TASKS).status_code, 401)

    def test_private_errors_and_no_cache(self):
        app = create_app()
        client = TestClient(app)
        response = client.post(REVIEW, json={"body": "secret" * 5000})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("secret", response.text)

        def broken():
            raise RuntimeError("secret")

        app.dependency_overrides[get_task_repository] = broken
        failure = client.get(TASKS)
        self.assertEqual(failure.status_code, 500)
        self.assertNotIn("secret", failure.text)
        for result in [response, failure, client.post(REVIEW, json={"body": "Info."})]:
            self.assertEqual(result.headers["cache-control"], "no-store")

    def test_origin_restrictions(self):
        client = TestClient(create_app())
        denied = client.post(TASKS, json={"title": "x"}, headers={"Origin": "https://example.org"})
        self.assertEqual(denied.status_code, 403)
        origin = "http://127.0.0.1:5173"
        allowed = client.get(TASKS, headers={"Origin": origin})
        self.assertEqual(allowed.headers["access-control-allow-origin"], origin)
        self.assertEqual(allowed.json(), [])
        self.assertEqual(client.get(TASKS, headers={"Host": "example.org"}).status_code, 400)
