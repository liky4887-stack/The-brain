import test from "node:test"; import assert from "node:assert/strict";
import { certification, needsYou, ganttModel, lineLoads, modelSummary } from "../js/derive.js";

const plan = (over = {}) => ({ capacity_minutes_per_line_day: 100, problems: [],
  late: { total_late_skus: 0, late_skus: [] },
  solver: { bucket_status: "Optimal", sequencing_status: "ok", status_consistency: "consistent" },
  line_day_load_minutes: { A: { 0: 98, 1: 40 }, B: { 0: 10 } },
  assignments: [{ line: "A", day: 0, changeover_from_prev_min: 5 }, { line: "A", day: 1, changeover_from_prev_min: 0 }, { line: "B", day: 0, changeover_from_prev_min: 0 }], ...over });

test("certification never claims a computed gap or BOM check", () => {
  const c = certification(plan());
  const row = (n) => c.rows.find((r) => r[0] === n)[1];
  assert.equal(row("Gap computed from the returned plan"), "not computed");
  assert.equal(row("Material / BOM check"), "not checked");
  assert.equal(row("Solver bucket status"), "Optimal");
  assert.match(c.note, /not a proof of optimality/);
});
test("needs-you ranks findings and late SKUs above load warnings", () => {
  const n = needsYou(plan({ problems: ["x over capacity"], late: { total_late_skus: 1, late_skus: [{ sku: "S1", day: 2, shortfall_units: 1200 }] } }), null);
  assert.equal(n[0].level, "high");
  assert.ok(n.some((i) => i.level === "medium" && /A reaches 98/.test(i.text)));
  assert.ok(n.findIndex((i) => i.level === "medium") > n.findLastIndex((i) => i.level === "high"));
});
test("needs-you flags a non-optimal solver status and inconsistency", () => {
  const n = needsYou(plan({ solver: { bucket_status: "Time limit reached", sequencing_status: "ok", status_consistency: "optimal-inconsistent" } }), null);
  assert.ok(n.some((i) => /not proven optimal/.test(i.text)));
  assert.ok(n.some((i) => i.level === "high" && /worse than its own bound/.test(i.text)));
});
test("line loads use the capacity input", () => {
  const l = lineLoads(plan());
  assert.equal(l[0].line, "A"); assert.equal(Math.round(l[0].peakPct), 98); assert.equal(l[0].changeoverMin, 5);
});
test("gantt puts the changeover just before the run", () => {
  const g = ganttModel({ capacity_minutes_per_line_day: 100, blocks: [{ line: "A", day: 1, sku: "S", pos: 1, qty: 5, changeover_min: 10, start_min: 30, end_min: 60 }] });
  assert.deepEqual([g.bars[0].chgStart, g.bars[0].runStart, g.bars[0].end], [120, 130, 160]);
  assert.equal(g.total, 200);
});
test("model summary counts come from the factory payload", () => {
  const f = { source: "demo", synthetic: true, items: { total: 3 }, resources: { total: 2 }, inventory: { total: 1 },
    demands: { total: 2, shown: 2, rows: [{ item: "a", due: "2026-01-03" }, { item: "a", due: "2026-01-01" }] } };
  const m = modelSummary(f, null);
  assert.equal(m.counts[3][1], 1); assert.equal(m.firstDue, "2026-01-01");
});

import { inspectCsvText } from "../js/derive.js";
test("csv inspection warns on bad encoding, semicolons, empty and header-only files, and never rewrites", () => {
  assert.match(inspectCsvText("items.csv", "name,cost\nCaf\ufffd,1\n")[0], /not valid UTF-8/);
  assert.match(inspectCsvText("demands.csv", "name;item;due;quantity\nD1;A;2026-01-01;5\n")[0], /semicolons/);
  assert.match(inspectCsvText("items.csv", "   \n")[0], /empty/);
  assert.match(inspectCsvText("demands.csv", "name,item,due,quantity\n")[0], /header only/);
  assert.deepEqual(inspectCsvText("items.csv", "\ufeffname,cost\nA,1\n"), []);
});
