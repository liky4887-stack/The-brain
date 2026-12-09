import test from "node:test"; import assert from "node:assert/strict";
import { closeoutFinding, closeoutState, versionRecord, buildCloseoutCertificate } from "../js/derive.js";

const plan = (over = {}) => ({
  capacity_minutes_per_line_day: 480,
  problems: [],
  kpis: { setups: 4, changeover_minutes: 30, backlog_units_end: 0 },
  request: { days: 6, cap_min: 480, horizon_start: "2026-12-08T00:00:00", bucket_time_s: 60, seq_time_s: 10, chg_allowance: 0.15 },
  late: { total_late_skus: 0, late_skus: [] },
  solver: { bucket_status: "Optimal", model_size: { variables: 100 } },
  assignments: [{ line: "A", day: 0, sku: "S1", qty: 10, changeover_from_prev_min: 0 }],
  ...over });

test("closeoutFinding is canonical for the same plan and differs for another", () => {
  const a = closeoutFinding(plan());
  assert.equal(a, closeoutFinding(plan()));
  assert.notEqual(a, closeoutFinding(plan({ problems: ["x"] })));
  assert.notEqual(a, closeoutFinding(plan({ assignments: [] })));
  assert.ok(a.length <= 500);
});

test("closeoutState returns the latest matching decision, null when none", () => {
  const f = closeoutFinding(plan());
  const entries = [
    { kind: "decision", finding: f, decision: "defer", seq: 2 },
    { kind: "decision", finding: "some other finding", decision: "approve", seq: 3 },
    { kind: "decision", finding: f, decision: "approve", seq: 5 },
    { kind: "plan_made", detail: "x", seq: 6 },
  ];
  assert.equal(closeoutState(entries, plan()).seq, 5);
  assert.equal(closeoutState(entries, plan({ problems: ["y"] })), null);
  assert.equal(closeoutState([], plan()), null);
  assert.equal(closeoutState(null, plan()), null);
});

test("versionRecord carries only payload fields, null when absent", () => {
  const v = versionRecord(plan(), 3, "2026-12-08T15:00:00Z");
  assert.deepEqual(v, { n: 3, at: "2026-12-08T15:00:00Z", days: 6, cap_min: 480,
    horizon_start: "2026-12-08", lots: 1, setups: 4, changeover_minutes: 30,
    backlog_units_end: 0, findings: 0 });
  const bare = versionRecord(plan({ kpis: undefined, request: undefined }), 1, "t");
  assert.equal(bare.setups, null); assert.equal(bare.days, null);
  assert.equal(bare.lots, 1); assert.equal(bare.findings, 0);
});

test("certificate gathers payload fields and never invents numbers", () => {
  const entries = [{ seq: 1, kind: "plan_made", hash: "abc" }, { seq: 2, kind: "decision", hash: "def" }];
  const c = buildCloseoutCertificate({ plan: plan(), session: { source: "synthetic demo", synthetic: true, findings: [] }, auditEntries: entries, generatedAt: "2026-12-08T15:01:00Z" });
  assert.equal(c.kpis.setups, 4);
  assert.equal(c.model_size.variables, 100);
  assert.equal(c.audit.head_hash, "def");
  assert.equal(c.closeout_finding, closeoutFinding(plan()));
  assert.equal(c.data.source, "synthetic demo");
  // missing pieces are the text "not computed", never a number
  const c2 = buildCloseoutCertificate({ plan: plan({ solver: undefined }), session: null, auditEntries: [], generatedAt: "t" });
  assert.equal(c2.solver, "not computed");
  assert.equal(c2.model_size, "not computed");
  assert.equal(c2.data, "not computed");
  assert.equal(c2.audit.head_hash, null);
});
