// Pure derivations from payloads the backend already returns. No network, no DOM.
// Nothing here invents a number: each value comes from a payload field, and
// anything the backend does not provide is reported as "not computed" or "not checked".

export function modelSummary(factory, session) {
  if (!factory) return null;
  const dem = factory.demands.rows;
  const items = new Set(dem.map((d) => d.item));
  const due = dem.map((d) => d.due).sort();
  return {
    source: factory.source, synthetic: !!factory.synthetic,
    counts: [["Items", factory.items.total], ["Lines (resources)", factory.resources.total],
      ["Orders (demands)", factory.demands.total], ["Items with demand", items.size],
      ["Inventory rows", factory.inventory.total]],
    firstDue: due.length ? due[0] : null, lastDue: due.length ? due[due.length - 1] : null,
    shown: factory.demands.shown < factory.demands.total
      ? "Order dates cover only the first rows shown by the server." : "",
    quality: session && session.data_quality_score != null ? session.data_quality_score : null,
    importFindings: session ? session.findings.length : 0,
  };
}

export function lineLoads(plan) {
  const cap = plan.capacity_minutes_per_line_day;
  const chg = {}; const lots = {};
  for (const a of plan.assignments) {
    chg[a.line] = (chg[a.line] || 0) + (a.changeover_from_prev_min || 0);
    lots[a.line] = (lots[a.line] || 0) + 1;
  }
  const out = [];
  for (const [line, days] of Object.entries(plan.line_day_load_minutes || {})) {
    const vals = Object.entries(days).map(([d, m]) => [Number(d), m]);
    const total = vals.reduce((s, [, m]) => s + m, 0);
    const peak = vals.reduce((p, v) => (v[1] > p[1] ? v : p), [0, 0]);
    out.push({ line, days: vals.length, totalMin: total, avgPct: vals.length ? total / (vals.length * cap) * 100 : 0,
      peakPct: peak[1] / cap * 100, peakDay: peak[0], changeoverMin: chg[line] || 0, lots: lots[line] || 0 });
  }
  return out.sort((a, b) => a.line.localeCompare(b.line));
}

export function certification(plan) {
  const s = plan.solver || {};
  const loads = lineLoads(plan);
  const peak = loads.reduce((m, l) => Math.max(m, l.peakPct), 0);
  const rows = [
    ["Solver bucket status", s.bucket_status == null ? "(none returned)" : String(s.bucket_status), "as returned by the solver"],
    ["Sequencing status", s.sequencing_status == null ? "(none returned)" : String(s.sequencing_status), "as returned by the solver"],
    ["Consistency check", s.status_consistency == null ? "not reported" : String(s.status_consistency), "engine status_consistency"],
    ["Gap computed from the returned plan", "not computed", "the window result does not carry the dual bound"],
    ["Independent validator", plan.problems.length ? `${plan.problems.length} finding(s)` : "no findings", "recomputed from records and assignments"],
    ["Late SKUs", String(plan.late.total_late_skus), "recomputed late-order report"],
    ["Highest line-day load", `${peak.toFixed(1)} % of the capacity input`, "validator line-day minutes"],
    ["Material / BOM check", "not checked", "opt-in BOM linking is off in this tool"],
    ["Line downtime", "not supported", "the engine has no downtime input"],
  ];
  return { rows, validatorClean: plan.problems.length === 0,
    note: "This table lists checks that were run and their results. It is not a proof of optimality." };
}

export function needsYou(plan, session) {
  const out = [];
  const s = plan.solver || {};
  plan.problems.forEach((p) => out.push({ level: "high", text: `Validator finding: ${p}` }));
  if (s.status_consistency === "optimal-inconsistent")
    out.push({ level: "high", text: "Solver says optimal but returned a plan worse than its own bound. Treat as not proven optimal." });
  if (s.sequencing_status && s.sequencing_status !== "ok")
    out.push({ level: "high", text: `Sequencing level reported: ${s.sequencing_status}.` });
  plan.late.late_skus.forEach((l) => out.push({ level: "high", text: `${l.sku} is late from day ${l.day}, short by ${Math.round(l.shortfall_units).toLocaleString("en-US")} units.` }));
  const raw = s.bucket_status == null ? "" : String(s.bucket_status).toLowerCase();
  if (raw && !raw.includes("optimal")) out.push({ level: "medium", text: `Bucket status is "${s.bucket_status}": not proven optimal.` });
  lineLoads(plan).filter((l) => l.peakPct >= 95).forEach((l) =>
    out.push({ level: "medium", text: `${l.line} reaches ${l.peakPct.toFixed(0)} % of capacity on day ${l.peakDay}.` }));
  if (session) session.findings.filter((f) => f.severity !== "info").slice(0, 5).forEach((f) =>
    out.push({ level: "medium", text: `Import ${f.severity}: ${f.table} ${f.detail}` }));
  const rank = { high: 0, medium: 1 };
  return out.sort((a, b) => rank[a.level] - rank[b.level]);
}

export function ganttModel(tl) {
  const cap = tl.capacity_minutes_per_line_day;
  const lines = [...new Set(tl.blocks.map((b) => b.line))].sort();
  const days = tl.blocks.reduce((m, b) => Math.max(m, b.day + 1), 0);
  const bars = tl.blocks.map((b) => ({ line: b.line, sku: b.sku, qty: b.qty, day: b.day, pos: b.pos,
    chgStart: b.day * cap + b.start_min - b.changeover_min, runStart: b.day * cap + b.start_min,
    end: b.day * cap + b.end_min, changeoverMin: b.changeover_min }));
  return { lines, days, cap, bars, total: days * cap };
}

// Client-side look at one CSV file's text BEFORE import. It only warns; the server
// stays the judge. Nothing is rewritten.
export function inspectCsvText(name, text) {
  const w = [];
  const body = text.charCodeAt(0) === 0xfeff ? text.slice(1) : text;
  if (!body.trim()) return [`${name}: the file is empty.`];
  if (text.includes("\ufffd")) w.push(`${name}: contains replacement characters, so some bytes are not valid UTF-8 (save the file as UTF-8). Names with those characters would be imported as they are.`);
  const lines = body.split(/\r?\n/).filter((l) => l.trim() !== "");
  const head = lines[0];
  if (!head.includes(",") && (head.includes(";") || head.includes("\t"))) w.push(`${name}: the header uses ${head.includes(";") ? "semicolons" : "tabs"}, but the importer reads commas. Re-save as comma-separated.`);
  if (lines.length === 1) w.push(`${name}: header only, no data rows.`);
  return w;
}

// --- Plan close-out (the planning flow's wrap-up) ---
// The close-out is recorded through the existing audited decisions path
// (POST /api/decisions): a typed decision whose "finding" is the whole plan,
// identified by this canonical text. Same plan -> same text; a new plan or a
// replan produces a different text and needs its own close-out.
export function closeoutFinding(plan) {
  const r = plan.request || {};
  return (`Whole plan close-out: ${plan.assignments.length} lots, ` +
    `${plan.problems.length} validator findings, horizon ` +
    `${String(r.horizon_start || "").slice(0, 10) || "?"} +${r.days} days, cap ${r.cap_min} min`).slice(0, 500);
}

// Latest close-out decision entry for exactly this plan (entries are oldest
// first, so the last match wins), or null when none is recorded.
export function closeoutState(entries, plan) {
  const f = closeoutFinding(plan);
  let last = null;
  for (const e of entries || []) if (e.kind === "decision" && e.finding === f) last = e;
  return last;
}

// One record per plan made in this browser session. Client-side only: the
// server keeps only the latest plan, and this list is not persisted.
export function versionRecord(plan, n, atIso) {
  const k = plan.kpis || {};
  const r = plan.request || {};
  return { n, at: atIso,
    days: r.days ?? null, cap_min: r.cap_min ?? null,
    horizon_start: String(r.horizon_start || "").slice(0, 10),
    lots: plan.assignments.length,
    setups: k.setups ?? null,
    changeover_minutes: k.changeover_minutes ?? null,
    backlog_units_end: typeof k.backlog_units_end === "number" ? Math.round(k.backlog_units_end * 1e6) / 1e6 : null,
    findings: plan.problems.length };
}

// Close-out certificate: a download that gathers what the engine returned for
// this plan plus its audit entries. Every value is a payload field; anything
// the engine did not return is the text "not computed", never a new number.
export function buildCloseoutCertificate({ plan, session, auditEntries, generatedAt }) {
  const r = plan.request || {};
  const entries = auditEntries || [];
  return {
    certificate: "The Brain - plan close-out",
    generated_at: `${generatedAt} (browser clock)`,
    tool_note: "Local single-user tool. No login: actor labels are typed, not verified. " +
      "Every value below is a field the local engine returned; this document recomputes nothing.",
    data: session ? { source: session.source ?? null, synthetic: !!session.synthetic,
      import_findings: (session.findings || []).length } : "not computed",
    plan_request: { days: r.days ?? null, cap_min: r.cap_min ?? null,
      horizon_start: r.horizon_start ?? null, bucket_time_s: r.bucket_time_s ?? null,
      seq_time_s: r.seq_time_s ?? null, chg_allowance: r.chg_allowance ?? null },
    kpis: plan.kpis || {},
    solver: plan.solver || "not computed",
    model_size: (plan.solver && plan.solver.model_size) || "not computed",
    validator_findings: plan.problems,
    late_skus: (plan.late && plan.late.late_skus) || [],
    closeout_finding: closeoutFinding(plan),
    audit: { entries,
      head_hash: entries.length ? entries[entries.length - 1].hash : null,
      note: "Entries as recorded in the hash-chained audit trail; the chain can be verified on the Audit trail page." },
  };
}

// --- Scenario comparison (what-if) ---
// Compares two plan version records made in this browser session. Every number
// comes from the records; the delta column is subtraction over returned fields.
const COMPARE_METRICS = [
  ["lots", "Lots"], ["setups", "Setups"], ["changeover_minutes", "Changeover min"],
  ["backlog_units_end", "Backlog units (end)"], ["findings", "Validator findings"],
];
export function versionCompare(a, b) {
  const settings = [["days", "Horizon days"], ["cap_min", "Capacity min/line-day"], ["horizon_start", "Horizon start"]]
    .map(([k, label]) => [label, a[k] ?? "not computed", b[k] ?? "not computed", a[k] === b[k] ? "same" : "differs"]);
  const metrics = COMPARE_METRICS.map(([k, label]) => {
    const va = a[k], vb = b[k];
    const num = typeof va === "number" && typeof vb === "number";
    return [label, va ?? "not computed", vb ?? "not computed", num ? Math.round((vb - va) * 1e6) / 1e6 : "not computed"];
  });
  return { settings, metrics,
    note: "Two plans made in this browser session, compared on the numbers the engine returned. Nothing was re-run or recomputed beyond subtracting the returned figures." };
}

// Schedule adherence from the replan form: units actually produced for days
// before as_of_day, against what the plan had for those days. Both numbers
// come from the user's own typed actuals and the returned plan.
export function adherence(plan, actualsText, asOfDay) {
  const planned = {};
  for (const a of plan.assignments) if (a.day < asOfDay) planned[a.sku + "|" + a.day] = (planned[a.sku + "|" + a.day] || 0) + a.qty;
  const actual = {};
  for (const line of (actualsText || "").split("\n")) {
    const parts = line.split(",").map((x) => x.trim());
    if (parts.length !== 3 || parts.some((x) => !x)) continue;
    const [sku, day, qty] = [parts[0], Number(parts[1]), Number(parts[2])];
    if (Number.isNaN(day) || Number.isNaN(qty)) continue;
    if (day < asOfDay) actual[sku + "|" + day] = (actual[sku + "|" + day] || 0) + qty;
  }
  const keys = new Set([...Object.keys(planned), ...Object.keys(actual)]);
  let pSum = 0, aSum = 0, matched = 0;
  for (const k of keys) { const p = planned[k] || 0, a = actual[k] || 0; pSum += p; aSum += a; if (a >= p && p > 0) matched += 1; }
  if (!keys.size) return null;
  return { planned_units: pSum, actual_units: aSum,
    pct: pSum > 0 ? Math.round(aSum / pSum * 1000) / 10 : null,
    lots_matched: matched, lots_total: keys.size };
}
