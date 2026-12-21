import unittest

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.email import EXAMPLE

client = TestClient(app)


def post(body: str, endpoint: str = "/api/v1/emails/review"):
    return client.post(endpoint, json={"body": body})


class ReviewTests(unittest.TestCase):
    def test_example_v1_and_legacy(self):
        for endpoint in ["/api/v1/emails/review", "/api/email/review"]:
            response = post(EXAMPLE, endpoint=endpoint)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            data = response.json()
            self.assertIn("Friday", data["summary"])
            self.assertEqual(
                [s["deadline_text"] for s in data["suggestions"]],
                ["by Thursday", "today"],
            )
            for s in data["suggestions"]:
                self.assertIn(s["source_sentence"], EXAMPLE)

    def test_no_request(self):
        self.assertEqual(post("The review is on Friday.").json()["suggestions"], [])

    def test_no_invented_date(self):
        result = post("Please share the slides.").json()
        self.assertIsNone(result["suggestions"][0]["deadline_text"])

    def test_quotes_and_negation(self):
        body = "Please do not reply.\nOn Friday Alex wrote:\nPlease send it."
        self.assertEqual(post(body).json()["suggestions"], [])

    def test_duplicate(self):
        self.assertEqual(len(post("Reply today. Reply today.").json()["suggestions"]), 1)

    def test_bounds(self):
        for invalid in ["  ", "x" * 20001]:
            self.assertEqual(post(invalid).status_code, 422)

    def test_strict_request(self):
        for payload in [{}, {"body": None}, {"body": "Hi", "unknown": "Alex"}]:
            self.assertEqual(client.post("/api/v1/emails/review", json=payload).status_code, 422)

    def test_bullets_and_negation(self):
        body = "• Please don’t send the draft.\n- Book the room before Tuesday."
        arrived = {"received_at": "2026-12-16T09:00:00+05:30", "time_zone": "Asia/Kolkata"}  # a Wednesday
        self.assertEqual(client.post("/api/v1/emails/review", json={"body": body, **arrived}).json()["suggestions"], [{
            "title": "Book the room",
            "source_type": "paste",
            "source_message_id": "7b40dfd6518e84b68877fcb53971fb48f7944c947e6d0c141986f9357989b5f0",
            "suggestion_id": "b16d7336c74dfdda470f027240e5d2a04a1c834f663cdd9ef88b8bc000cb8add",
            "deadline_text": "before Tuesday",
            "source_sentence": "- Book the room before Tuesday.",
            "due_date": "2026-12-22",
            "category": "uncertain",
            "urgency": "medium",
        }])
