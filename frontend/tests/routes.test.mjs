import test from "node:test";
import assert from "node:assert/strict";
import { APP_ROUTES, hashForRoute, hashForView, routeFromHash, viewFromHash } from "../src/routes/index.ts";

test("every page has its own address and opens again from it", () => {
  const hashes = APP_ROUTES.map(route => hashForRoute(route.id));
  assert.equal(new Set(hashes).size, APP_ROUTES.length);
  for (const route of APP_ROUTES) assert.equal(routeFromHash(hashForRoute(route.id)), route.id);
  assert.equal(hashForRoute("month"), "#calendar");
});

test("an empty, unknown or odd-cased address opens the Daily briefing or the page it names", () => {
  assert.equal(routeFromHash(""), "schedule");
  assert.equal(routeFromHash("#nonsense"), "schedule");
  assert.equal(routeFromHash("#CALENDAR"), "month");
});

test("My tasks is part of the Calendar page now, and its old address still works", () => {
  assert.deepEqual(APP_ROUTES.map(r => r.label), ["Daily briefing", "Inbox", "Calendar", "Settings"]);
  assert.equal(routeFromHash("#tasks"), "month");
  assert.equal(viewFromHash("#tasks"), "list");
  assert.equal(viewFromHash("#calendar"), "month");
  assert.equal(viewFromHash(""), "month");
  assert.equal(hashForView("list"), "#tasks");
  assert.equal(hashForView("month"), "#calendar");
  assert.equal(routeFromHash(hashForView("list")), "month");
});
