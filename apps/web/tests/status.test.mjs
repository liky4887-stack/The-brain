import test from "node:test"; import assert from "node:assert/strict";
import { describeSolver } from "../js/status.js";

const S = (bucket_status, extra = {}) => ({ bucket_status, sequencing_status: "ok", status_consistency: null, ...extra });

test("raw solver string is always preserved verbatim", () => {
  for (const raw of ["Optimal", "UNKNOWN", "FEASIBLE", "Time limit reached", "weird-status"]) {
    assert.equal(describeSolver(S(raw)).raw, raw);
  }
});
test("UNKNOWN / FEASIBLE / time limit are never presented as optimal", () => {
  for (const raw of ["UNKNOWN", "FEASIBLE", "Time limit reached"]) {
    const d = describeSolver(S(raw));
    assert.equal(d.tone, "warn");
    assert.match(d.cautions.join(" "), /Not proven optimal/);

  }
});
test("no 'optimal' word is produced unless the solver string has it", () => {
  const d = describeSolver(S("UNKNOWN"));
  const text = [d.raw, ...d.cautions].join(" ").toLowerCase().replace("not proven optimal", "");
  assert.ok(!text.includes("optimal"));
});
test("Optimal is shown as the solver's own string, with a no-proof note", () => {
  const d = describeSolver(S("Optimal"));
  assert.equal(d.tone, "neutral"); assert.match(d.cautions.join(" "), /does not add a proof/);
});
test("optimal-inconsistent is bad and says NOT proven optimal", () => {
  const d = describeSolver(S("Optimal", { status_consistency: "optimal-inconsistent" }));
  assert.equal(d.tone, "bad"); assert.match(d.cautions[0], /NOT proven optimal/);
});
test("sequencing problems make the tone bad; missing status is a warning", () => {
  assert.equal(describeSolver({ bucket_status: "Optimal", sequencing_status: "sequencing problems" }).tone, "bad");
  assert.equal(describeSolver({}).tone, "warn");
});

import { describeGap } from "../js/status.js";
test("reported gap 0 is never presented as proof or as the computed gap", () => {
  const g = describeGap({ bucket_status: "Optimal", mip_gap: 0, computed_gap: null });
  assert.equal(g.computedText, "not computed");
  assert.match(g.reportedLabel, /unverified/);
  assert.match(g.reportedLabel, /not proof/);
  assert.doesNotMatch(g.computedLabel, /reported/i);
});
test("computed gap shown only when the server supplies a number", () => {
  assert.equal(describeGap({ computed_gap: 0.002 }).computedText, "0.002");
  assert.equal(describeGap({ mip_gap: 0 }).computedText, "not computed");
});
