import test from "node:test";
import assert from "node:assert/strict";
import { daySeries } from "../js/views/overview.js";

const plan = { capacity_minutes_per_line_day: 100,
  line_day_load_minutes: { A: { 0: 50, 1: 100 }, B: { 0: 100 } },
  assignments: [{ day: 0, line: "A", qty: 10, changeover_from_prev_min: 5 }, { day: 0, line: "B", qty: 20, changeover_from_prev_min: 0 }, { day: 1, line: "A", qty: 7, changeover_from_prev_min: 10 }] };

test("daySeries recomputes per-day load, changeover, lots and quantity from the plan", () => {
  const s = daySeries(plan);
  assert.deepEqual(s.days, [0, 1]);
  assert.deepEqual(s.loadPct, [75, 100]);       // day 0: (50+100)/(2*100); day 1: 100/100
  assert.deepEqual(s.changeover, [5, 10]);
  assert.deepEqual(s.lots, [2, 1]);
  assert.deepEqual(s.qty, [30, 7]);
});
test("empty plan gives empty series, not invented zeros", () => {
  const s = daySeries({ capacity_minutes_per_line_day: 100, line_day_load_minutes: {}, assignments: [] });
  assert.deepEqual(s.days, []);
});
