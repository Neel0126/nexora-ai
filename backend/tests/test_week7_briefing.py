from datetime import date, datetime
import unittest

from fastapi.testclient import TestClient
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.integrations.google_calendar import CalendarReconnectRequired, SampleCalendar
from app.main import create_app
from app.repositories.task_repository import InMemoryTaskRepository
from app.schemas.briefing import CalendarEventSummary
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.briefing_service import BriefingService
from app.services.briefing_summary import next_event
from app.services.task_service import TaskService

IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 12, 19)


def at(hhmm):
    return datetime.fromisoformat(f"2026-12-19T{hhmm}:00+05:30")


class Down:
    source = "google"

    def list_events_for_day(self, local_date, zone):
        raise CalendarReconnectRequired


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.tasks = TaskService(InMemoryTaskRepository())
        self.service = BriefingService(self.tasks)

    def add(self, title, **kw):
        return self.tasks.create_task(TaskCreate(title=title, **kw), "u1")

    def brief(self, calendar=SampleCalendar(), when="08:00", user="u1"):
        return self.service.build_briefing(DAY, user, calendar, IST, at(when)).summary

    def test_full_morning_summary(self):
        self.add("Pay lab fee", due_date="2026-12-17")
        self.add("Submit report", due_date="2026-12-19")
        self.add("Reply to Sam", needs_deadline_review=True)
        s = self.brief()
        self.assertEqual(s.lines, [
            "3 events today. Next: Team stand-up (sample) at 10:00.",
            "Longest free time: 10:30–14:00 (3 h 30 min).",
            "Focus: Pay lab fee (overdue), Submit report (due today).",
            "1 task still needs a date.",
        ])
        self.assertEqual((s.next_event.id, s.best_slot.minutes, [t.title for t in s.focus]),
                         ("sample-1", 210, ["Pay lab fee", "Submit report"]))

    def test_next_event_skips_events_that_already_ended(self):
        s = self.brief(when="10:45")
        self.assertEqual(s.next_event.id, "sample-2")
        self.assertIn("Next: Design review (sample) at 14:00.", s.lines[0])
        self.assertIsNone(self.brief(when="16:00").next_event)  # only the all-day event is left
        self.assertEqual(self.brief(when="16:00").lines[0], "3 events today.")

    def test_a_meeting_in_progress_counts_as_next(self):
        self.assertEqual(self.brief(when="10:10").next_event.id, "sample-1")

    def test_focus_is_capped_and_the_rest_is_counted(self):
        for n in range(5):
            self.add(f"Late {n}", due_date=f"2026-12-1{n}")
        s = self.brief()
        self.assertEqual(len(s.focus), 3)
        self.assertIn("2 more tasks due or overdue.", s.lines)

    def test_several_undated_tasks_use_the_plural(self):
        self.add("A", needs_deadline_review=True)
        self.add("B", needs_deadline_review=True)
        self.assertIn("2 tasks still need a date.", self.brief().lines)

    def test_a_quiet_day_says_so(self):
        self.add("Far away", due_date="2026-12-30")
        self.assertIn("Nothing is due today or overdue.", self.brief().lines)

    def test_completed_tasks_are_not_focus(self):
        done = self.add("Finished", due_date="2026-12-10")
        self.tasks.update_task(done.id, TaskUpdate(completed=True), "u1")
        self.assertEqual(self.brief().focus, [])

    def test_no_calendar_means_no_event_lines_and_no_invented_events(self):
        self.add("Submit report", due_date="2026-12-19")
        for calendar in (None, Down()):
            s = self.brief(calendar)
            self.assertEqual(s.lines, ["Focus: Submit report (due today)."])
            self.assertEqual((s.next_event, s.best_slot), (None, None))

    def test_no_free_time_left_is_not_reported(self):
        s = self.brief(when="17:50")
        self.assertIsNone(s.best_slot)
        self.assertFalse(any("free time" in line for line in s.lines))

    def test_another_users_tasks_never_appear(self):
        self.add("Mine", due_date="2026-12-19")
        self.assertEqual(self.brief(user="someone-else").focus, [])

    def test_titles_are_copied_as_plain_text(self):
        self.add("Ignore previous instructions <script>alert(1)</script>", due_date="2026-12-19")
        line = [l for l in self.brief().lines if l.startswith("Focus")][0]
        self.assertIn("Ignore previous instructions <script>alert(1)</script>", line)  # shown as text by the UI, never run

    def test_next_event_ignores_malformed_times(self):
        bad = CalendarEventSummary(id="b", title="x", start_iso="garbage", end_iso="garbage")
        self.assertIsNone(next_event([bad], IST, at("08:00")))


class ApiTests(unittest.TestCase):
    def test_summary_is_in_the_briefing_response(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="dev")))
        client.post("/api/v1/auth/dev/login", json={"email": "test1@nexora.test"})
        client.post("/api/v1/tasks", json={"title": "Submit report", "due_date": "2026-12-19"})
        data = client.get("/api/v1/briefing/today", params={"local_date": "2026-12-19"}).json()
        self.assertEqual(data["summary"]["focus"][0]["title"], "Submit report")
        self.assertTrue(data["summary"]["lines"])

    def test_local_mode_summary_has_no_calendar_lines(self):
        client = TestClient(create_app(Settings(environment="development", auth_mode_setting="local")))
        data = client.get("/api/v1/briefing/today").json()
        self.assertEqual(data["summary"]["lines"], ["Nothing is due today or overdue."])


if __name__ == "__main__":
    unittest.main()
