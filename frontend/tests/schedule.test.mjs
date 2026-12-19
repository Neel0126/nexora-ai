import test from "node:test";
import assert from "node:assert/strict";

import { dayTimeline } from "../src/services/schedule.ts";

test("the day timeline mixes Google events and planned tasks in time order, all-day first", () => {
  const events = [
    { id: "e2", title: "Design review", is_all_day: false, start_iso: "2026-12-19T14:00:00", end_iso: "2026-12-19T15:30:00" },
    { id: "h", title: "Holiday", is_all_day: true, start_iso: "2026-12-19", end_iso: "2026-12-20" },
    { id: "e1", title: "Stand-up", is_all_day: false, start_iso: "2026-12-19T10:00:00", end_iso: "2026-12-19T10:30:00" },
    { id: "g9", title: "Demo (copy in Google)", is_all_day: false, start_iso: "2026-12-19T12:00:00", end_iso: "2026-12-19T13:00:00" },
  ];
  const scheduled = [
    { id: "t1", title: "Prepare the demo", completed: false, scheduled_start: "2026-12-19T12:00:00", scheduled_end: "2026-12-19T13:00:00", calendar_event_id: "g9" },
    { id: "t2", title: "Write notes", completed: false, scheduled_start: "2026-12-19T16:00:00", scheduled_end: "2026-12-19T17:00:00", calendar_event_id: null },
  ];
  const items = dayTimeline({ events, scheduled });
  assert.deepEqual(items.map(i => i.title), ["Holiday", "Stand-up", "Prepare the demo", "Design review", "Write notes"]);
  assert.deepEqual(items.map(i => i.kind), ["event", "event", "task", "event", "task"]);
  assert.equal(items[0].label, "All day");
  assert.equal(items[1].label, "10:00–10:30");
  assert.equal(items[2].onCalendar, true); // shown once: the Google copy of a task is not listed again
  assert.deepEqual(dayTimeline({ events: [], scheduled: undefined }), []);
});
