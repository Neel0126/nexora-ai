import test from "node:test";
import assert from "node:assert/strict";
import { applyEdit, editProblem } from "../src/services/review.ts";
import { apiClient } from "../src/services/api.ts";
import { getExternalAiConsent, setExternalAiConsent } from "../src/services/preferences.ts";
import { formatDueDate } from "../src/services/dates.ts";

const item = { title: "Send notes", source_sentence: "Send notes by tomorrow.", source_type: "email",
  source_message_id: "m1", suggestion_id: "s1", deadline_text: "by tomorrow", due_date: "2026-12-19" };

test("an unedited suggestion keeps its suggested date, and an edit can change or clear it", () => {
  assert.equal(applyEdit(item, undefined).due_date, "2026-12-19");
  assert.equal(applyEdit(item, { title: "Send notes", deadline: "by tomorrow" }).due_date, "2026-12-19");
  assert.equal(applyEdit(item, { title: "Send notes", deadline: "by tomorrow", due: "2026-12-25" }).due_date, "2026-12-25");
  assert.equal(applyEdit(item, { title: "Send notes", deadline: "", due: "" }).due_date, null);
});

test("a malformed date is refused before saving", () => {
  assert.match(editProblem({ title: "x", deadline: "", due: "25/12/2026" }), /valid due date/);
  assert.equal(editProblem({ title: "x", deadline: "", due: "2026-12-25" }), null);
});

test("dates are formatted as calendar days with no time zone shift", () => {
  assert.match(formatDueDate("2026-12-19"), /19/);
  assert.match(formatDueDate("2026-01-01"), /1/);
});

test("a review request carries the arrival time, the zone and an explicit consent flag", async () => {
  let sent;
  globalThis.fetch = async (_url, init) => { sent = JSON.parse(init.body); return new Response(JSON.stringify({
    summary: "", suggestions: [], method: "local-rules", fallback_reason: null }), { status: 200 }); };
  await apiClient.reviewEmail("Hi", new AbortController().signal, "m1", "email", { receivedAt: "2026-12-18T22:30:00+05:30" });
  assert.equal(sent.received_at, "2026-12-18T22:30:00+05:30");
  assert.equal(sent.external_processing_consent, false);  // off unless the user turned it on
  assert.ok(sent.time_zone);
  await apiClient.reviewEmail("Hi", new AbortController().signal, undefined, undefined, { externalConsent: true });
  assert.equal(sent.external_processing_consent, true);
});

test("a delete returns nothing to parse and a failed delete throws", async () => {
  globalThis.fetch = async () => new Response(null, { status: 204 });
  assert.equal(await apiClient.deleteTask("t/1"), undefined);
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: "Task not found" }), { status: 404 });
  await assert.rejects(apiClient.deleteTask("t1"));
});

test("AI consent is off by default, per account, and can be withdrawn", () => {
  const store = new Map();
  globalThis.localStorage = { getItem: k => store.get(k) ?? null, setItem: (k, v) => store.set(k, v), removeItem: k => store.delete(k) };
  assert.equal(getExternalAiConsent("a"), false);
  assert.equal(getExternalAiConsent(undefined), false);
  setExternalAiConsent("a", true);
  assert.equal(getExternalAiConsent("a"), true);
  assert.equal(getExternalAiConsent("b"), false);
  setExternalAiConsent("a", false);
  assert.equal(getExternalAiConsent("a"), false);
});
