"""Scheduling a task into a time block, inside Nexora."""

import unittest

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

BASE = "/api/v1"
DAY = "2026-12-21"
IST = "+05:30"


def block(start="10:00", end="11:00", day=DAY):
    return {"scheduled_start": f"{day}T{start}:00{IST}", "scheduled_end": f"{day}T{end}:00{IST}"}


class SchedulingTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(Settings(environment="development", auth_mode_setting="dev"))
        self.client = self.sign_in("test1@nexora.test")
        self.task = self.client.post(BASE + "/tasks", json={"title": "Write the report"}).json()

    def sign_in(self, email):
        client = TestClient(self.app)
        self.assertEqual(client.post(BASE + "/auth/dev/login", json={"email": email}).status_code, 200)
        return client

    def patch(self, changes, client=None, task_id=None):
        return (client or self.client).patch(f"{BASE}/tasks/{task_id or self.task['id']}", json=changes)

    def test_a_task_starts_unscheduled(self):
        self.assertEqual((self.task["scheduled_start"], self.task["scheduled_end"], self.task["calendar_event_id"]),
                         (None, None, None))

    def test_schedule_it_move_it_and_clear_it(self):
        r = self.patch(block())
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["scheduled_start"], f"{DAY}T10:00:00{IST}")
        r = self.patch(block("14:30", "15:00"))
        self.assertEqual(r.json()["scheduled_end"], f"{DAY}T15:00:00{IST}")
        r = self.patch({"scheduled_start": None, "scheduled_end": None})
        self.assertEqual((r.status_code, r.json()["scheduled_start"]), (200, None))

    def test_start_and_end_come_together_and_in_order(self):
        for bad in (
            {"scheduled_start": f"{DAY}T10:00:00{IST}"},
            {"scheduled_start": None, "scheduled_end": f"{DAY}T11:00:00{IST}"},
            block("11:00", "10:00"),
            block("10:00", "10:02"),           # under 5 minutes
            block("08:00", "21:00"),           # over 12 hours
            {"scheduled_start": "2026-12-21T10:00:00", "scheduled_end": "2026-12-21T11:00:00"},  # no offset
            {"scheduled_start": "tomorrow", "scheduled_end": "later"},
        ):
            with self.subTest(bad=bad):
                self.assertEqual(self.patch(bad).status_code, 422)
        self.assertIsNone(self.client.get(BASE + "/tasks").json()[0]["scheduled_start"])

    def test_a_client_cannot_set_the_calendar_event_id(self):
        self.assertEqual(self.patch({"calendar_event_id": "evt-1"}).status_code, 422)

    def test_another_account_cannot_schedule_my_task(self):
        other = self.sign_in("test2@nexora.test")
        self.assertEqual(self.patch(block(), client=other).status_code, 404)
        self.assertIsNone(self.client.get(BASE + "/tasks").json()[0]["scheduled_start"])

    def test_the_day_view_lists_scheduled_tasks_and_they_take_free_time(self):
        before = self.client.get(BASE + "/briefing/today", params={"local_date": DAY, "time_zone": "Asia/Kolkata"}).json()
        self.patch(block("10:00", "11:00"))
        day = self.client.get(BASE + "/briefing/today", params={"local_date": DAY, "time_zone": "Asia/Kolkata"}).json()
        self.assertEqual([t["title"] for t in day["scheduled"]], ["Write the report"])
        covers = [s for s in day["free_slots"]
                  if s["start_iso"] < f"{DAY}T11:00:00{IST}" and s["end_iso"] > f"{DAY}T10:00:00{IST}"]
        self.assertEqual(covers, [])  # no free slot overlaps the block
        self.assertGreater(len(before["free_slots"]), 0)
        other_day = self.client.get(BASE + "/briefing/today", params={"local_date": "2026-12-22", "time_zone": "Asia/Kolkata"}).json()
        self.assertEqual(other_day["scheduled"], [])

    def test_completed_tasks_leave_the_day_view(self):
        self.patch(block())
        self.patch({"completed": True})
        day = self.client.get(BASE + "/briefing/today", params={"local_date": DAY, "time_zone": "Asia/Kolkata"}).json()
        self.assertEqual(day["scheduled"], [])

    def test_scheduled_tasks_are_ordered_by_start(self):
        second = self.client.post(BASE + "/tasks", json={"title": "Call Meera"}).json()
        self.patch(block("15:00", "15:30"))
        self.patch(block("09:30", "10:00"), task_id=second["id"])
        day = self.client.get(BASE + "/briefing/today", params={"local_date": DAY, "time_zone": "Asia/Kolkata"}).json()
        self.assertEqual([t["title"] for t in day["scheduled"]], ["Call Meera", "Write the report"])


if __name__ == "__main__":
    unittest.main()
