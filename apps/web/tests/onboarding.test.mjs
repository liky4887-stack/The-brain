import test from "node:test";
import assert from "node:assert/strict";
import { mappingRows } from "../js/views/onboarding.js";

const spec = { table: "demands", required: ["name", "item", "due", "quantity"], optional: ["priority"] };
test("mapping marks known, unknown and missing columns", () => {
  const r = mappingRows("demands.csv", "name,item,qty,priority\nA,B,1,2\n", spec);
  const byCol = Object.fromEntries(r.map((x) => [x[1], x]));
  assert.match(byCol.name[3], /ok, required/);
  assert.match(byCol.priority[3], /ok, optional/);
  assert.match(byCol.qty[3], /unknown column/);
  assert.ok(r.some((x) => x[1] === "(missing)" && x[2] === "demands.due"));
  assert.ok(r.some((x) => x[1] === "(missing)" && x[2] === "demands.quantity"));
});
test("BOM and quotes in the header line are tolerated", () => {
  const r = mappingRows("demands.csv", '\uFEFF"name","item","due","quantity"\n', spec);
  assert.ok(r.every((x) => x[3].startsWith("ok")));
});
