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
  assert.deepEqual(JSON.parse(request.body), { body: "example", source_message_id: "message-1" });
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
