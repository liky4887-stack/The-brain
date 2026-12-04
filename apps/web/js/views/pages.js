import { el, clear } from "../dom.js";
import { lineLoads, needsYou } from "../derive.js";
import { lineMap, needsYouList } from "./parts.js";
import { empty, fmt, table, loading } from "./common.js";

// Sidebar pages. Each shows only what the engine returned for the current plan;
// anything the engine does not return is a labelled "not computed" slot.
const needPlan = (root, ctx, title) => {
  clear(root); root.append(el("h2", {}, title));
  if (ctx.store.get().plan) return ctx.store.get().plan;
  root.append(empty("No plan yet. Nothing here is computed until a plan exists."), el("button", { type: "button", onclick: () => ctx.go("connect") }, "Start guided setup"));
  return null;
};
const slot = (title, why) => el("section", { class: "card nodata-page", "aria-label": title }, el("h3", {}, title), el("p", { class: "nd" }, "not computed"), el("p", { class: "hint" }, why));

export function renderInterventions(root, ctx) {
  const p = needPlan(root, ctx, "Interventions"); if (!p) return;
  const items = needsYou(p, ctx.store.get().session);
  root.append(items.length ? needsYouList(p, ctx.store.get().session) : el("p", { class: "ok" }, "Nothing needs a decision: no validator finding, no late order, solver status consistent."),
    ...(p.late.late_skus.length ? [table(["SKU", "First late day", "Shortfall units"], p.late.late_skus.map((s) => [s.sku, s.day, fmt(s.shortfall_units, 0)]), "Late SKUs")] : []),
    whyLate(p, ctx), decisionPanel(items, ctx));
}
// Per late order: what was due, what the plan made by then, how busy its lines were. Facts only.
function whyLate(p, ctx) {
  const box = el("section", { class: "card", "aria-label": "Why each order is late" }, el("h3", {}, "Why each order is late"));
  if (!p.late.late_skus.length) { box.append(el("p", { class: "hint" }, "No late order in this plan.")); return box; }
  box.append(loading("Reading the late orders…"));
  ctx.api.explainLate().then((r) => {
    box.querySelectorAll(".state").forEach((n) => n.remove());
    if (!r.ok) { box.append(slot("Why late", (r.error && r.error.message) || "Not available.")); return; }
    box.append(r.data.orders.length ? lateTable(wrapCells(table(["Order", "SKU", "Due day", "Qty", "Made by then", "Late units", "Eligible lines, their use up to the due day"],
      r.data.orders.map((o) => [o.order, o.item, o.due_day, fmt(o.quantity, 0), fmt(o.made_by_due, 0) + (o.earlier_due > 0 ? ` (${fmt(o.earlier_due, 0)} owed to earlier orders first)` : ""), fmt(o.late, 0), `${o.lines.join(", ") || "none recorded"}: ${fmt(o.line_use_pct, 0)} %`]), "Late orders, measured", true)))
      : el("p", { class: "hint" }, "No order is late by this accounting."), el("p", { class: "hint" }, r.data.note));
    const early = r.data.orders.filter((o) => o.due_day <= 1);
    if (early.length) box.append(el("p", { class: "hint" }, `Due before it can be produced: ${early.map((o) => `${o.order} (${o.item}, due day ${o.due_day})`).join("; ")}. An order due on day 0 or 1 has no earlier line-days, and no opening stock is recorded here, so only same-day output can cover it - the lines can look idle and the order is still late.`));
  });
  return box;
}
// Latest recorded decision per finding (entries are oldest first, so the last one wins).
function latestDecisions(entries) {
  const m = new Map();
  for (const e of entries || []) if (e.kind === "decision") m.set(e.finding, e);
  return m;
}
const decisionLine = (d) => d ? `Latest decision: ${d.decision} (entry ${d.seq}, ${(d.at || "").replace("T", " ").slice(0, 19)} UTC, by ${d.actor || "untyped"})${d.note ? ` - note: ${d.note}` : ""}. Records only: the plan is unchanged.` : "No decision recorded yet for this finding.";
// Records a typed decision in the audit log. It records only: the plan is not changed
// (changing a plan is a replan). There is no login, so "Who" is a label the person types.
function decisionPanel(items, ctx) {
  const status = el("p", { class: "hint", "aria-live": "polite" });
  const sec = el("section", { class: "card", "aria-label": "Record a decision" }, el("h3", {}, "Record a decision"),
    el("p", { class: "hint" }, "Approve, reject or defer a finding. This writes one entry to the audit trail and changes nothing in the plan. To change the plan, use Replan. There is no login: the name below is only what you type."));
  if (!items.length) { sec.append(el("p", { class: "hint" }, "No findings to decide on for this plan.")); return sec; }
  const spots = new Map();
  const actor = el("input", { type: "text", maxlength: 80, "aria-label": "Who is deciding (typed label)", placeholder: "Your name (typed, not verified)" });
  const note = el("input", { type: "text", maxlength: 1000, "aria-label": "Note", placeholder: "Note (optional)" });
  const refresh = () => ctx.api.audit().then((r) => {
    if (!r.ok) return;
    const m = latestDecisions(r.data.entries);
    spots.forEach((spot, key) => { spot.textContent = decisionLine(m.get(key)); });
  });
  const send = async (item, decision, btns) => {
    btns.forEach((b) => { b.disabled = true; });
    const r = await ctx.api.decide({ finding: item.text.slice(0, 500), decision, note: note.value, actor: actor.value });
    btns.forEach((b) => { b.disabled = false; });
    status.textContent = r.ok ? `Recorded entry ${r.data.seq}: ${decision}. The plan is unchanged.` : ((r.error && r.error.message) || "Not recorded.") + Object.entries((r.error && r.error.fields) || {}).map(([k, v]) => ` ${k}: ${v}`).join("");
    if (r.ok) refresh();
  };
  sec.append(el("div", { class: "row" }, actor, note), el("ul", { class: "todo-list" }, items.map((i) => {
    const btns = ["approve", "reject", "defer"].map((d) => el("button", { type: "button", class: d === "approve" ? "" : "secondary", onclick: () => send(i, d, btns) }, d[0].toUpperCase() + d.slice(1)));
    const spot = el("div", { class: "hint" });
    spots.set(i.text.slice(0, 500), spot);
    return el("li", { class: i.level }, el("span", {}, i.text), " ", ...btns, spot);
  })), status);
  refresh();
  return sec;
}
export function renderStrategy(root, ctx) {
  const p = needPlan(root, ctx, "Strategy control"); if (!p) return;
  const r = p.request || {};
  root.append(table(["Setting", "Value used for this plan"], [["Horizon days", r.days], ["Capacity per line per day (min)", r.cap_min], ["Horizon start", (r.horizon_start || "").slice(0, 10) || "–"], ["Bucket time limit (s)", r.bucket_time_s], ["Sequencing time limit (s)", r.seq_time_s], ["Changeover allowance", r.chg_allowance]], "Settings of the last plan (read only)"),
    el("p", { class: "hint" }, "Change them in the guided setup, Modeling step. Objective weights are fixed by the engine and not editable here."),
    el("button", { type: "button", onclick: () => ctx.go("model") }, "Open the Modeling step"));
}
// Audit text (finding, note, who) is free text: let it wrap instead of forcing a horizontal scroll.
const lateTable = (t) => { t.classList.add("late"); return t; };
const wrapCells = (t) => { t.classList.add("wrap-cells"); return t; };
export function renderAudit(root, ctx) {
  clear(root); root.append(el("h2", {}, "Audit trail"));
  const box = el("div", { "aria-live": "polite" }, loading("Reading the audit trail…"));
  root.append(box);
  ctx.api.audit().then((r) => {
    clear(box);
    if (!r.ok) { box.append(slot("Audit trail", (r.error && r.error.message) || "Not available.")); return; }
    const a = r.data, c = a.chain;
    box.append(el("p", { class: c.ok ? "ok" : "bad" }, c.ok ? `Hash chain intact: ${c.count} entries.` : `Hash chain BROKEN at entry ${c.first_bad_seq}: an earlier entry was changed or removed.`),
      el("p", { class: "hint" }, a.persisted ? "Saved to the file named by BRAIN_AUDIT_LOG." : "Kept in memory only: it is lost when the server stops. Set BRAIN_AUDIT_LOG to a file path to keep it."),
      latestDecisions(a.entries).size ? wrapCells(table(["Finding", "Latest decision", "Entry", "Time (UTC)", "Who (typed)"], [...latestDecisions(a.entries)].map(([f, e]) => [f, e.decision, e.seq, (e.at || "").replace("T", " ").slice(0, 19), e.actor || ""]), "Latest decision per finding")) : "",
      a.entries.length ? wrapCells(table(["#", "Time (UTC)", "Event", "What", "Note", "Who (typed)"], [...a.entries].reverse().map((e) => [e.seq, (e.at || "").replace("T", " ").slice(0, 19), e.kind === "decision" ? `decision: ${e.decision}` : e.kind, e.finding || e.detail || "", e.note || "", e.actor || ""]), "Audit entries, newest first"))
        : empty("No entries yet. Loading data, making a plan and recording decisions will appear here."),
      el("p", { class: "hint" }, a.note));
  });
}
export function renderLines(root, ctx) {
  const p = needPlan(root, ctx, "Lines and machines"); if (!p) return;
  const ls = lineLoads(p);
  root.append(table(["Line", "Days", "Lots", "Minutes used", "Average load %", "Peak load %", "Peak day", "Changeover min"], ls.map((l) => [l.line, l.days, l.lots, fmt(l.totalMin, 0), fmt(l.avgPct, 1), fmt(l.peakPct, 1), l.peakDay, fmt(l.changeoverMin, 0)]), "Measured line load"),
    el("h3", {}, "Line map"), lineMap(p), slot("Machine state, OEE, downtime", "Not in the data: the engine has no machine state and does not support line downtime."));
}
export function renderQuality(root, ctx) {
  clear(root); root.append(el("h2", {}, "Quality and food safety"), slot("Quality and food safety", "The data has no quality, allergen or sanitation records, and the engine does not model them. Clean/CIP cycles are not drawn on the schedule for the same reason."));
}
export function renderForecast(root, ctx) {
  clear(root); root.append(el("h2", {}, "Demand and output"));
  const p = ctx.store.get().plan, d = p ? (p.demands || []) : [];
  if (p) root.append(d.length ? table(["Demand", "Item", "Due day", "Qty", "Covered day", "Late days", "Reason"], d.map((x) => [x.demand, x.item, x.due_day, fmt(x.quantity, 0), x.covered_day ?? "–", x.late_days, x.reason]), "Orders against the plan") : empty("No demand reports."));
  else root.append(empty("No plan yet: the orders-against-plan table appears after a plan exists."), el("button", { type: "button", onclick: () => ctx.go("connect") }, "Start guided setup"));
  const box = el("div", { class: "forecast-box", "aria-live": "polite" }, loading("Measuring the forecast…"));
  root.append(box);
  ctx.api.forecast().then((r) => {
    clear(box);
    if (!r.ok) { box.append(slot("Demand forecast and forecast accuracy", r.status === 409 ? "Load data first. Nothing is computed until data exists." : (r.error && r.error.message) || "Not available.")); return; }
    const f = r.data;
    if (!f.available) { box.append(slot("Demand forecast and forecast accuracy", f.reason)); return; }
    const sm = f.summary;
    box.append(el("section", { class: "card", "aria-label": "Demand forecast" }, el("h3", {}, "Demand forecast (SYNTHETIC history)"),
      el("p", { class: "hint" }, f.history_source),
      sm ? el("div", { class: "summary-grid" }, [["SKUs forecast", sm.skus_computed], ["SKUs not computed", sm.skus_not_computed], ["MAE vs seasonal-naive", sm.improvement_pct === null ? "not computed" : `${fmt(sm.improvement_pct, 1)}% lower`], ["range coverage (measured)", `${fmt(sm.mean_range_coverage * 100, 0)}%`]].map(([n, v]) => el("div", {}, el("b", {}, typeof v === "number" ? fmt(v) : v), el("span", {}, n)))) : el("p", { class: "nd" }, "not computed"),
      table(["SKU", "History weeks", "Next week", "Range (mean ± 1.645 sigma)", "MAE forecast", "MAE seasonal-naive", "Range coverage"], f.rows.map((x) => x.computed ? [x.sku, x.weeks, fmt(x.next_week, 0), `${fmt(x.lower, 0)} to ${fmt(x.upper, 0)}`, fmt(x.mae_forecast, 1), fmt(x.mae_seasonal_naive, 1) + (x.beats_naive ? "" : " (forecast is worse)"), `${fmt(x.range_coverage * 100, 0)}%`] : [x.sku, x.weeks, "not computed", "not computed", "not computed", "not computed", x.reason]), "Forecast per SKU", true),
      el("p", { class: "hint" }, `Accuracy is measured by ${f.origins} rolling-origin back-test steps against the seasonal-naive baseline (same history). It says nothing about real demand: orders in this plant are inputs, and no real history exists here.`)));
  });
}
export function renderProcurement(root, ctx) {
  clear(root); root.append(el("h2", {}, "Procurement"), slot("Material and purchasing", "Material feasibility is NOT checked: the engine's BOM linking is off in this tool. No stock cover, supplier or purchase figures exist."));
}

export function renderBacktest(root, ctx) {
  clear(root); root.append(el("h2", {}, "Back-test: optimizer vs naive planner"));
  const box = el("div", { class: "backtest-box", "aria-live": "polite" }, loading("Reading the stored back-test…"));
  root.append(box);
  ctx.api.backtest().then((r) => {
    clear(box);
    if (!r.ok) { box.append(slot("Back-test", (r.error && r.error.message) || "Not available.")); return; }
    const b = r.data;
    if (!b.available) { box.append(slot("Back-test", b.reason)); return; }
    const sm = b.summary, pr = b.params || {};
    const week = (x) => [x.week + 1, x.seed, fmt(x.opt_changeover_min, 0), fmt(x.naive_changeover_min, 0), fmt(x.opt_late_units, 0), fmt(x.naive_late_units, 0) + (x.naive_late_units > 0 ? " (naive late)" : ""), `${x.opt_problems} / ${x.naive_problems}`];
    box.append(el("section", { class: "card", "aria-label": "Back-test" }, el("h3", {}, "Back-test on SYNTHETIC weekly plants"),
      el("p", { class: "hint" }, b.label),
      el("p", { class: "hint" }, "Naive baseline: " + b.baseline),
      el("p", { class: "hint" }, "Both plans are scored by one validator: " + b.scorer + "."),
      el("div", { class: "summary-grid" }, [["weeks", sm.weeks], ["changeover minutes, optimizer", fmt(sm.opt_changeover_min, 0)], ["changeover minutes, naive", fmt(sm.naive_changeover_min, 0)],
        ["changeover reduction", sm.changeover_reduction_pct === null ? "not computed" : `${fmt(sm.changeover_reduction_pct, 1)}%`],
        ["weeks optimizer had fewer changeovers", `${sm.weeks_optimizer_fewer_changeover} of ${sm.weeks}`],
        ["late units, optimizer / naive", `${fmt(sm.opt_late_units, 0)} / ${fmt(sm.naive_late_units, 0)}`],
        ["weeks the naive plan was late", `${sm.weeks_naive_late} of ${sm.weeks}`]].map(([n, v]) => el("div", {}, el("b", {}, typeof v === "number" ? fmt(v) : v), el("span", {}, n)))),
      table(["Week", "Seed", "Changeover min, optimizer", "Changeover min, naive", "Late units, optimizer", "Late units, naive", "Validator problems (opt / naive)"], b.weeks.map(week), "Back-test per week", true),
      el("p", { class: "hint" }, `Lateness: the naive plan was late in ${sm.weeks_naive_late} of ${sm.weeks} weeks, so the late-units gap comes from ${sm.weeks_naive_late === 1 ? "a single instance" : sm.weeks_naive_late + " instances"}; the changeover reduction is the consistent result. Instances: ${pr.n_lines} lines, ${pr.n_skus} SKUs, ${pr.days} days, utilization ${pr.utilization}; solver time limits ${pr.bucket_time_s} s / ${pr.seq_time_s} s. Code base ${String(b.code_base_sha).slice(0, 7)}. This is a stored result (regenerate with benchmarks/backtest_report.py), on generated plants, not real demand or a real planner.`)));
  });
}
