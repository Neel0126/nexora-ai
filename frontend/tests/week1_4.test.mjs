import test from "node:test";
import assert from "node:assert/strict";
import {
  categoryLabel, currentDateLabel, describeActivity, eventWhen, minutesLabel, proposedDateLabel, stepReady, toggleStep,
  urgencyLabel, workloadLine,
} from "../src/services/insights.ts";
import { applyEdit, rejectedKeys, confirmationKey } from "../src/services/review.ts";
import { apiClient } from "../src/services/api.ts";

const item = { source_type: "email", source_message_id: "m1", suggestion_id: "s1", title: "Send the slides",
  source_sentence: "Please send the slides by Thursday.", deadline_text: "by Thursday", due_date: "2026-12-17",
  category: "work", urgency: "high" };

test("labels read plainly and unknown values mean not sure", () => {
  assert.equal(categoryLabel("finance"), "Finance");
  assert.equal(categoryLabel(undefined), "Not sure");
  assert.equal(urgencyLabel("high"), "Urgent");
  assert.equal(urgencyLabel("nonsense"), "Not sure");
});

test("an edit can change the labels and leaves them alone otherwise", () => {
  const edit = { title: "Send the slides", deadline: "by Thursday" };
  assert.equal(applyEdit(item, edit).category, "work");
  const changed = applyEdit(item, { ...edit, category: "uncertain", urgency: "low" });
  assert.deepEqual([changed.category, changed.urgency], ["uncertain", "low"]);
  assert.equal(confirmationKey(changed), confirmationKey(item));
});

test("rejections the server remembers come back as rejected", () => {
  const other = { ...item, suggestion_id: "s2" };
  assert.deepEqual(rejectedKeys([item, other], ["s2", "gone"]), [confirmationKey(other)]);
  assert.deepEqual(rejectedKeys([item], undefined), []);
});

test("workload says how far short, or how much is spare", () => {
  const items = [{ task_id: "a", title: "Report", minutes: 180 }];
  assert.equal(minutesLabel(60), "1 h");
  assert.equal(minutesLabel(90), "1 h 30 min");
  assert.equal(workloadLine({ work_minutes: 180, free_minutes: 120, shortfall_minutes: 60, spare_minutes: 0, basis: "calendar", items }),
    "3 h of work, 2 h free: 1 h short.");
  assert.equal(workloadLine({ work_minutes: 60, free_minutes: 120, shortfall_minutes: 0, spare_minutes: 60, basis: "calendar", items }),
    "1 h of work, 2 h free: 1 h spare.");
  assert.equal(workloadLine({ work_minutes: 0, free_minutes: 120, shortfall_minutes: 0, spare_minutes: 120, basis: "assumed", items: [] }),
    "Nothing is due or planned today.");
});

test("steps are ticked in order, and unticking one undoes what waited for it", () => {
  const steps = [
    { id: "s1", title: "a", effort_minutes: 10, depends_on: [], done: false },
    { id: "s2", title: "b", effort_minutes: 10, depends_on: ["s1"], done: false },
    { id: "s3", title: "c", effort_minutes: 10, depends_on: ["s2"], done: false },
  ];
  assert.equal(stepReady(steps[1], steps), false);
  assert.equal(toggleStep(steps, "s2"), steps);  // not ready yet, so nothing changes
  let next = toggleStep(toggleStep(toggleStep(steps, "s1"), "s2"), "s3");
  assert.deepEqual(next.map(s => s.done), [true, true, true]);
  next = toggleStep(next, "s1");
  assert.deepEqual(next.map(s => s.done), [false, false, false]);
});

test("the changed-date card names both dates, or the phrase when no date could be worked out", () => {
  const change = { suggestion_id: "c", task_id: "t", task_title: "Send the slides", current_deadline_text: "by Friday",
    current_due_date: "2026-12-18", task_source_sentence: "Please send the slides by Friday.",
    proposed_deadline_text: "Thursday", proposed_due_date: "2026-12-17", source_sentence: "The deadline has moved to Thursday." };
  assert.match(currentDateLabel(change), /Fri/);
  assert.match(proposedDateLabel(change), /Thu/);
  assert.equal(proposedDateLabel({ ...change, proposed_due_date: null }), "Thursday");
  assert.equal(currentDateLabel({ ...change, current_due_date: null, current_deadline_text: null }), "No date");
});

test("an event preview reads as day and time, or falls back to the wording", () => {
  const event = { title: "Review", date: "2027-01-15", start_time: "11:00", end_time: "12:00", time_text: "from 11 AM to noon",
    location: null, participants: [], source_sentence: "x" };
  assert.match(eventWhen(event), /Fri.*11:00–12:00/);
  assert.equal(eventWhen({ ...event, date: null, start_time: null, end_time: null }), "from 11 AM to noon");
});

test("the history describes events from safe facts only", () => {
  const at = new Date().toISOString();
  const line = (kind, detail) => describeActivity({ id: kind, at, kind, detail });
  assert.equal(line("consent_changed", { scope: "daily_summary", granted: true }), "Allowed Gemini for the daily summary.");
  assert.equal(line("consent_changed", { scope: "email_review", granted: false }), "Stopped allowing Gemini for email review.");
  assert.equal(line("email_reviewed", { suggestions: 2, method: "local-rules" }), "Reviewed an email: 2 suggestions, checked locally.");
  assert.equal(line("task_updated", { title: "Send slides", fields: ["due_date", "scheduled_start", "scheduled_end"] }),
    "Changed “Send slides”: due date, planned time.");
  assert.match(line("disconnected", { service: "gmail", outcome: "revoked" }), /Disconnected Gmail/);
  assert.equal(line("unknown_kind", {}), "Something changed.");
});

function capture(body = {}) {
  const calls = [];
  globalThis.fetch = async (url, init = {}) => {
    calls.push({ url, method: init.method ?? "GET", body: init.body ? JSON.parse(init.body) : undefined });
    return new Response(JSON.stringify(body), { status: 200 });
  };
  return calls;
}

test("rejecting sends the suggestion's identity and title, never the email sentence", async () => {
  const calls = capture({ rejected: true, task_id: null });
  await apiClient.rejectSuggestion(item);
  await apiClient.unrejectSuggestion(item);
  assert.deepEqual(calls.map(c => [c.method, c.url]), [["POST", "/api/v1/suggestions/reject"], ["POST", "/api/v1/suggestions/unreject"]]);
  assert.deepEqual(calls[0].body, { source_type: "email", source_message_id: "m1", suggestion_id: "s1", title: "Send the slides" });
  assert.ok(!JSON.stringify(calls[0].body).includes("Please send"));
});

test("steps, plan and history use their own routes, and the plan sends consent only when it is true", async () => {
  let calls = capture({ steps: [], total_minutes: 0 });
  await apiClient.suggestSteps("t 1");
  await apiClient.saveSteps("t1", ["s1", "s3"]);
  assert.deepEqual(calls.map(c => [c.method, c.url]), [["POST", "/api/v1/tasks/t%201/subtasks/suggest"], ["PUT", "/api/v1/tasks/t1/subtasks"]]);
  assert.deepEqual(calls[1].body, { selected: ["s1", "s3"] });
  calls = capture({});
  await apiClient.getDayPlan("2026-12-19", true);
  await apiClient.getDayPlan("2026-12-19", "yes");
  assert.equal(calls[0].method, "POST");
  assert.match(calls[0].url, /^\/api\/v1\/briefing\/plan\?local_date=2026-12-19/);
  assert.deepEqual([calls[0].body, calls[1].body], [{ external_processing_consent: true }, { external_processing_consent: false }]);
  calls = capture({ events: [] });
  await apiClient.getActivity();
  assert.equal(calls[0].url, "/api/v1/activity?limit=100");
});

test("recording consent never blocks the switch, even when the server is down", async () => {
  globalThis.fetch = async () => { throw new Error("offline"); };
  await assert.doesNotReject(apiClient.recordConsent("email_review", true));
});

test("reviews send the sender and subject only so an event preview can name people", async () => {
  const calls = capture({ summary: "", suggestions: [], method: "local-rules" });
  await apiClient.reviewEmail("Hi", new AbortController().signal, "m1", "email", { sender: "A <a@x.test>", subject: "Hello" });
  assert.equal(calls[0].body.sender, "A <a@x.test>");
  assert.equal(calls[0].body.subject, "Hello");
});
