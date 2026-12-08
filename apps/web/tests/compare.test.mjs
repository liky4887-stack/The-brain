import test from "node:test"; import assert from "node:assert/strict";
import { versionCompare, adherence } from "../js/derive.js";

const v = (over = {}) => ({ n: 1, at: "t", days: 6, cap_min: 480, horizon_start: "2026-12-08",
  lots: 10, setups: 4, changeover_minutes: 30, backlog_units_end: 0, findings: 0, ...over });

test("versionCompare subtracts returned numbers and flags differing settings", () => {
  const c = versionCompare(v(), v({ n: 2, cap_min: 450, setups: 6, backlog_units_end: 120 }));
  assert.deepEqual(c.settings.find((r) => r[0] === "Capacity min/line-day"), ["Capacity min/line-day", 480, 450, "differs"]);
  assert.deepEqual(c.settings.find((r) => r[0] === "Horizon days"), ["Horizon days", 6, 6, "same"]);
  assert.deepEqual(c.metrics.find((r) => r[0] === "Setups"), ["Setups", 4, 6, 2]);
  assert.deepEqual(c.metrics.find((r) => r[0] === "Backlog units (end)"), ["Backlog units (end)", 0, 120, 120]);
  assert.match(c.note, /Nothing was re-run/);
});

test("versionCompare never invents a delta for a missing metric", () => {
  const c = versionCompare(v({ setups: null }), v({ n: 2 }));
  assert.deepEqual(c.metrics.find((r) => r[0] === "Setups"), ["Setups", "not computed", 4, "not computed"]);
});

test("adherence measures typed actuals against the returned plan", () => {
  const plan = { assignments: [
    { sku: "S1", day: 0, qty: 100 }, { sku: "S1", day: 1, qty: 100 }, { sku: "S2", day: 0, qty: 50 }, { sku: "S2", day: 3, qty: 40 }] };
  const a = adherence(plan, "S1,0,100\nS1,1,60\nS2,0,50", 2);
  assert.equal(a.planned_units, 250);   // day 3 excluded (not before as_of_day)
  assert.equal(a.actual_units, 210);
  assert.equal(a.pct, 84);
  assert.equal(a.lots_total, 3); assert.equal(a.lots_matched, 2);
  assert.equal(adherence(plan, "", 2).pct, 0);
});
