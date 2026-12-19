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

import { eventsByDay, gridRange } from "../src/services/month.ts";

test("events are grouped by day, all-day first, and a multi-day event fills each of its days", () => {
  const at = (d, h) => new Date(2026, 11, d, h, 0).toISOString();
  const map = eventsByDay([
    { id: "a", title: "Late", is_all_day: false, start_iso: at(21, 15), end_iso: at(21, 16) },
    { id: "b", title: "Early", is_all_day: false, start_iso: at(21, 9), end_iso: at(21, 10) },
    { id: "c", title: "Trip", is_all_day: true, start_iso: "2026-12-20", end_iso: "2026-12-23" },
  ]);
  assert.deepEqual(map.get("2026-12-21").map(e => e.id), ["c", "b", "a"]);
  assert.deepEqual([...map.keys()].sort(), ["2026-12-20", "2026-12-21", "2026-12-22"]); // the end date is exclusive
});

test("a broken event is skipped and a huge one is capped", () => {
  const map = eventsByDay([
    { id: "x", title: "Bad", is_all_day: false, start_iso: "garbage", end_iso: "garbage" },
    { id: "y", title: "Bad day", is_all_day: true, start_iso: "nope", end_iso: "nope" },
    { id: "z", title: "Forever", is_all_day: true, start_iso: "2026-01-01", end_iso: "2030-01-01" },
  ]);
  assert.equal(map.has("garbage"), false);
  assert.equal(map.size, 42);
});

test("the range is the first and last day the grid shows", () => {
  assert.deepEqual(gridRange([{ date: "2026-11-30" }, { date: "2026-12-01" }, { date: "2027-01-03" }]), { first: "2026-11-30", last: "2027-01-03" });
});

import { monthCounts } from "../src/services/month.ts";

test("the month count adds Google events only while they are shown", () => {
  const cells = [
    { date: "2026-11-30", day: 30, inMonth: false }, { date: "2026-12-01", day: 1, inMonth: true },
    { date: "2026-12-02", day: 2, inMonth: true },
  ];
  const tasks = new Map([["2026-11-30", [{ id: "out" }]], ["2026-12-01", [{ id: "a" }, { id: "b" }]]]);
  const trip = { id: "trip" };
  const events = new Map([["2026-11-30", [{ id: "out-e" }]], ["2026-12-01", [trip, { id: "e1" }]], ["2026-12-02", [trip]]]);
  assert.deepEqual(monthCounts(cells, tasks, events, true), { tasks: 2, events: 2, total: 4 }); // days outside the month and repeats of one event are not counted
  assert.deepEqual(monthCounts(cells, tasks, events, false), { tasks: 2, events: 0, total: 2 });
});
