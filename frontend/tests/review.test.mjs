import test from "node:test";
import assert from "node:assert/strict";
import { selection, saveSelected, confirmationKey } from "../src/services/review.ts";
import { apiClient } from "../src/services/api.ts";

const first = { source_sentence: "Please review and send it.", title: "Review", source_type: "paste",
  source_message_id: "message-1", suggestion_id: "a", deadline_text: null };
const second = { ...first, suggestion_id: "b", title: "Send it" };
const items = [first, second];

test("select independently within one sentence and across messages", () => {
  assert.deepEqual(selection(items, [], [confirmationKey(first)]).selected, [second]);
  assert.deepEqual(selection(items, [{...first, id: "1"}], []).available, [second]);
  const other = { ...first, source_message_id: "message-2", id: "2" };
  assert.deepEqual(selection(items, [other], []).selected, items);
});

test("a partial failure preserves successes and retries only the remainder", async () => {
  const calls = [], saved = [];
  async function persist(item) {
    calls.push(item.suggestion_id);
    if (calls.length === 2) throw new Error("offline");
    return { ...item, id: item.suggestion_id };
  }
  await assert.rejects(saveSelected(items, persist, t => saved.push(t)), /offline/);
  assert.equal(saved.length, 1);
  await saveSelected(selection(items, saved, []).selected, persist, t => saved.push(t));
  assert.deepEqual(calls, ["a", "b", "b"]);
  assert.deepEqual(selection(items, saved, []).selected, []);
});

test("a mismatched confirmation is never marked saved", async () => {
  await assert.rejects(saveSelected([first], async () => ({...second, id: "1"}), assert.fail), /Unconfirmed/);
});

test("review forwards cancellation and paste identity without sending a user id", async t => {
  const controller = new AbortController();
  let request;
  t.mock.method(globalThis, "fetch", async (url, init) => {
    request = { url, ...init };
    return new Promise((_, reject) => init.signal.addEventListener("abort", () => reject(new Error())));
  });
  const pending = apiClient.reviewEmail("example", controller.signal, "message-1");
  controller.abort();
  await assert.rejects(pending);
  assert.equal(request.signal.aborted, true);
  assert.equal(request.url, "/api/v1/emails/review");
  const sent = JSON.parse(request.body);
  assert.equal(sent.body, "example");
  assert.equal(sent.source_message_id, "message-1");
  assert.equal(sent.external_processing_consent, false);  // never on unless the user chose it in Settings
  assert.equal("user_id" in sent, false);
});

test("invalid responses and private server errors are never displayed verbatim", async t => {
  const stub = t.mock.method(globalThis, "fetch", async () => Response.json({ suggestions: [{}] }));
  const signal = new AbortController().signal;
  await assert.rejects(apiClient.reviewEmail("demo", signal), /Unexpected review/);
  stub.mock.mockImplementation(async () => new Response("private example", {status: 500}));
  await assert.rejects(apiClient.reviewEmail("demo", signal), /local API is unavailable/);
});

test("informational emails retain the empty suggestions array", async t => {
  const result = { summary: "Office update", suggestions: [], method: "local-rules" };
  t.mock.method(globalThis, "fetch", async () => Response.json(result));
  assert.deepEqual(await apiClient.reviewEmail("Office update", new AbortController().signal), result);
});

test("an edited suggestion keeps its confirmation key and clears an emptied deadline", async () => {
  const { applyEdit, confirmationKey } = await import("../src/services/review.ts");
  const item = { source_type: "email", source_message_id: "m1", suggestion_id: "s1", title: "Send slides",
    source_sentence: "Please send slides by Thursday.", deadline_text: "by Thursday" };
  assert.equal(applyEdit(item, undefined), item);
  const edited = applyEdit(item, { title: "  Send the slides  ", deadline: "  " });
  assert.equal(edited.title, "Send the slides");
  assert.equal(edited.deadline_text, null);
  assert.equal(edited.source_sentence, item.source_sentence);
  assert.equal(confirmationKey(edited), confirmationKey(item));
});

test("edit validation blocks empty and oversized values", async () => {
  const { editProblem } = await import("../src/services/review.ts");
  assert.equal(editProblem({ title: "Send slides", deadline: "" }), null);
  assert.match(editProblem({ title: "   ", deadline: "" }), /title/);
  assert.match(editProblem({ title: "x".repeat(301), deadline: "" }), /too long/);
  assert.match(editProblem({ title: "ok", deadline: "y".repeat(121) }), /too long/);
});

test("after a failed save the retry sends the edited data and saved tasks are not sent again", async () => {
  const { applyEdit, saveSelected } = await import("../src/services/review.ts");
  const make = id => ({ source_type: "email", source_message_id: "m1", suggestion_id: id, title: id,
    source_sentence: "s", deadline_text: null });
  const edits = { [JSON.stringify(["email", "m1", "b"])]: { title: "B edited", deadline: "Friday" } };
  const key = item => JSON.stringify([item.source_type, item.source_message_id, item.suggestion_id]);
  const sent = [];
  let fail = true;
  const save = async item => {
    sent.push(item.title + "|" + item.deadline_text);
    if (item.suggestion_id === "b" && fail) throw new Error("down");
    return { ...item, id: "t-" + item.suggestion_id };
  };
  const saved = [];
  const items = [make("a"), make("b")].map(item => applyEdit(item, edits[key(item)]));
  await assert.rejects(saveSelected(items, save, task => saved.push(task)), /down/);
  assert.deepEqual(sent, ["a|null", "B edited|Friday"]);
  fail = false;
  const remaining = items.filter(item => !saved.some(task => key(task) === key(item)));
  await saveSelected(remaining, save, task => saved.push(task));
  assert.deepEqual(sent.slice(2), ["B edited|Friday"]);
  assert.equal(saved.length, 2);
});
