import test from "node:test";
import assert from "node:assert/strict";
import { monthGrid, shiftMonth, taskDay, tasksByDay, undated } from "../src/services/month.ts";

const task = (id, extra = {}) => ({ id, title: id, completed: false, ...extra });

test("the grid is whole Monday-first weeks that cover the month", () => {
  const grid = monthGrid(2026, 11); // December 2026 starts on a Tuesday
  assert.equal(grid.length % 7, 0);
  assert.equal(grid[0].date, "2026-11-30");
  assert.equal(grid[0].inMonth, false);
  assert.equal(grid[1].date, "2026-12-01");
  assert.equal(grid.filter(c => c.inMonth).length, 31);
  assert.equal(grid.at(-1).date, "2027-01-03");
  assert.equal(monthGrid(2027, 1).length, 28); // February 2027 starts on a Monday, so it is four weeks
});

test("a task sits on its planned day, otherwise its due date", () => {
  const start = new Date(2026, 11, 21, 10, 0).toISOString();
  assert.equal(taskDay({ scheduled_start: start, due_date: "2026-12-30" }), "2026-12-21");
  assert.equal(taskDay({ due_date: "2026-12-30" }), "2026-12-30");
  assert.equal(taskDay({ due_date: null }), null);
  assert.equal(taskDay({ due_date: "soon" }), null);
});

test("each day lists planned tasks first, in time order", () => {
  const at = h => new Date(2026, 11, 21, h, 0).toISOString();
  const map = tasksByDay([
    task("due", { due_date: "2026-12-21" }),
    task("late", { scheduled_start: at(15) }),
    task("early", { scheduled_start: at(9) }),
    task("none"),
  ]);
  assert.deepEqual(map.get("2026-12-21").map(t => t.id), ["early", "late", "due"]);
  assert.equal(map.size, 1);
});

test("open tasks with no day are listed apart", () => {
  const list = [task("a", { due_date: "2026-12-01" }), task("b"), task("c", { completed: true })];
  assert.deepEqual(undated(list).map(t => t.id), ["b"]);
});

test("moving between months wraps the year", () => {
  assert.deepEqual(shiftMonth(2026, 11, 1), { year: 2027, month: 0 });
  assert.deepEqual(shiftMonth(2026, 0, -1), { year: 2025, month: 11 });
});
