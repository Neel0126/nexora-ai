import test from "node:test";
import assert from "node:assert/strict";
import { APP_ROUTES, hashForRoute, routeFromHash } from "../src/routes/index.ts";

test("every page has its own address and opens again from it", () => {
  const hashes = APP_ROUTES.map(route => hashForRoute(route.id));
  assert.equal(new Set(hashes).size, APP_ROUTES.length);
  for (const route of APP_ROUTES) assert.equal(routeFromHash(hashForRoute(route.id)), route.id);
  assert.equal(hashForRoute("month"), "#calendar");
});

test("an empty, unknown or odd-cased address opens the Inbox or the page it names", () => {
  assert.equal(routeFromHash(""), "review");
  assert.equal(routeFromHash("#nonsense"), "review");
  assert.equal(routeFromHash("#CALENDAR"), "month");
});
