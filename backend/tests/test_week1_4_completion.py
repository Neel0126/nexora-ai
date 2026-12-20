"""Week 1-4 items: audit events, labels, reject, changed dates, steps, workload, event preview and the day plan.

Every email here is synthetic. None comes from the held-out evaluation set.
"""

from datetime import date, datetime
import unittest
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.ai.classification import classify_category, classify_urgency
from app.ai.date_changes import find_date_changes, is_definite_change
from app.ai.events import extract_event
from app.ai.subtasks import keep_selected, suggest_subtasks
from app.core.dependencies import get_current_user
from app.integrations.google_calendar import CalendarReconnectRequired
from app.main import create_app
from app.schemas.briefing import CalendarEventSummary
from app.schemas.task import TaskCreate, TaskRead
from app.services.audit import AuditLog
from app.utils.capacity import find_conflicts, workload

IST = ZoneInfo("Asia/Kolkata")
API = "/api/v1"
ARRIVED = {"received_at": "2026-12-16T09:00:00+05:30", "time_zone": "Asia/Kolkata"}  # a Wednesday


def make_client(user="alice"):
    app = create_app()
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app), app


class LabelTests(unittest.TestCase):
    def test_each_category_and_the_uncertain_option(self):
        cases = {
            "career": "Confirm interview availability with the recruiter",
            "education": "Submit the assignment to your professor",
            "finance": "Pay the electricity bill invoice",
            "work": "Send the project slides to the client",
            "promotions": "Use the coupon for 40% off, the sale ends soon",
            "uncertain": "Water the plants",
        }
        for expected, text in cases.items():
            self.assertEqual(classify_category(text), expected, text)

    def test_a_tie_is_uncertain_rather_than_a_guess(self):
        self.assertEqual(classify_category("Pay the invoice before the project review"), "uncertain")

    def test_urgency_comes_from_the_date_or_plain_words(self):
        today = date(2026, 12, 16)
        self.assertEqual(classify_urgency("2026-12-15", today), "high")
        self.assertEqual(classify_urgency("2026-12-17", today), "high")
        self.assertEqual(classify_urgency("2026-12-20", today), "medium")
        self.assertEqual(classify_urgency("2027-01-20", today), "low")
        self.assertEqual(classify_urgency(None, today, "Reply ASAP"), "high")
        self.assertEqual(classify_urgency(None, today, "Reply when you can"), "uncertain")

    def test_review_labels_suggestions_and_the_labels_are_editable_on_the_task(self):
        client, _ = make_client()
        review = client.post(f"{API}/emails/review", json={
            "body": "Please send the project slides by Thursday.", **ARRIVED}).json()
        item = review["suggestions"][0]
        self.assertEqual((item["category"], item["urgency"]), ("work", "high"))
        task = client.post(f"{API}/tasks", json=item).json()
        self.assertEqual((task["category"], task["urgency"]), ("work", "high"))
        patched = client.patch(f"{API}/tasks/{task['id']}", json={"category": "uncertain", "urgency": "low"})
        self.assertEqual((patched.json()["category"], patched.json()["urgency"]), ("uncertain", "low"))
        self.assertEqual(client.patch(f"{API}/tasks/{task['id']}", json={"category": "hobbies"}).status_code, 422)
        self.assertEqual(client.patch(f"{API}/tasks/{task['id']}", json={"category": None}).status_code, 422)

    def test_a_manual_task_is_labelled_by_the_server_and_a_chosen_label_is_kept(self):
        client, _ = make_client()
        auto = client.post(f"{API}/tasks", json={"title": "Pay the tuition invoice"}).json()
        self.assertEqual(auto["category"], "finance")
        chosen = client.post(f"{API}/tasks", json={"title": "Pay the tuition invoice", "category": "education"}).json()
        self.assertEqual(chosen["category"], "education")


class DateChangeTests(unittest.TestCase):
    def saved_task(self, client):
        review = client.post(f"{API}/emails/review", json={
            "body": "Please send the slides by Friday.", "source_message_id": "m1", **ARRIVED}).json()
        return client.post(f"{API}/tasks", json=review["suggestions"][0]).json()

    def test_a_question_is_not_a_change_and_a_statement_is(self):
        self.assertFalse(is_definite_change("Could we do Thursday?"))
        self.assertFalse(is_definite_change("Maybe the deadline moves to Thursday."))
        self.assertFalse(is_definite_change("The slides could be due Thursday or Friday."))
        self.assertTrue(is_definite_change("The deadline for the slides has moved to Thursday."))

    def test_a_question_leaves_the_confirmed_friday_alone(self):
        client, _ = make_client()
        task = self.saved_task(client)
        self.assertEqual(task["due_date"], "2026-12-18")
        review = client.post(f"{API}/emails/review", json={
            "body": "Could we do Thursday for the slides?", "source_message_id": "m2", **ARRIVED}).json()
        self.assertEqual(review["date_changes"], [])
        self.assertEqual(client.get(f"{API}/tasks").json()[0]["due_date"], "2026-12-18")

    def test_a_definite_change_offers_one_update_with_both_sentences(self):
        client, _ = make_client()
        task = self.saved_task(client)
        review = client.post(f"{API}/emails/review", json={
            "body": "Update: the deadline for the slides has moved to Thursday.", "source_message_id": "m2",
            **ARRIVED}).json()
        self.assertEqual(len(review["date_changes"]), 1)
        change = review["date_changes"][0]
        self.assertEqual((change["task_id"], change["current_due_date"], change["proposed_due_date"]),
                         (task["id"], "2026-12-18", "2026-12-17"))
        self.assertEqual(change["task_source_sentence"], "Please send the slides by Friday.")
        self.assertIn("moved to Thursday", change["source_sentence"])
        # The task is untouched until the person accepts, and accepting is an ordinary update.
        self.assertEqual(client.get(f"{API}/tasks").json()[0]["due_date"], "2026-12-18")
        done = client.patch(f"{API}/tasks/{task['id']}", json={
            "deadline_text": change["proposed_deadline_text"], "due_date": change["proposed_due_date"]}).json()
        self.assertEqual(done["due_date"], "2026-12-17")

    def test_the_changed_sentence_is_not_also_offered_as_a_new_task(self):
        client, _ = make_client()
        self.saved_task(client)
        review = client.post(f"{API}/emails/review", json={
            "body": "Please send the slides by Thursday instead.", "source_message_id": "m3", **ARRIVED}).json()
        self.assertEqual(len(review["date_changes"]), 1)
        self.assertEqual(review["suggestions"], [])

    def test_no_clear_task_no_offer(self):
        client, _ = make_client()
        self.saved_task(client)
        review = client.post(f"{API}/emails/review", json={
            "body": "The cafeteria menu has moved to Thursday.", "source_message_id": "m4", **ARRIVED}).json()
        self.assertEqual(review["date_changes"], [])

    def test_same_date_and_completed_tasks_offer_nothing(self):
        client, _ = make_client()
        task = self.saved_task(client)
        body = {"body": "The deadline for the slides has moved to Friday.", "source_message_id": "m5", **ARRIVED}
        self.assertEqual(client.post(f"{API}/emails/review", json=body).json()["date_changes"], [])
        client.patch(f"{API}/tasks/{task['id']}", json={"completed": True})
        body["body"] = "The deadline for the slides has moved to Monday."
        self.assertEqual(client.post(f"{API}/emails/review", json=body).json()["date_changes"], [])

    def test_two_equally_likely_tasks_offer_nothing(self):
        tasks = [TaskRead(id=str(i), title="Send the slides", source_sentence=None, deadline_text="by Friday",
                          needs_deadline_review=False, completed=False, created_at=datetime.now(IST),
                          source_type="manual", source_message_id=None, suggestion_id=None) for i in range(2)]
        self.assertEqual(find_date_changes(["The slides deadline has moved to Thursday."], tasks, None, IST), [])


class RejectTests(unittest.TestCase):
    def setUp(self):
        self.client, self.app = make_client()
        self.body = {"body": "Please send the slides by Thursday. Please book the room by Friday.",
                     "source_message_id": "r1", **ARRIVED}

    def ref(self, item):
        return {key: item[key] for key in ("source_type", "source_message_id", "suggestion_id", "title")}

    def test_rejection_is_remembered_and_can_be_undone(self):
        review = self.client.post(f"{API}/emails/review", json=self.body).json()
        first, second = review["suggestions"]
        self.assertEqual(review["rejected_ids"], [])
        self.assertEqual(self.client.post(f"{API}/suggestions/reject", json=self.ref(first)).json(),
                         {"rejected": True, "task_id": None})
        again = self.client.post(f"{API}/emails/review", json=self.body).json()
        self.assertEqual(again["rejected_ids"], [first["suggestion_id"]])
        self.client.post(f"{API}/suggestions/unreject", json=self.ref(first))
        self.assertEqual(self.client.post(f"{API}/emails/review", json=self.body).json()["rejected_ids"], [])
        self.assertEqual(self.client.post(f"{API}/suggestions/reject", json={**self.ref(second), "extra": 1}).status_code, 422)

    def test_rejections_belong_to_one_person(self):
        first = self.client.post(f"{API}/emails/review", json=self.body).json()["suggestions"][0]
        self.client.post(f"{API}/suggestions/reject", json=self.ref(first))
        self.app.dependency_overrides[get_current_user] = lambda: "bob"
        self.assertEqual(self.client.post(f"{API}/emails/review", json=self.body).json()["rejected_ids"], [])

    def test_adding_a_rejected_suggestion_is_a_change_of_mind(self):
        first = self.client.post(f"{API}/emails/review", json=self.body).json()["suggestions"][0]
        self.client.post(f"{API}/suggestions/reject", json=self.ref(first))
        self.assertEqual(self.client.post(f"{API}/tasks", json=first).status_code, 201)
        self.assertEqual(self.client.post(f"{API}/emails/review", json=self.body).json()["rejected_ids"], [])


class AuditTests(unittest.TestCase):
    def test_unsafe_keys_and_values_never_get_in(self):
        log = AuditLog()
        log.record("u", "email_reviewed", body="Secret email text", token="abc", access_token="x", cookie="c",
                   source_sentence="Please send it", count=3, method="local-rules", fields=["password", "ssn"])
        log.record("u", "task_added", title="  Send\nthe slides  " + "x" * 200, count=True)
        first, second = reversed(log.list("u"))
        self.assertEqual(first["detail"], {"count": 3, "method": "local-rules"})
        self.assertEqual(list(second["detail"]), ["title"])
        self.assertLessEqual(len(second["detail"]["title"]), 80)
        self.assertNotIn("\n", second["detail"]["title"])
        with self.assertRaises(ValueError):
            log.record("u", "made_up_event")

    def test_reads_consent_and_disconnects_are_recorded_without_content(self):
        client, app = make_client()
        client.get(f"{API}/inbox/messages")
        client.get(f"{API}/inbox/messages/fx-001")
        client.post(f"{API}/emails/review", json={"body": "Please send the slides by Thursday.", **ARRIVED})
        client.post(f"{API}/activity/consent", json={"scope": "email_review", "granted": True})
        self.assertEqual(client.post(f"{API}/activity/consent", json={"scope": "other", "granted": True}).status_code, 422)
        events = client.get(f"{API}/activity").json()["events"]
        kinds = [e["kind"] for e in events]
        self.assertEqual(kinds, ["consent_changed", "email_reviewed", "message_read", "inbox_listed"])  # newest first
        text = repr(events)
        for private in ("slides", "Thursday", "Priya", "project review"):
            self.assertNotIn(private, text)
        self.assertEqual(events[2]["detail"]["message_id"], "fx-001")
        self.assertEqual(events[0]["detail"], {"scope": "email_review", "granted": True})

    def test_task_changes_name_the_fields_but_not_their_values(self):
        client, _ = make_client()
        task = client.post(f"{API}/tasks", json={"title": "Send the slides"}).json()
        client.patch(f"{API}/tasks/{task['id']}", json={"due_date": "2026-12-24"})
        client.delete(f"{API}/tasks/{task['id']}")
        events = client.get(f"{API}/activity").json()["events"]
        self.assertEqual([e["kind"] for e in events], ["task_deleted", "task_updated", "task_added"])
        self.assertEqual(events[1]["detail"]["fields"], ["due_date"])
        self.assertNotIn("2026-12-24", repr(events))

    def test_history_is_private_and_is_removed_with_the_data(self):
        client, app = make_client()
        client.post(f"{API}/tasks", json={"title": "Send the slides"})
        app.dependency_overrides[get_current_user] = lambda: "bob"
        self.assertEqual(client.get(f"{API}/activity").json()["events"], [])
        self.assertEqual(app.state.audit.delete_user("alice"), 1)
        self.assertEqual(app.state.audit.list("alice"), [])


class StepTests(unittest.TestCase):
    def test_steps_are_ordered_with_effort_and_dependencies(self):
        steps = suggest_subtasks("Send the slides")
        self.assertEqual([s.id for s in steps], ["s1", "s2", "s3", "s4"])
        self.assertEqual([s.depends_on for s in steps], [[], ["s1"], ["s2"], ["s3"]])
        self.assertTrue(all(s.effort_minutes >= 5 for s in steps))
        self.assertIn("the slides", steps[1].title)
        self.assertEqual([s.id for s in suggest_subtasks("Water the plants")], ["s1", "s2", "s3"])

    def test_dropping_a_step_rewires_what_waited_for_it(self):
        kept = keep_selected(suggest_subtasks("Send the slides"), ["s1", "s3", "s4"])
        self.assertEqual([(s.id, s.depends_on) for s in kept], [("s1", []), ("s3", ["s1"]), ("s4", ["s3"])])

    def test_preview_then_save_the_chosen_steps_and_progress_survives_a_resave(self):
        client, _ = make_client()
        task = client.post(f"{API}/tasks", json={"title": "Send the slides"}).json()
        path = f"{API}/tasks/{task['id']}"
        preview = client.post(f"{path}/subtasks/suggest").json()
        self.assertEqual(preview["total_minutes"], 60)
        self.assertEqual(client.get(path.rsplit("/", 1)[0]).json()[0]["subtasks"], [])  # preview saved nothing
        saved = client.put(f"{path}/subtasks", json={"selected": ["s1", "s2", "s4"]}).json()
        self.assertEqual([s["id"] for s in saved["subtasks"]], ["s1", "s2", "s4"])
        steps = saved["subtasks"]
        steps[0]["done"] = True
        self.assertTrue(client.patch(path, json={"subtasks": steps}).json()["subtasks"][0]["done"])
        again = client.put(f"{path}/subtasks", json={"selected": ["s1", "s2"]}).json()
        self.assertEqual([(s["id"], s["done"]) for s in again["subtasks"]], [("s1", True), ("s2", False)])
        self.assertEqual(client.put(f"{path}/subtasks", json={"selected": ["s9"]}).status_code, 422)
        self.assertEqual(client.put(f"{path}/subtasks", json={"selected": ["s1", "s1"]}).status_code, 422)
        self.assertEqual(client.post(f"{API}/tasks/nope/subtasks/suggest").status_code, 404)

    def test_a_bad_checklist_is_refused(self):
        client, _ = make_client()
        path = f"{API}/tasks/" + client.post(f"{API}/tasks", json={"title": "Send the slides"}).json()["id"]
        step = {"id": "a", "title": "One", "effort_minutes": 10, "depends_on": ["b"], "done": False}
        self.assertEqual(client.patch(path, json={"subtasks": [step]}).status_code, 422)  # waits for a later step
        self.assertEqual(client.patch(path, json={"subtasks": [{**step, "depends_on": [], "effort_minutes": 1}]}).status_code, 422)
        self.assertEqual(client.patch(path, json={"subtasks": []}).status_code, 200)


def task(title, minutes=None, **kw):
    return TaskRead(id=title, title=title, source_sentence=None, deadline_text=None, needs_deadline_review=False,
                    completed=False, created_at=datetime.now(IST), source_type="manual", source_message_id=None,
                    suggestion_id=None, **kw)


def event(title, start, end):
    return CalendarEventSummary(id=title, title=title, start_iso=f"2026-12-19T{start}:00+05:30",
                                end_iso=f"2026-12-19T{end}:00+05:30")


def block(title, start, end):
    return task(title, scheduled_start=f"2026-12-19T{start}:00+05:30", scheduled_end=f"2026-12-19T{end}:00+05:30")


class CapacityTests(unittest.TestCase):
    def test_three_hours_of_work_in_two_free_hours_is_one_hour_short(self):
        steps = [{"id": "s1", "title": "Do it", "effort_minutes": 180, "depends_on": [], "done": False}]
        result = workload([task("Big report", subtasks=steps)], free_minutes=120)
        self.assertEqual((result.work_minutes, result.free_minutes, result.shortfall_minutes, result.spare_minutes),
                         (180, 120, 60, 0))

    def test_spare_time_when_it_fits_and_finished_steps_cost_nothing(self):
        steps = [{"id": "s1", "title": "a", "effort_minutes": 30, "depends_on": [], "done": True},
                 {"id": "s2", "title": "b", "effort_minutes": 45, "depends_on": ["s1"], "done": False}]
        result = workload([task("Report", subtasks=steps), task("Reply")], free_minutes=120)
        self.assertEqual((result.work_minutes, result.shortfall_minutes, result.spare_minutes), (75, 0, 45))

    def test_a_time_block_sets_the_effort_and_nothing_means_the_default(self):
        self.assertEqual(workload([block("Write", "10:00", "11:30")], 0).work_minutes, 90)
        self.assertEqual(workload([task("Reply")], 0).work_minutes, 30)

    def test_overlaps_with_events_and_other_blocks_are_found_once(self):
        found = find_conflicts([block("Write", "10:00", "11:00"), block("Call prep", "10:30", "11:30")],
                               [event("Stand-up", "10:45", "11:15"), event("Lunch", "12:00", "13:00")])
        self.assertEqual([(c.task_title, c.other_title, c.overlap_minutes) for c in found],
                         [("Write", "Stand-up", 15), ("Write", "Call prep", 30), ("Call prep", "Stand-up", 30)])
        self.assertEqual(find_conflicts([block("A", "10:00", "11:00"), block("B", "11:00", "12:00")], []), [])


class EventPreviewTests(unittest.TestCase):
    BODY = ("Hello Alex,\nThe design review is on Friday, 15 January 2027, from 11 AM to noon IST.\n"
            "Location: Room 4B, Main Building\nAttendees: Sam Lee, Dana Ross and Priya Sharma\n"
            "Please confirm by Wednesday.")

    def test_participants_location_and_time(self):
        client, _ = make_client()
        review = client.post(f"{API}/emails/review", json={
            "body": self.BODY, "subject": "Design review", "sender": "Priya Sharma <priya@example.test>", **ARRIVED}).json()
        event = review["event"]
        self.assertEqual((event["title"], event["date"], event["start_time"], event["end_time"]),
                         ("Design review", "2027-01-15", "11:00", "12:00"))
        self.assertEqual(event["location"], "Room 4B, Main Building")
        self.assertEqual(event["participants"], ["Sam Lee", "Dana Ross", "Priya Sharma"])  # sender not listed twice
        self.assertIn("design review is on Friday", event["source_sentence"])

    def test_a_video_service_name_is_kept_but_never_its_link(self):
        sentences = ["The sync is on Monday at 3 pm on Zoom."]
        found = extract_event(sentences, "The sync is on Monday at 3 pm on Zoom.\nhttps://zoom.example/j/123456",
                              "Sync", None, datetime(2026, 12, 16, tzinfo=IST), IST)
        self.assertEqual((found.location, found.start_time, found.end_time), ("Zoom", "15:00", None))
        self.assertNotIn("http", found.model_dump_json())

    def test_no_time_means_no_preview(self):
        client, _ = make_client()
        review = client.post(f"{API}/emails/review", json={"body": "The meeting is on Friday.", **ARRIVED}).json()
        self.assertIsNone(review["event"])

    def test_the_sample_internship_email_describes_an_event(self):
        client, _ = make_client()
        message = client.get(f"{API}/inbox/messages/fx-005").json()
        review = client.post(f"{API}/emails/review", json={
            "body": message["body"], "sender": message["sender"], "subject": message["subject"]}).json()
        self.assertEqual((review["event"]["date"], review["event"]["start_time"], review["event"]["end_time"]),
                         ("2027-01-15", "11:00", "12:00"))
        self.assertEqual(review["event"]["participants"], ["Riya Kapoor"])


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.client, self.app = make_client()
        self.today = date.today().isoformat()

    def plan(self, consent=False):
        return self.client.post(f"{API}/briefing/plan?local_date={self.today}&time_zone=Asia/Kolkata",
                                json={"external_processing_consent": consent}).json()

    def add(self, title, **kw):
        return self.client.post(f"{API}/tasks", json={"title": title, **kw}).json()

    def test_completed_tasks_are_left_out_and_the_rest_is_planned(self):
        done = self.add("Finished chore", due_date=self.today)
        self.client.patch(f"{API}/tasks/{done['id']}", json={"completed": True})
        self.add("Late report", due_date="2020-01-01")
        self.add("Today report", due_date=self.today)
        plan = self.plan()
        titles = [e["title"] for e in plan["entries"]] + [u["title"] for u in plan["unplaced"]]
        self.assertNotIn("Finished chore", titles)
        self.assertIn("Late report", titles)
        self.assertEqual({i["title"] for i in plan["workload"]["items"]}, {"Late report", "Today report"})
        self.assertTrue(plan["generated_at"])
        self.assertEqual((plan["narrative_source"], plan["fallback_reason"]), ("template", "consent_required"))
        self.assertIn("2 tasks", plan["narrative"])

    def test_rejected_tasks_are_left_out(self):
        review = self.client.post(f"{API}/emails/review", json={
            "body": "Please send the slides today.", "source_message_id": "p1"}).json()
        item = review["suggestions"][0]
        saved = self.client.post(f"{API}/tasks", json={**item, "due_date": self.today}).json()
        self.assertEqual(len(self.plan()["workload"]["items"]), 1)
        ref = {k: item[k] for k in ("source_type", "source_message_id", "suggestion_id", "title")}
        self.assertEqual(self.client.post(f"{API}/suggestions/reject", json=ref).json()["task_id"], saved["id"])
        self.assertEqual(self.plan()["workload"]["items"], [])
        briefing = self.client.get(f"{API}/briefing/today?local_date={self.today}").json()
        self.assertEqual(briefing["due_today"], [])

    def test_work_that_does_not_fit_is_listed_not_hidden(self):
        steps = {"id": "s1", "title": "Write", "effort_minutes": 480, "depends_on": [], "done": False}
        big = self.add("Huge job", due_date=self.today)
        self.client.patch(f"{API}/tasks/{big['id']}", json={"subtasks": [steps]})
        plan = self.plan()
        self.assertEqual([u["title"] for u in plan["unplaced"]], ["Huge job"])
        self.assertIn("Needs 8 h", plan["unplaced"][0]["reason"])
        self.assertGreater(plan["workload"]["shortfall_minutes"], 0)
        self.assertEqual(plan["unplaced"][0]["source"]["task_id"], big["id"])

    def test_an_unreachable_calendar_is_a_warning_and_the_plan_still_works(self):
        from app.core.dependencies import get_calendar

        class Down:
            source = "google"

            def list_events_for_day(self, local_date, zone):
                raise CalendarReconnectRequired

        self.app.dependency_overrides[get_calendar] = lambda: Down()
        self.add("Today report", due_date=self.today)
        plan = self.plan()
        calendar = next(s for s in plan["sources"] if s["name"] == "calendar")
        self.assertEqual(calendar["status"], "reconnect_required")
        self.assertTrue(any("Reconnect" in w for w in plan["warnings"]))
        self.assertTrue(any("assumes no meetings" in w for w in plan["warnings"]))
        self.assertEqual(len(plan["workload"]["items"]), 1)

    def test_a_failed_gemini_narrative_falls_back_to_the_template(self):
        from app.ai.providers.gemini import GeminiError
        from app.core.dependencies import get_briefing_ai

        class Broken:
            def write_json(self, *args):
                raise GeminiError("down")

        self.app.dependency_overrides[get_briefing_ai] = lambda: Broken()
        self.add("Today report", due_date=self.today)
        plan = self.plan(consent=True)
        self.assertEqual((plan["narrative_source"], plan["fallback_reason"]), ("template", "provider_failed"))
        self.assertIn("1 task", plan["narrative"])
        kinds = [e["kind"] for e in self.client.get(f"{API}/activity").json()["events"]]
        self.assertIn("plan_generated", kinds)

    def test_source_links_say_where_each_line_came_from(self):
        review = self.client.post(f"{API}/emails/review", json={
            "body": "Please send the slides today.", "source_type": "email", "source_message_id": "fx-001"}).json()
        self.client.post(f"{API}/tasks", json={**review["suggestions"][0], "due_date": self.today})
        plan = self.plan()
        entry = (plan["entries"] + plan["unplaced"])[-1] if not plan["entries"] else next(
            e for e in plan["entries"] if e["kind"] == "suggested")
        self.assertEqual((entry["source"]["kind"], entry["source"]["message_id"]), ("task", "fx-001"))
        self.assertEqual(entry["source"]["label"], "Task from an email")


if __name__ == "__main__":
    unittest.main()
