import test from "node:test";
import assert from "node:assert/strict";
import { sortTasks } from "../src/services/taskOrder.ts";

const t = (id, extra = {}) => ({ id, completed: false, due_date: null, created_at: "2026-12-01T10:00:00Z", ...extra });

test("open tasks come first by due date, then undated, then done tasks", () => {
  const sorted = sortTasks([
    t("done", { completed: true, due_date: "2026-12-01" }),
    t("none"),
    t("late", { due_date: "2026-12-28" }),
    t("soon", { due_date: "2026-12-23" }),
  ]);
  assert.deepEqual(sorted.map(x => x.id), ["soon", "late", "none", "done"]);
});

test("ties keep the order the tasks were added, and the input is not changed", () => {
  const list = [t("b", { created_at: "2026-12-02T00:00:00Z" }), t("a", { created_at: "2026-12-01T00:00:00Z" })];
  assert.deepEqual(sortTasks(list).map(x => x.id), ["a", "b"]);
  assert.deepEqual(list.map(x => x.id), ["b", "a"]);
});
