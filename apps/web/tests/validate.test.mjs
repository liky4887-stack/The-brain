import test from "node:test"; import assert from "node:assert/strict";
import { validatePlanForm, validateReplanForm, parseActuals } from "../js/validate.js";

test("plan form: valid input passes and defaults are optional", () => {
  const r = validatePlanForm({ days: "6", cap_min: "600" });
  assert.equal(r.ok, true); assert.deepEqual(r.value, { days: 6, cap_min: 600 });
});
for (const [name, f, field] of [
  ["days zero", { days: "0", cap_min: "600" }, "days"],
  ["days too large", { days: "99", cap_min: "600" }, "days"],
  ["days fractional", { days: "2.5", cap_min: "600" }, "days"],
  ["days text", { days: "abc", cap_min: "600" }, "days"],
  ["capacity missing", { days: "3", cap_min: "" }, "cap_min"],
  ["capacity negative", { days: "3", cap_min: "-1" }, "cap_min"],
  ["capacity NaN", { days: "3", cap_min: "NaN" }, "cap_min"],
  ["limit zero", { days: "3", cap_min: "600", bucket_time_s: "0" }, "bucket_time_s"],
  ["limit huge", { days: "3", cap_min: "600", seq_time_s: "100000" }, "seq_time_s"],
  ["allowance", { days: "3", cap_min: "600", chg_allowance: "5" }, "chg_allowance"],
  ["bad date", { days: "3", cap_min: "600", horizon_start: "nope" }, "horizon_start"],
]) test(`plan form rejects: ${name}`, () => {
  const r = validatePlanForm(f); assert.equal(r.ok, false); assert.ok(field in r.errors);
});

test("actuals parser: header, rows, and line-numbered errors", () => {
  const ok = parseActuals("sku,day,qty\nA,0,10\nB,1,5.5", 2);
  assert.equal(ok.ok, true); assert.equal(ok.rows.length, 2);
  for (const bad of ["A,0", "A,x,1", "A,0,-1", ",0,1", "A,2,1", "A,0,"]) {
    const r = parseActuals(bad, 2); assert.equal(r.ok, false, bad); assert.match(r.errors[0], /line 1/);
  }
});
test("replan form: window must fit the planned horizon", () => {
  const r = validateReplanForm({ as_of_day: "5", window_days: "5", cap_min: "600", actuals: "" }, 6);
  assert.equal(r.ok, false); assert.ok(r.errors.window_days);
  const ok = validateReplanForm({ as_of_day: "2", window_days: "4", cap_min: "600", actuals: "A,0,3" }, 6);
  assert.equal(ok.ok, true); assert.deepEqual(ok.value.actuals, [{ sku: "A", day: 0, qty: 3 }]);
});

test("weights: none filled sends no weights field (engine defaults)", () => {
  const r = validatePlanForm({ days: "3", cap_min: "1440" });
  assert.equal(r.ok, true); assert.equal("weights" in r.value, false);
});
test("weights: only filled fields are sent, bounds enforced, cash_cycle is not a weight", () => {
  const r = validatePlanForm({ days: "3", cap_min: "1440", w_late: "5000", w_setup: "" });
  assert.deepEqual(r.value.weights, { late: 5000 });
  assert.equal(validatePlanForm({ days: "3", cap_min: "1440", w_late: "-1" }).errors.w_late.length > 0, true);
  assert.equal(validatePlanForm({ days: "3", cap_min: "1440", w_early: "abc" }).errors.w_early.length > 0, true);
  assert.equal("w_cash_cycle" in validatePlanForm({ days: "3", cap_min: "1440", w_cash_cycle: "1" }).value, false);
});
