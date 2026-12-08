import { el, svgEl, clear } from "../dom.js";
import { describeSolver } from "../status.js";
import { modelSummary, lineLoads, versionCompare } from "../derive.js";
import { empty, fmt, table } from "./common.js";
import { needsYouList, lineMap } from "./parts.js";

// Per-day series recomputed from the returned plan only (never invented).
export function daySeries(plan) {
  const cap = plan.capacity_minutes_per_line_day;
  const days = new Map();
  const slot = (d) => { if (!days.has(d)) days.set(d, { load: 0, lines: 0, chg: 0, lots: 0, qty: 0 }); return days.get(d); };
  for (const dayMap of Object.values(plan.line_day_load_minutes || {}))
    for (const [d, m] of Object.entries(dayMap)) { const s = slot(Number(d)); s.load += m; s.lines += 1; }
  for (const a of plan.assignments || []) { const s = slot(a.day); s.chg += a.changeover_from_prev_min || 0; s.lots += 1; s.qty += a.qty || 0; }
  const ord = [...days.keys()].sort((a, b) => a - b);
  return {
    days: ord,
    loadPct: ord.map((d) => { const s = days.get(d); return s.lines ? s.load / (s.lines * cap) * 100 : 0; }),
    changeover: ord.map((d) => days.get(d).chg),
    lots: ord.map((d) => days.get(d).lots),
    qty: ord.map((d) => days.get(d).qty),
  };
}

export function sparkline(values, label) {
  const W = 220, H = 46, pad = 4;
  const svg = svgEl("svg", { class: "spark", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, role: "img", "aria-label": label, preserveAspectRatio: "none" });
  if (values.length < 2) return svg;
  const lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const x = (i) => pad + i / (values.length - 1) * (W - 2 * pad), y = (v) => H - pad - (v - lo) / span * (H - 2 * pad);
  const pts = values.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
  svg.append(svgEl("defs", {}, svgEl("linearGradient", { id: "sp-g", x1: 0, y1: 0, x2: 0, y2: 1 },
      svgEl("stop", { offset: "0", "stop-color": "#13a89a", "stop-opacity": ".28" }), svgEl("stop", { offset: "1", "stop-color": "#13a89a", "stop-opacity": "0" }))),
    svgEl("polygon", { points: `${pad},${H - pad} ${pts.join(" ")} ${W - pad},${H - pad}`, fill: "url(#sp-g)" }),
    svgEl("polyline", { points: pts.join(" "), fill: "none", stroke: "#13a89a", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round", "vector-effect": "non-scaling-stroke" },
      svgEl("title", {}, values.map((v) => fmt(v, 1)).join(", "))));
  return svg;
}

// Reference-layout slots for measures The-brain cannot compute. They say so; no value is invented.
export const NO_DATA_SLOTS = [
  ["Fleet OEE", "needs machine run-time and good-output data"],
  ["On-time-in-full", "needs shipment records, not only orders and a plan"],
  ["Forecast accuracy", "needs a demand history and a forecast"],
  ["Working-capital days", "needs inventory value and payables data"],
];
export function noDataCard(name, why) {
  return el("div", { class: "ov-card nodata" }, el("span", { class: "ov-label" }, name),
    el("b", { class: "ov-value" }, "not computed"), el("div", { class: "spark-gap dashed", "aria-hidden": "true" }),
    el("span", { class: "ov-foot" }, `No data: ${why}.`));
}

export function solverRuns(plan) {
  const r = plan.request || {}, sv = plan.solver || {};
  return table(["Run", "Status as returned", "Time limit (s)", "Objective", "Check"],
    [["Bucket level (which SKUs on which line and day)", sv.bucket_status ?? "(none)", r.bucket_time_s ?? "–", sv.bucket_objective ?? "–", sv.status_consistency ?? "not reported"],
     ["Sequencing level (order inside each day)", sv.sequencing_status ?? "(none)", r.seq_time_s ?? "–", "–", "recomputed by the validator"]],
    "Solver runs", true);
}

function kpiCard(name, value, unit, series, foot, tone) {
  return el("div", { class: `ov-card ${tone || ""}` }, el("span", { class: "ov-label" }, name),
    el("b", { class: "ov-value" }, value, unit ? el("small", {}, ` ${unit}`) : null),
    series && series.length > 1 ? sparkline(series, `${name} per day: ${series.map((v) => fmt(v, 1)).join(", ")}`) : el("div", { class: "spark-gap" }),
    el("span", { class: "ov-foot" }, foot));
}

export function renderOverview(root, ctx) {
  const st = ctx.store.get(); const p = st.plan; clear(root);
  root.append(el("h2", {}, "Overview"));
  if (!p) { root.append(empty("No plan yet. Run the guided setup (load data, make a plan); every number here is recomputed from that plan."), el("button", { type: "button", id: "ov-start", onclick: () => ctx.go("connect") }, "Start guided setup")); return; }
  const s = daySeries(p), k = p.kpis || {}, ls = lineLoads(p), d = describeSolver(p.solver);
  const peak = ls.reduce((m, l) => (l.peakPct > m.peakPct ? l : m), { peakPct: 0, line: "–", peakDay: 0 });
  const avg = s.loadPct.length ? s.loadPct.reduce((a, b) => a + b, 0) / s.loadPct.length : 0;
  const m = ctx.factory ? modelSummary(ctx.factory, st.session) : null;
  const clean = p.problems.length === 0;
  const hero = el("section", { class: `ov-hero ${clean ? "clean" : "dirty"}`, "aria-label": "Plan status" },
    el("div", {}, el("span", { class: "ov-eyebrow" }, "Plan status"),
      el("h3", { class: "ov-headline" }, clean ? "Independent validator: no findings" : `Independent validator: ${p.problems.length} finding(s)`),
      el("p", { class: "hint" }, `Solver status as returned: ${d.raw === null ? "(none)" : d.raw}. Consistency check: ${d.consistency ?? "not reported"}. This is a status read-out, not a proof of optimality.`)),
    el("dl", { class: "ov-strip" }, [["Lines", ls.length], ["Lots", p.assignments.length], ["Days", s.days.length], ["Orders", m ? fmt(m.counts[2][1]) : "–"]]
      .map(([n, v]) => el("div", {}, el("dt", {}, n), el("dd", {}, String(v))))));
  const grid = el("div", { class: "ov-grid" },
    kpiCard("Average line load", fmt(avg, 1), "%", s.loadPct, "mean over line-days, per day", avg >= 95 ? "bad" : avg >= 70 ? "warn" : ""),
    kpiCard("Peak line-day load", fmt(peak.peakPct, 1), "%", null, `${peak.line}, day ${peak.peakDay}`, peak.peakPct >= 95 ? "bad" : peak.peakPct >= 70 ? "warn" : ""),
    kpiCard("Changeover", fmt(k.changeover_minutes, 0), "min", s.changeover, "per day, from the returned lots"),
    kpiCard("Setups", fmt(k.setups), "", null, "changeovers between different SKUs"),
    kpiCard("Lots planned", fmt(p.assignments.length), "", s.lots, "per day"),
    kpiCard("Units planned", fmt(s.qty.reduce((a, b) => a + b, 0), 0), "", s.qty, "per day"),
    kpiCard("Late SKUs", fmt(p.late.total_late_skus), "", null, "recomputed from assignments", p.late.total_late_skus ? "bad" : ""),
    kpiCard("Backlog unit-days", fmt(k.backlog_unit_days), "", null, `end backlog ${fmt(k.backlog_units_end)} units`, k.backlog_unit_days ? "warn" : ""));
  const slots = el("div", { class: "ov-grid slots", "aria-label": "Measures not computed" }, NO_DATA_SLOTS.map(([n, w]) => noDataCard(n, w)));
  const saving = el("div", { class: "ov-saving", role: "note" }, el("span", { class: "ov-eyebrow" }, "Value of this plan in money"), el("b", {}, "not computed"),
    el("span", { class: "hint" }, "No costs, prices or baseline plan are loaded, so no saving is claimed."));
  root.append(saving, hero, el("h3", {}, "Key figures from the plan"), grid, el("h3", {}, "Not computed (no data)"), slots,
    el("h3", {}, "Validation and solver certification"), solverRuns(p), el("h3", {}, "Decisions"), needsYouList(p, st.session), el("h3", {}, "Line map"), lineMap(p),
    versionsSection(st.planVersions || []),
    el("p", { class: "hint" }, "Every figure on this page is recomputed from the plan returned by the server. Measures the data cannot support (OEE, on-time-in-full against real shipments, savings in money, forecast accuracy) are not shown."));
}

// Plans made in this browser session (recorded when each plan returned).
// The server keeps only the latest plan; this list is not persisted.
function versionsSection(versions) {
  const sec = el("section", { "aria-label": "Plans made this session" }, el("h3", {}, "Plans made this session"));
  if (!versions.length) { sec.append(el("p", { class: "hint" }, "Only the current plan is known. Each plan you make is listed here with its settings and key figures.")); return sec; }
  sec.append(table(["#", "Made at (browser)", "Days", "Cap min", "Lots", "Setups", "Changeover min", "Backlog end", "Findings"],
    versions.map((v) => [v.n, (v.at || "").replace("T", " ").slice(0, 19), v.days ?? "–", v.cap_min ?? "–", v.lots,
      v.setups ?? "–", v.changeover_minutes ?? "–", v.backlog_units_end ?? "–", v.findings]), "Plan versions", true),
    el("p", { class: "hint" }, "This browser session only; the server keeps just the latest plan, and this list resets when the page reloads. The current plan is the last row."));
  if (versions.length >= 2) sec.append(compareBlock(versions));
  return sec;
}

// What-if comparison of two session plans. Numbers from the version records
// only; the delta column is subtraction over returned fields.
function compareBlock(versions) {
  const pick = (label, sel) => el("label", {}, label + " ",
    el("select", { "aria-label": label }, versions.map((v) =>
      el("option", { value: String(v.n), selected: v.n === sel ? "" : null }, `Plan ${v.n} (${(v.at || "").slice(5, 16)}, ${v.lots} lots)`))));
  let an = versions[versions.length - 2].n, bn = versions[versions.length - 1].n;
  const out = el("div", {});
  const draw = () => {
    const a = versions.find((v) => v.n === an), b = versions.find((v) => v.n === bn);
    const c = versionCompare(a, b);
    out.replaceChildren(
      el("h4", {}, `Plan ${a.n} against plan ${b.n}`),
      table(["Setting", `Plan ${a.n}`, `Plan ${b.n}`, ""], c.settings, "Settings compared", true),
      table(["Measure", `Plan ${a.n}`, `Plan ${b.n}`, "B minus A"], c.metrics, "Measures compared", true),
      el("p", { class: "hint" }, c.note));
  };
  const sa = pick("Plan A", an), sb = pick("Plan B", bn);
  sa.querySelector("select").onchange = (e) => { an = Number(e.target.value); draw(); };
  sb.querySelector("select").onchange = (e) => { bn = Number(e.target.value); draw(); };
  draw();
  return el("div", { class: "card", "aria-label": "Compare two plans" },
    el("h4", {}, "Compare two plans (what-if)"), el("div", { class: "row" }, sa, sb), out);
}
