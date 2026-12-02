import { el, clear } from "../dom.js";
import { lineLoads, needsYou } from "../derive.js";
import { lineMap, needsYouList } from "./parts.js";
import { empty, fmt, table } from "./common.js";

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
    slot("Approve and apply an intervention", "Approving changes needs a backend and an audit log. Not built: this page only lists what the engine found."));
}
export function renderStrategy(root, ctx) {
  const p = needPlan(root, ctx, "Strategy control"); if (!p) return;
  const r = p.request || {};
  root.append(table(["Setting", "Value used for this plan"], [["Horizon days", r.days], ["Capacity per line per day (min)", r.cap_min], ["Horizon start", (r.horizon_start || "").slice(0, 10) || "–"], ["Bucket time limit (s)", r.bucket_time_s], ["Sequencing time limit (s)", r.seq_time_s], ["Changeover allowance", r.chg_allowance]], "Settings of the last plan (read only)"),
    el("p", { class: "hint" }, "Change them in the guided setup, Modeling step. Objective weights are fixed by the engine and not editable here."),
    el("button", { type: "button", onclick: () => ctx.go("model") }, "Open the Modeling step"));
}
export function renderAudit(root, ctx) {
  clear(root); root.append(el("h2", {}, "Audit trail"), slot("Audit trail", "No events are recorded: this local tool has no login and no stored history. Nothing is invented here."));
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
  const p = needPlan(root, ctx, "Demand and output"); if (!p) return;
  const d = p.demands || [];
  root.append(d.length ? table(["Demand", "Item", "Due day", "Qty", "Covered day", "Late days", "Reason"], d.map((x) => [x.demand, x.item, x.due_day, fmt(x.quantity, 0), x.covered_day ?? "–", x.late_days, x.reason]), "Orders against the plan") : empty("No demand reports."),
    slot("Demand forecast and forecast accuracy", "Orders are given inputs. The engine does not forecast, so there is no forecast and no accuracy figure."));
}
export function renderProcurement(root, ctx) {
  clear(root); root.append(el("h2", {}, "Procurement"), slot("Material and purchasing", "Material feasibility is NOT checked: the engine's BOM linking is off in this tool. No stock cover, supplier or purchase figures exist."));
}
