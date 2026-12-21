import unittest
import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.core.dependencies import get_task_repository
from app.repositories.task_repository import InMemoryTaskRepository


class ApiV1SmokeTests(unittest.TestCase):
    def setUp(self):
        app = create_app()
        repo = InMemoryTaskRepository()
        app.dependency_overrides[get_task_repository] = lambda: repo
        self.client = TestClient(app)

    def test_dashboard_examples(self):
        path = Path(__file__).resolve().parents[2] / "frontend/src/examples.json"
        examples = json.loads(path.read_text(encoding="utf-8"))
        expected = {
            "Product launch": ["by Thursday", "today", None],
            "Team follow-up": ["by tomorrow", "next Friday"],
            "Office update": [],
        }
        for example in examples:
            with self.subTest(example=example["name"]):
                result = self.client.post("/api/v1/emails/review", json={"body": example["body"]})
                self.assertEqual(result.status_code, 200)
                review = result.json()
                self.assertEqual(review["method"], "local-rules")
                suggestions = review["suggestions"]
                self.assertEqual([s["deadline_text"] for s in suggestions], expected[example["name"]])
                for item in suggestions:
                    self.assertIn(item["source_sentence"], example["body"])
        self.assertEqual(self.client.get("/api/v1/tasks").json(), [])

    def test_review_to_confirm_to_complete(self):
        body = "Could you please send the folder by tomorrow? Reply today."
        review = self.client.post("/api/v1/emails/review", json={
            "body": body, "received_at": "2026-12-18T22:30:00+05:30", "time_zone": "Asia/Kolkata"}).json()
        suggestion = review["suggestions"][0]
        self.assertEqual(suggestion, {
            "title": "Send the folder",
            "source_type": "paste",
            "source_message_id": "aab97d72ffcac599a63dadb6b2e8b271611362a119637c7dda7ccd6b85d567e5",
            "suggestion_id": "c28e5ff0a1be70c24ee3ef23d7c0035ec501e4218b87d8c2a1b749840795cd22",
            "deadline_text": "by tomorrow",
            "source_sentence": "Could you please send the folder by tomorrow?",
            "due_date": "2026-12-19",  # received Friday evening, so tomorrow is Saturday
            "category": "uncertain",
            "urgency": "high",
        })
        task = self.client.post("/api/v1/tasks", json=suggestion)
        self.assertEqual(task.status_code, 201)
        self.assertEqual(self.client.get("/api/v1/tasks").json(), [task.json()])
        path = "/api/v1/tasks/" + task.json()["id"]
        self.assertTrue(self.client.patch(path, json={"completed": True}).json()["completed"])

    def test_long_suggestion_is_saveable(self):
        body = "Please review " + "a" * 19986
        response = self.client.post("/api/v1/emails/review", json={"body": body})
        item = response.json()["suggestions"][0]
        self.assertEqual(len(item["title"]), 300)
        self.assertEqual(item["source_sentence"], body)
        self.assertEqual(self.client.post("/api/v1/tasks", json=item).status_code, 201)

    def test_health_and_auth_status(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["status"], "ok")

        auth = self.client.get("/api/v1/auth/status")
        self.assertEqual(auth.status_code, 200)
        self.assertFalse(auth.json()["connected"])

    def test_documented_json_examples_match_the_api(self):
        path = Path(__file__).resolve().parents[2] / "docs/api.md"
        blocks = path.read_text(encoding="utf-8").split("```json\n")[1:]
        payload, review, saved = [json.loads(block.split("```")[0]) for block in blocks]
        result = self.client.post("/api/v1/emails/review", json=payload)
        self.assertEqual(result.json(), review)
        task = self.client.post("/api/v1/tasks", json=review["suggestions"][1]).json()
        self.assertEqual(task, dict(saved, id=task["id"], created_at=task["created_at"]))
        spec = self.client.get("/openapi.json").json()
        error = spec["components"]["schemas"]["ErrorResponse"]
        self.assertEqual(error["properties"]["detail"]["type"], "string")

    def test_tasks_and_briefing_flow(self):
        created = self.client.post(
            "/api/v1/tasks",
            json={
                "title": "Send the slides",
                "source_sentence": "Please send the slides by Thursday.",
                "deadline_text": "by Thursday",
            },
        )
        self.assertEqual(created.status_code, 201)
        task_id = created.json()["id"]

        # Confirming the same source sentence twice creates only one task.
        duplicate = self.client.post(
            "/api/v1/tasks",
            json={
                "title": "Send the slides",
                "source_sentence": "Please send the slides by Thursday.",
                "deadline_text": "by Thursday",
            },
        )
        self.assertEqual(duplicate.status_code, 201)
        self.assertEqual(duplicate.json()["id"], task_id)

        briefing = self.client.get("/api/v1/briefing/today")
        self.assertEqual(briefing.status_code, 200)
        self.assertEqual(len(briefing.json()["tasks"]), 1)
