import test from "node:test";
import assert from "node:assert/strict";
import { calendarNotice, eventTimeLabel, groupTasks, localDateString, slotLabel, summaryLines } from "../src/services/schedule.ts";
import { apiClient } from "../src/services/api.ts";
import { AUTH_ERRORS } from "../src/services/authMessages.ts";

test("the local day is the user's own day, not the UTC day", () => {
  assert.equal(localDateString(new Date(2026, 11, 19, 0, 5)), "2026-12-19");
  assert.equal(localDateString(new Date(2026, 0, 5, 23, 59)), "2026-01-05");
});

test("all-day and timed events are labelled", () => {
  assert.equal(eventTimeLabel({ id: "1", title: "x", is_all_day: true, start_iso: "2026-12-19", end_iso: "2026-12-20" }), "All day");
  const label = eventTimeLabel({ id: "2", title: "x", is_all_day: false, start_iso: new Date(2026, 11, 19, 10, 0).toISOString(), end_iso: new Date(2026, 11, 19, 10, 30).toISOString() });
  assert.equal(label, "10:00–10:30");
  assert.match(eventTimeLabel({ id: "3", title: "x", is_all_day: false, start_iso: "garbage", end_iso: "garbage" }), /\?/);
});

test("free slots show their length", () => {
  const at = (h, m) => new Date(2026, 11, 19, h, m).toISOString();
  assert.equal(slotLabel({ start_iso: at(10, 30), end_iso: at(14, 0), minutes: 210 }), "10:30–14:00 · 3 h 30 min");
  assert.equal(slotLabel({ start_iso: at(9, 0), end_iso: at(10, 0), minutes: 60 }), "09:00–10:00 · 1 h");
  assert.equal(slotLabel({ start_iso: at(9, 0), end_iso: at(9, 30), minutes: 30 }), "09:00–09:30 · 30 min");
});

test("each calendar state says what is true and never implies a sync that did not happen", () => {
  assert.equal(calendarNotice("connected"), null);
  assert.match(calendarNotice("sample").text, /samples/);
  assert.equal(calendarNotice("reconnect_required").action, "reconnect");
  assert.match(calendarNotice("unavailable").text, /tasks are shown without it/);
  assert.equal(calendarNotice("not_connected").action, "connect");
  assert.equal(calendarNotice(undefined), null);
});

test("a task appears in only one Today group", () => {
  const t = id => ({ id, title: id });
  const groups = groupTasks({ overdue: [t("a")], due_today: [t("a"), t("b")], needs_date: [t("b"), t("c")] });
  assert.deepEqual([groups.overdue, groups.dueToday, groups.needsDate].map(g => g.map(x => x.id)), [["a"], ["b"], ["c"]]);
  assert.deepEqual(groupTasks({}), { overdue: [], dueToday: [], needsDate: [] });
});

test("the Today request carries the user's time zone and Calendar can be disconnected", async () => {
  const urls = [];
  globalThis.fetch = async (url, init) => { urls.push([url, init?.method ?? "GET"]); return new Response(JSON.stringify({
    local_date: "2026-12-19", headline: "", events: [], tasks: [], warnings: [], connected: false, revoked: true }), { status: 200 }); };
  await apiClient.getTodayBriefing("2026-12-19");
  assert.match(urls[0][0], /^\/api\/v1\/briefing\/today\?local_date=2026-12-19&time_zone=/);
  await apiClient.disconnectCalendar();
  assert.deepEqual(urls[1], ["/api/v1/auth/calendar/disconnect", "POST"]);
  await apiClient.getCalendarStatus();
  assert.equal(urls[2][0], "/api/v1/auth/calendar/status");
});

test("every Calendar sign-in problem has a plain message", () => {
  for (const code of ["calendar_not_configured", "calendar_wrong_account", "calendar_scope_missing", "calendar_no_refresh"]) {
    assert.ok(AUTH_ERRORS[code], code);
  }
});

test("the briefing shows the server's summary lines and falls back to the headline", () => {
  assert.deepEqual(summaryLines({ headline: "h", summary: { lines: ["a", " ", "b"] } }), ["a", "b"]);
  assert.deepEqual(summaryLines({ headline: "3 open tasks" }), ["3 open tasks"]);
  assert.deepEqual(summaryLines({ headline: "x", summary: { lines: [] } }), ["x"]);
  assert.deepEqual(summaryLines({ headline: "" }), []);
});

test("a database outage and a Calendar outage are explained in plain words", async () => {
  const reply = (status, detail) => async () => new Response(JSON.stringify({ detail }), { status });
  globalThis.fetch = reply(503, "storage_unavailable");
  await assert.rejects(apiClient.listTasks(), /could not be saved or loaded.*Nothing was lost/);
  globalThis.fetch = reply(502, "calendar_unavailable");
  await assert.rejects(apiClient.listTasks(), /Calendar is unavailable/);
  globalThis.fetch = reply(502, "gmail_unavailable");
  await assert.rejects(apiClient.listTasks(), /Gmail is unavailable/);
  globalThis.fetch = reply(503, "Email review unavailable");
  await assert.rejects(apiClient.listTasks(), /local API is unavailable/);
});

test("a rate limit is explained in plain words", async () => {
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: "rate_limited" }), { status: 429 });
  await assert.rejects(apiClient.listTasks(), /Too many requests/);
});

test("inbox rows show a readable sender and a short time", async () => {
  const { senderName, formatReceived } = await import("../src/services/dates.ts");
  assert.equal(senderName('"Priya Shah" <priya@example.test>'), "Priya Shah");
  assert.equal(senderName("priya@example.test"), "priya@example.test");
  const now = new Date("2026-12-19T15:00:00");
  assert.match(formatReceived("2026-12-19T09:30:00", now), /9:30|09:30/);
  assert.equal(formatReceived("2026-12-18T09:30:00", now), "18 Dec");
  assert.equal(formatReceived("2025-03-02T09:30:00", now), "2 Mar 2025");
  assert.equal(formatReceived("not a date", now), "");
});

test("a task's source sentence is found in the email so it can be highlighted", async () => {
  const { locateSentence, segmentBody } = await import("../src/services/highlight.ts");
  const body = "Hello Alex,\nThe project review is Friday.\nPlease send the slides\nby Thursday.\nThanks";
  const exact = "Please send the slides";
  assert.deepEqual(segmentBody(body, exact).map(p => [p.text, p.mark]), [
    ["Hello Alex,\nThe project review is Friday.\n", false], ["Please send the slides", true], ["\nby Thursday.\nThanks", false]]);
  // The sentence was joined onto one line, while the message wraps it.
  const wrapped = "Please send the slides by Thursday.";
  const range = locateSentence(body, wrapped);
  assert.equal(body.slice(range[0], range[1]), "Please send the slides\nby Thursday.");
  assert.equal(locateSentence(body, "Not in the email."), null);
  assert.deepEqual(segmentBody(body, null), [{ text: body, mark: false }]);
  assert.deepEqual(segmentBody(body, "Not in the email."), [{ text: body, mark: false }]);
  // Characters that matter in patterns are matched as plain text.
  assert.ok(locateSentence("Pay (Rs. 5,000) today?", "Pay (Rs. 5,000) today?"));
  assert.ok(locateSentence("Pay  (Rs. 5,000)\ntoday?", "Pay (Rs. 5,000) today?"));
});
