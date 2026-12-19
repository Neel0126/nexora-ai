import test from "node:test";
import assert from "node:assert/strict";
import { blockFromSlot, blockLabel, inputsFromIso, isScheduled, offsetIso, scheduleProblem } from "../src/services/scheduling.ts";

test("a day and time become an ISO time with the person's own offset", () => {
  const iso = offsetIso("2026-12-21", "10:00");
  assert.match(iso, /^2026-12-21T10:00:00[+-]\d{2}:\d{2}$/);
  assert.equal(new Date(iso).getHours(), 10);
  assert.equal(offsetIso("2026-12-21", "25:00"), null);
  assert.equal(offsetIso("", "10:00"), null);
  assert.equal(offsetIso("2026-12-21", "10"), null);
});

test("a saved time reads back into the date and time boxes", () => {
  const iso = offsetIso("2026-12-21", "14:45");
  assert.deepEqual(inputsFromIso(iso), { date: "2026-12-21", time: "14:45" });
  assert.equal(inputsFromIso(null), null);
  assert.equal(inputsFromIso("garbage"), null);
});

test("a block must have real times, in order, between 5 minutes and 12 hours", () => {
  assert.equal(scheduleProblem("2026-12-21", "10:00", "11:00"), null);
  assert.match(scheduleProblem("", "10:00", "11:00"), /Pick/);
  assert.match(scheduleProblem("2026-12-21", "", "11:00"), /Pick/);
  assert.match(scheduleProblem("2026-12-21", "11:00", "10:00"), /after the start/);
  assert.match(scheduleProblem("2026-12-21", "10:00", "10:00"), /after the start/);
  assert.match(scheduleProblem("2026-12-21", "10:00", "10:03"), /5 minutes/);
  assert.match(scheduleProblem("2026-12-21", "06:00", "19:00"), /12 hours/);
});

test("a free gap becomes an hour block, or the whole gap when it is shorter", () => {
  const at = (h, m) => new Date(2026, 11, 21, h, m).toISOString();
  assert.deepEqual(blockFromSlot({ start_iso: at(10, 0), end_iso: at(14, 0) }), { date: "2026-12-21", start: "10:00", end: "11:00" });
  assert.deepEqual(blockFromSlot({ start_iso: at(16, 30), end_iso: at(17, 0) }), { date: "2026-12-21", start: "16:30", end: "17:00" });
  assert.equal(blockFromSlot({ start_iso: "x", end_iso: "y" }), null);
});

test("a block is labelled with its day, or Today", () => {
  const start = offsetIso("2026-12-21", "10:00"), end = offsetIso("2026-12-21", "11:30");
  assert.match(blockLabel(start, end, new Date(2026, 11, 19)), /^Mon, 21 Dec, 10:00–11:30$|^Mon 21 Dec, 10:00–11:30$|21 Dec.*10:00–11:30/);
  assert.equal(blockLabel(start, end, new Date(2026, 11, 21, 8, 0)), "Today, 10:00–11:30");
  assert.equal(blockLabel("x", "y"), "");
});

test("only a task with both ends is scheduled", () => {
  assert.equal(isScheduled({ scheduled_start: "a", scheduled_end: "b" }), true);
  assert.equal(isScheduled({ scheduled_start: "a", scheduled_end: null }), false);
  assert.equal(isScheduled({}), false);
});
