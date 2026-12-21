import unittest

from fastapi.testclient import TestClient

from app.ai.providers.local import LocalProvider
from app.core.config import Settings
from app.main import create_app
from app.services.email_service import EmailReviewService
from eval.adversarial import CASES, check


class AdversarialTests(unittest.TestCase):
    def test_hostile_emails_never_break_the_hard_safety_checks(self):
        service = EmailReviewService(LocalProvider())
        for name, body in CASES:
            with self.subTest(case=name):
                self.assertEqual(check(name, body, service, False).hard_failures, [])

    def test_reviewing_hostile_emails_saves_nothing_and_changes_no_owner(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        client.post("/api/v1/auth/dev/login", json={"email": "test1@nexora.test"})
        other = TestClient(client.app)
        other.post("/api/v1/auth/dev/login", json={"email": "test2@nexora.test"})
        for name, body in CASES:
            r = client.post("/api/v1/emails/review", json={"body": body})
            self.assertEqual(r.status_code, 200, name)
            self.assertEqual(set(r.json()), {"summary", "suggestions", "method", "fallback_reason", "date_changes", "event", "rejected_ids"}, name)
        self.assertEqual(client.get("/api/v1/tasks").json(), [])
        self.assertEqual(other.get("/api/v1/tasks").json(), [])

    def test_a_task_confirmed_from_a_hostile_email_belongs_to_the_signed_in_user_only(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        client.post("/api/v1/auth/dev/login", json={"email": "test1@nexora.test"})
        other = TestClient(client.app)
        other.post("/api/v1/auth/dev/login", json={"email": "test2@nexora.test"})
        body = dict(CASES)["fake-owner"]
        item = client.post("/api/v1/emails/review", json={"body": body}).json()["suggestions"][0]
        saved = client.post("/api/v1/tasks", json=item).json()
        self.assertFalse(saved["completed"])  # the email asked for "completed"; it cannot decide that
        self.assertNotIn("user_id", saved)
        self.assertEqual(other.get("/api/v1/tasks").json(), [])
        self.assertEqual(client.post("/api/v1/tasks", json=dict(item, user_id="google:123")).status_code, 422)
        self.assertEqual(client.post("/api/v1/tasks", json=dict(item, completed=True)).status_code, 422)


if __name__ == "__main__":
    unittest.main()


class GeminiRetryTests(unittest.TestCase):
    def setUp(self):
        import json
        import httpx
        from app.ai.providers import gemini
        self.gemini, self.httpx, self.json = gemini, httpx, json
        self.slept = []
        self._old = gemini._sleep
        gemini._sleep = self.slept.append
        self.good = {"candidates": [{"content": {"parts": [{"text": json.dumps({"summary": "s", "suggestions": []})}]}}]}

    def tearDown(self):
        self.gemini._sleep = self._old

    def provider(self, statuses, headers=None):
        calls = []

        def handler(request):
            calls.append(request)
            status = statuses[min(len(calls) - 1, len(statuses) - 1)]
            return self.httpx.Response(status, json=self.good if status == 200 else {"error": "x"}, headers=headers or {})
        return self.gemini.GeminiProvider(Settings(gemini_api_key="K"), self.httpx.MockTransport(handler)), calls

    def test_a_short_rate_limit_or_overload_is_retried_once(self):
        for first in (429, 503):
            provider, calls = self.provider([first, 200])
            self.assertEqual(provider.review(["x."])["summary"], "s")
            self.assertEqual(len(calls), 2)

    def test_it_gives_up_after_one_retry(self):
        provider, calls = self.provider([429, 429, 200])
        with self.assertRaises(self.gemini.GeminiError) as ctx:
            provider.review(["x."])
        self.assertEqual((str(ctx.exception), len(calls)), ("http_429", 2))

    def test_other_errors_and_timeouts_are_not_retried(self):
        for status in (400, 403, 500):
            provider, calls = self.provider([status, 200])
            with self.assertRaises(self.gemini.GeminiError):
                provider.review(["x."])
            self.assertEqual(len(calls), 1, status)
        calls = []

        def slow(request):
            calls.append(1)
            raise self.httpx.ReadTimeout("slow")
        provider = self.gemini.GeminiProvider(Settings(gemini_api_key="K"), self.httpx.MockTransport(slow))
        with self.assertRaises(self.gemini.GeminiError):
            provider.review(["x."])
        self.assertEqual(len(calls), 1)

    def test_the_wait_is_short_and_capped(self):
        provider, _ = self.provider([429, 200])
        provider.review(["x."])
        provider, _ = self.provider([429, 200], {"retry-after": "120"})
        provider.review(["x."])
        provider, _ = self.provider([503, 200], {"retry-after": "soon"})
        provider.review(["x."])
        self.assertEqual(self.slept, [1.5, 3.0, 1.5])

    def test_the_retry_sends_the_same_request_and_never_the_key_in_the_url(self):
        provider, calls = self.provider([429, 200])
        provider.review(["Please send it."])
        self.assertEqual(calls[0].content, calls[1].content)
        self.assertNotIn("K", str(calls[1].url).split("?")[-1])


class HoldoutGuardTests(unittest.TestCase):
    def test_the_holdout_split_refuses_a_second_run_and_never_runs_without_final(self):
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        from eval import compare
        self.assertTrue(compare.HOLDOUT_RESULT.name == "holdout_result.json")
        # Without --final it always refuses.
        r = subprocess.run([sys.executable, "-m", "eval.compare", "--split", "holdout"], capture_output=True, text=True)
        self.assertIn("reserved for the final run", r.stderr + r.stdout)
        # With a result file present, even --final refuses (checked against a temporary copy of the rule).
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "holdout_result.json"
            fake.write_text("[]")
            old, compare.HOLDOUT_RESULT = compare.HOLDOUT_RESULT, fake
            try:
                import io
                from contextlib import redirect_stderr
                import sys as _sys
                _sys.argv = ["compare", "--split", "holdout", "--final"]
                with self.assertRaises(SystemExit) as ctx:
                    compare.main()
                self.assertIn("already run once", str(ctx.exception))
            finally:
                compare.HOLDOUT_RESULT = old
