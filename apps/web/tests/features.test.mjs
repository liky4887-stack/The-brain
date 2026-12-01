import test from "node:test"; import assert from "node:assert/strict";
import { CONTROLS, controlState } from "../js/features.js";

const caps = [
  { id: "data.demo", status: "available" }, { id: "data.csv", status: "available" }, { id: "data.json", status: "available" },
  { id: "plan.solve", status: "available" }, { id: "replan.run", status: "available" }, { id: "export.csv", status: "available" }, { id: "data.csv-schema", status: "available" }, { id: "plan.timeline", status: "available" }, { id: "export.xlsx", status: "available" },
  { id: "replan.downtime", status: "unavailable", note: "owner closed this" },
  { id: "connector.rest", status: "disabled", note: "mock only" }, { id: "connector.erp", status: "disabled", note: "" },
];
test("available capabilities enable their controls", () => {
  for (const c of CONTROLS.filter((c) => !["downtime", "rest-connector", "erp-connector"].includes(c.id))) assert.equal(controlState(c, caps).enabled, true, c.id);
});
test("downtime and account connectors can never be enabled", () => {
  for (const id of ["downtime", "rest-connector", "erp-connector"]) {
    const s = controlState(CONTROLS.find((c) => c.id === id), caps);
    assert.equal(s.enabled, false); assert.ok(s.reason.length > 0);
  }
  assert.match(controlState(CONTROLS.find((c) => c.id === "rest-connector"), caps).reason, /Needs setup\/account, not tested live/);
});
test("a control with no server capability is disabled (no fake path)", () => {
  assert.equal(controlState(CONTROLS[0], []).enabled, false);
  const tampered = caps.map((c) => c.id === "connector.rest" ? { ...c, status: "disabled" } : c);
  assert.equal(controlState({ id: "x", capability: "connector.rest" }, tampered).enabled, false);
});
test("every control references a distinct, declared capability id", () => {
  const ids = CONTROLS.map((c) => c.capability); assert.equal(new Set(ids).size, ids.length);
});
