import json
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.ai.providers.gemini import GeminiProvider
from app.core.dependencies import get_review_provider
from app.main import create_app
from app.services.email_service import EmailReviewService, ReviewUnavailable

EXAMPLES = json.loads(Path(__file__).with_name("emails.json").read_text(encoding="utf-8"))


class LocalReviewTests(unittest.TestCase):
    def test_lowercase_lines_and_follow_up_cancellation(self):
        result = EmailReviewService().review(
            "please review the notes\nsend the draft by Tuesday. This request was cancelled."
        )
        self.assertEqual([i.title for i in result.suggestions], ["Review the notes"])

    def test_distinct_long_requests_with_a_shared_prefix(self):
        prefix = "Please review " + "x" * 310
        result = EmailReviewService().review(prefix + " A. " + prefix + " B.")
        self.assertEqual(len(result.suggestions), 2)

    def test_labelled_emails(self):
        self.assertGreaterEqual(len(EXAMPLES), 10)
        for case in EXAMPLES:
            with self.subTest(case=case["label"]):
                result = EmailReviewService().review(case["body"])
                actual = [[s.title, s.deadline_text] for s in result.suggestions]
                self.assertEqual(actual, case["expected"])
                for s in result.suggestions:
                    self.assertIn(s.source_sentence, case["body"])
                self.assertEqual(result, EmailReviewService().review(case["body"]))

    def test_interview_details_and_no_side_effects(self):
        client = TestClient(create_app())
        body = EXAMPLES[0]["body"]
        data = client.post("/api/v1/emails/review", json={"body": body}).json()
        self.assertIn(body.split(". ")[0], data["summary"])
        a, b = data["suggestions"]
        self.assertEqual(a["source_sentence"], body.split(". ")[1])
        self.assertEqual(a["source_sentence"], b["source_sentence"])
        self.assertNotEqual(a["suggestion_id"], b["suggestion_id"])
        briefing = client.get("/api/v1/briefing/today").json()
        self.assertEqual(briefing["events"], [])
        self.assertEqual(briefing["tasks"], [])
        self.assertTrue(briefing["warnings"])
        self.assertEqual(client.get("/api/v1/calendar/events").status_code, 503)

    def test_external_provider_never_receives_content(self):
        class External(GeminiProvider):
            called = False

            def review(self, sentences):
                self.called = True

        provider = External()
        result = EmailReviewService(provider).review("Please upload this.")
        self.assertFalse(provider.called)
        self.assertEqual(result.method, "local-rules")
        self.assertEqual(result.fallback_reason, "consent_required")

    def test_provider_override_validation_and_grounding(self):
        class Stub:
            name = "stub"
            external = False
            result = {}

            def review(self, sentences):
                return self.result

        app = create_app()
        provider = Stub()
        app.dependency_overrides[get_review_provider] = lambda: provider
        client = TestClient(app)
        body = "Please upload the notes."
        candidate = dict(title="Upload the notes", source_sentence=body, deadline_text=None)
        for item in [dict(candidate, deadline_text="today"), dict(candidate, title=" "),
                     dict(candidate, source_sentence="private"), dict(candidate, tool="send")]:
            provider.result = dict(summary="test", suggestions=[item])
            response = client.post("/api/v1/emails/review", json={"body": body})
            self.assertEqual(response.status_code, 503)
            self.assertNotIn("private", response.text)
        provider.result = dict(summary="test", suggestions=[candidate])
        self.assertEqual(client.post("/api/v1/emails/review", json={"body": body}).json()["method"], "stub")
