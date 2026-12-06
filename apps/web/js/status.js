// Solver status presentation. The raw string is ALWAYS kept and shown as returned.
// This module adds a tone and a caution; it never renames a status and never
// produces the word "optimal" unless the solver string itself contains it.
export function describeSolver(solver) {
  const raw = solver && solver.bucket_status != null ? String(solver.bucket_status) : null;
  const consistency = solver ? solver.status_consistency : null;
  const seq = solver ? solver.sequencing_status : null;
  const out = { raw, sequencing: seq, consistency, tone: "neutral", cautions: [] };
  if (raw === null) { out.tone = "warn"; out.cautions.push("No bucket status was returned."); return out; }
  const low = raw.toLowerCase();
  if (consistency === "optimal-inconsistent") {
    out.tone = "bad";
    out.cautions.push("The solver says optimal but returned a plan worse than its own bound. Treat as NOT proven optimal.");
  } else if (low.includes("optimal")) {
    out.cautions.push("This is the solver's own status string; the UI does not add a proof.");
    if (consistency === null || consistency === undefined || consistency === "not-checked")
      out.cautions.push("No consistency check was reported for this solve.");
  } else if (low.includes("time") || low.includes("limit") || low.includes("unknown") || low.includes("feasible") || low.includes("iteration")) {
    out.tone = "warn";
    out.cautions.push("Not proven optimal: this status means a limit was reached, no proof was found, or only a feasible plan exists.");
  } else {
    out.tone = "warn";
    out.cautions.push("Unrecognised status, shown verbatim.");
  }
  if (seq && seq !== "ok") { out.tone = "bad"; out.cautions.push(`Sequencing level reported: ${seq}.`); }
  return out;
}

// Gap display. The solver-reported gap is NEVER proof (scipy can report 0 while
// the returned plan is worse than its own bound). Only a gap computed from the
// returned plan may be shown as computed; when absent, say "not computed".
export function describeGap(solver) {
  const computed = solver && typeof solver.computed_gap === "number" ? solver.computed_gap : null;
  const reported = solver && typeof solver.mip_gap === "number" ? solver.mip_gap : null;
  return {
    computedText: computed === null ? "not computed" : String(computed),
    computedLabel: "Gap computed from the returned plan",
    reportedText: reported === null ? null : String(reported),
    reportedLabel: "Solver-reported gap (unverified, not proof)",
  };
}
