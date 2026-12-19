import test from "node:test";
import assert from "node:assert/strict";
import { apiClient, onUnauthorized } from "../src/services/api.ts";

const json = (body, status = 200) => new Response(JSON.stringify(body), { status });
const user = { id: "dev:a@x.test", email: "a@x.test", name: "a" };

test("getSession returns the user, or null when signed out", async t => {
  t.mock.method(globalThis, "fetch", async () => json({ user }));
  assert.deepEqual(await apiClient.getSession(), user);
  t.mock.method(globalThis, "fetch", async () => json({ detail: "Authentication required" }, 401));
  assert.equal(await apiClient.getSession(), null);
});

test("a 401 from a protected route notifies the app and never leaks server text", async t => {
  t.mock.method(globalThis, "fetch", async () => json({ detail: "Authentication required" }, 401));
  let calls = 0;
  const off = onUnauthorized(() => calls++);
  await assert.rejects(apiClient.listTasks(), /Sign in again/);
  assert.equal(calls, 1);
  off();
  await assert.rejects(apiClient.listTasks(), /Sign in again/);
  assert.equal(calls, 1);
});

test("a failed session lookup is an error, not a silent sign-out", async t => {
  t.mock.method(globalThis, "fetch", async () => json({}, 500));
  await assert.rejects(apiClient.getSession(), /unavailable/);
});

test("dev login posts only the email and returns the user", async t => {
  let request;
  t.mock.method(globalThis, "fetch", async (url, init) => { request = { url, ...init }; return json({ user }); });
  assert.deepEqual(await apiClient.devLogin("a@x.test"), user);
  assert.equal(request.url, "/api/v1/auth/dev/login");
  assert.deepEqual(JSON.parse(request.body), { email: "a@x.test" });
});

test("sign-out calls the logout route", async t => {
  let request;
  t.mock.method(globalThis, "fetch", async (url, init) => { request = { url, ...init }; return new Response(null, { status: 204 }); });
  await apiClient.logout();
  assert.equal(request.url, "/api/v1/auth/logout");
  assert.equal(request.method, "POST");
});

test("inbox messages are requested by encoded id and reviewed as email", async t => {
  const urls = [];
  t.mock.method(globalThis, "fetch", async (url, init) => {
    urls.push([url, init?.body]);
    return url.includes("/inbox/") ? json({ id: "a/b", body: "x" }) :
      json({ summary: "s", suggestions: [], method: "local-rules" });
  });
  await apiClient.getInboxMessage("a/b");
  await apiClient.reviewEmail("Hi", new AbortController().signal, "fx-1", "email");
  assert.equal(urls[0][0], "/api/v1/inbox/messages/a%2Fb");
  const sent = JSON.parse(urls[1][1]);
  assert.deepEqual({ body: sent.body, id: sent.source_message_id, type: sent.source_type, consent: sent.external_processing_consent },
    { body: "Hi", id: "fx-1", type: "email", consent: false });
});

test("a 409 gmail_reconnect_required becomes a reconnect error, other 409s do not", async t => {
  const { GmailReconnectError } = await import("../src/services/api.ts");
  t.mock.method(globalThis, "fetch", async () => json({ detail: "gmail_reconnect_required" }, 409));
  await assert.rejects(apiClient.listInbox(), GmailReconnectError);
  t.mock.method(globalThis, "fetch", async () => json({ detail: "something else" }, 409));
  await assert.rejects(apiClient.listInbox(), err => !(err instanceof GmailReconnectError) && /unavailable/.test(err.message));
});

test("a Gmail outage shows a plain message and no server text", async t => {
  t.mock.method(globalThis, "fetch", async () => json({ detail: "gmail_unavailable token=abc" }, 502));
  await assert.rejects(apiClient.listInbox(), err => /Gmail is unavailable/.test(err.message) && !/token/.test(err.message));
});

test("Gmail status is read and disconnect is a POST with no body", async t => {
  let request;
  t.mock.method(globalThis, "fetch", async (url, init) => {
    request = { url, ...init };
    return json(url.endsWith("status") ? { available: true, connected: true, scope: "gmail.readonly" } : { connected: false, revoked: true });
  });
  assert.equal((await apiClient.getGmailStatus()).connected, true);
  assert.equal(request.url, "/api/v1/auth/gmail/status");
  assert.deepEqual(await apiClient.disconnectGmail(), { connected: false, revoked: true });
  assert.equal(request.url, "/api/v1/auth/gmail/disconnect");
  assert.equal(request.method, "POST");
  assert.equal(request.body, undefined);
});
