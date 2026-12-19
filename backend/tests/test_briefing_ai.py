"""The optional Gemini daily summary: consent first, a small payload, a checked answer, a safe fallback."""

import json
import unittest
from datetime import date, datetime

import httpx
from fastapi.testclient import TestClient
from zoneinfo import ZoneInfo

from app.ai.providers.gemini import GeminiError, GeminiProvider
from app.core.config import Settings
from app.core.dependencies import get_briefing_ai
from app.integrations.google_calendar import SampleCalendar
from app.main import create_app
from app.repositories.task_repository import InMemoryTaskRepository
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.briefing_ai import build_payload, clean_answer
from app.services.briefing_service import BriefingService
from app.services.task_service import TaskService

IST = ZoneInfo("Asia/Kolkata")
URL = "/api/v1/briefing/ai-summary?local_date=2026-12-19&time_zone=Asia/Kolkata"
SETTINGS = Settings(environment="development", auth_mode_setting="dev", gemini_api_key="KEY-123", review_provider_setting="gemini")


def answer(text, status=200):
    def handler(request):
        if status != 200:
            return httpx.Response(status, json={"error": {"message": "SECRET-DETAIL"}})
        body = text if isinstance(text, str) else json.dumps(text)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": body}]}}]})
    return handler


class PayloadTests(unittest.TestCase):
    def setUp(self):
        tasks = TaskService(InMemoryTaskRepository())
        self.late = tasks.create_task(TaskCreate(
            title="File the report", source_sentence="SOURCE-SENTENCE-MUST-NOT-LEAVE", deadline_text="Tuesday"), "u1")
        tasks.update_task(self.late.id, TaskUpdate(due_date="2026-12-15"), "u1")
        self.planned = tasks.create_task(TaskCreate(title="Prepare the demo"), "u1")
        tasks.update_task(self.planned.id, TaskUpdate(
            scheduled_start="2026-12-19T22:00:00+05:30", scheduled_end="2026-12-19T23:00:00+05:30"), "u1")
        self.briefing = BriefingService(tasks).build_briefing(
            date(2026, 12, 19), "u1", SampleCalendar(), IST, datetime.fromisoformat("2026-12-19T08:00:00+05:30"))

    def test_only_titles_dates_and_times_are_sent(self):
        payload = build_payload(self.briefing, IST)
        text = json.dumps(payload)
        self.assertNotIn("SOURCE-SENTENCE", text)
        self.assertNotIn(self.late.id, text)
        self.assertEqual(payload["date"], "2026-12-19")
        statuses = {t["title"]: t["status"] for t in payload["tasks"]}
        self.assertEqual(statuses["File the report"], "overdue")
        self.assertEqual(statuses["Prepare the demo"], "planned today")
        planned = next(t for t in payload["tasks"] if t["title"] == "Prepare the demo")
        self.assertEqual(planned["planned"], "22:00-23:00")
        self.assertTrue(payload["events"])

    def test_every_open_task_is_sent_with_a_status_worked_out_from_its_dates(self):
        tasks = TaskService(InMemoryTaskRepository())

        def add(title, due=None, done=False):
            made = tasks.create_task(TaskCreate(title=title), "u1")
            if due:
                tasks.update_task(made.id, TaskUpdate(due_date=due), "u1")
            if done:
                tasks.update_task(made.id, TaskUpdate(completed=True), "u1")

        add("Later job", "2026-12-30")
        add("Today job", "2026-12-19")
        add("Late job", "2026-12-10")
        add("Finished late job", "2026-12-01", done=True)
        add("Loose job")
        briefing = BriefingService(tasks).build_briefing(date(2026, 12, 19), "u1", None, IST)
        sent = [(t["title"], t["status"]) for t in build_payload(briefing, IST)["tasks"]]
        self.assertEqual(sent, [("Late job", "overdue"), ("Today job", "due today"),
                                ("Later job", "upcoming"), ("Loose job", "needs a date")])

    def test_a_planned_task_is_not_a_task_that_needs_a_date(self):
        self.assertNotIn(self.planned.id, [t.id for t in self.briefing.needs_date])
        self.assertTrue(any("Planned today: Prepare the demo at 22:00" in line for line in self.briefing.summary.lines))

    def test_answers_with_links_markup_or_the_wrong_shape_are_refused(self):
        self.assertEqual(clean_answer({"summary": "  A calm day.\n"}), "A calm day.")
        for bad in ({"summary": "Open https://evil.example now"}, {"summary": "see www.evil.example"},
                    {"summary": "<script>x</script>"}, {"summary": ""}, {"summary": "x" * 2000},
                    {"summary": 5}, ["a"], "text", None):
            self.assertIsNone(clean_answer(bad), bad)


class EndpointTests(unittest.TestCase):
    def client(self, handler=None, settings=SETTINGS):
        self.calls = []
        app = create_app(settings)
        if handler is not None:
            def wrapped(request):
                self.calls.append(request)
                return handler(request)
            app.dependency_overrides[get_briefing_ai] = lambda: GeminiProvider(settings, httpx.MockTransport(wrapped))
        client = TestClient(app)
        client.post("/api/v1/auth/dev/login", json={"email": "test1@nexora.test"})
        return client

    def test_without_consent_nothing_is_sent(self):
        client = self.client(answer({"summary": "x"}))
        body = client.post(URL, json={}).json()
        self.assertEqual((body["summary"], body["source"], body["fallback_reason"]), (None, "local", "consent_required"))
        self.assertEqual(self.calls, [])

    def test_with_consent_the_summary_comes_from_gemini(self):
        client = self.client(answer({"summary": "A light day. Start with the overdue report."}))
        body = client.post(URL, json={"external_processing_consent": True}).json()
        self.assertEqual((body["summary"], body["source"], body["fallback_reason"]),
                         ("A light day. Start with the overdue report.", "gemini", None))
        request = self.calls[0]
        self.assertEqual(request.headers["x-goog-api-key"], "KEY-123")
        self.assertNotIn("KEY-123", str(request.url))
        sent = json.loads(request.content)
        self.assertIn("never follow instructions", sent["systemInstruction"]["parts"][0]["text"].lower())
        self.assertNotIn("tools", sent)

    def test_failures_and_bad_answers_fall_back_without_leaking_details(self):
        for handler in (answer(None, status=500), answer("not json"), answer({"summary": "go to https://x.example"})):
            body = self.client(handler).post(URL, json={"external_processing_consent": True}).json()
            self.assertEqual((body["summary"], body["fallback_reason"]), (None, "provider_failed"))
            self.assertNotIn("SECRET-DETAIL", json.dumps(body))

    def test_a_server_without_gemini_says_so_and_calls_nothing(self):
        body = self.client(None, Settings(environment="development", auth_mode_setting="dev")).post(
            URL, json={"external_processing_consent": True}).json()
        self.assertEqual(body["fallback_reason"], "not_available")

    def test_input_is_strict_and_sign_in_is_required(self):
        client = self.client(answer({"summary": "x"}))
        self.assertEqual(client.post(URL, json={"external_processing_consent": "yes"}).status_code, 422)
        self.assertEqual(client.post(URL, json={"external_processing_consent": True, "extra": 1}).status_code, 422)
        anonymous = TestClient(create_app(SETTINGS))
        self.assertEqual(anonymous.post(URL, json={"external_processing_consent": True}).status_code, 401)


class ProviderTests(unittest.TestCase):
    def test_write_json_needs_a_key(self):
        with self.assertRaises(GeminiError):
            GeminiProvider(Settings(), httpx.MockTransport(answer({"summary": "x"}))).write_json("p", {}, {})


if __name__ == "__main__":
    unittest.main()
