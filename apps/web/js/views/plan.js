import { el, svgEl, clear } from "../dom.js";
import { controlState, CONTROLS } from "../features.js";
import { describeSolver, describeGap } from "../status.js";
import { validatePlanForm } from "../validate.js";
import { notice, loading, errorBox, empty, field, readForm, showFieldErrors, table, disabledControl, fmt } from "./common.js";

const ctl = (id) => CONTROLS.find((c) => c.id === id);

export function solverBlock(solver, title = "Solver status") {
  const d = describeSolver(solver);
  return el("section", { class: `card status ${d.tone}`, "aria-label": title },
    el("h3", {}, title),
    el("p", {}, "Bucket level: ", el("code", {}, d.raw === null ? "(none)" : d.raw)),
    el("p", {}, "Sequencing level: ", el("code", {}, d.sequencing ?? "(none)")),
    el("p", {}, "Consistency check: ", el("code", {}, d.consistency ?? "not reported")),
    gapLines(solver),
    d.cautions.map((c) => el("p", { class: "caution" }, c)));
}

function gapLines(solver) {
  const g = describeGap(solver);
  return [el("p", {}, `${g.computedLabel}: `, el("code", {}, g.computedText)),
    g.reportedText === null ? null : el("p", { class: "caution" }, `${g.reportedLabel}: `, el("code", {}, g.reportedText))];
}

function weightFields(state, last) {
  if (!state.enabled) return el("p", { class: "caution" }, state.reason);
  const lw = (last && last.weights) || {};
  const v = (k) => (lw[k] !== undefined ? String(lw[k]) : "");
  return el("fieldset", {}, el("legend", {}, "Objective weights (optional)"),
    el("p", { class: "hint" }, "Leave empty to use the engine defaults (setup 50, late 1000, early 0.001, energy 0). Only these four existing weights exist. Cash cycle is a reported metric below, not a weight."),
    field("Changeover / setup (default 50)", "w_setup", v("setup"), { inputmode: "decimal" }),
    field("Delivery / lateness (default 1000)", "w_late", v("late"), { inputmode: "decimal" }),
    field("Earliness / stock held (default 0.001)", "w_early", v("early"), { inputmode: "decimal" }),
    field("Energy proxy (default 0)", "w_energy", v("energy"), { inputmode: "decimal" }));
}

export function metricsBlock(plan) {
  const m = plan.reported_metrics; if (!m) return null;
  const used = plan.weights_used || {};
  return el("section", { class: "card", "aria-label": "Weights used and department metrics" },
    el("h3", {}, "Weights used and department metrics (report only)"),
    el("p", {}, plan.weights_are_engine_defaults ? "Weights: engine defaults " : "Weights: user-set ", el("code", {}, JSON.stringify(used))),
    el("p", {}, `Warehouse: peak stock ${fmt(m.warehouse.peak_stock_units)} units, ${fmt(m.warehouse.stock_unit_days)} unit-days (${m.warehouse.basis}).`),
    el("p", {}, m.cash.stock_value_days == null ? `Cash (stock value-days): not measured, ${m.cash.not_measured}.` : `Cash (stock value-days): ${fmt(m.cash.stock_value_days)}.`),
    el("p", {}, `Cash cycle: not computed, ${m.cash_cycle.not_computed}.`),
    el("p", { class: "hint" }, m.label));
}

export function loadBars(plan) {
  // measured line-day minutes (validator recomputed) against the capacity input
  const cap = plan.capacity_minutes_per_line_day;
  const rows = [];
  for (const [line, days] of Object.entries(plan.line_day_load_minutes || {}))
    for (const [day, load] of Object.entries(days)) rows.push({ line, day: Number(day), load });
  rows.sort((a, b) => a.day - b.day || a.line.localeCompare(b.line));
  const chg = {};
  for (const a of plan.assignments) chg[`${a.line}|${a.day}`] = (chg[`${a.line}|${a.day}`] || 0) + (a.changeover_from_prev_min || 0);
  const W = 640, H = rows.length * 26 + 10;
  const svg = svgEl("svg", { width: "100%", viewBox: `0 0 ${W + 320} ${H}`, role: "img",
    "aria-label": "Minutes used per line and day against the capacity input" });
  rows.forEach((r, i) => {
    const y = i * 26 + 4; const c = chg[`${r.line}|${r.day}`] || 0;
    svg.append(svgEl("text", { x: 0, y: y + 14, "font-size": 12 }, `day ${r.day} ${r.line}`),
      svgEl("rect", { x: 130, y, width: W, height: 18, fill: "#eef" }),
      svgEl("rect", { x: 130, y, width: Math.max(0, Math.min(r.load, cap) / cap * W), height: 18, fill: "#4e79a7" },
        svgEl("title", {}, `${fmt(r.load, 1)} of ${fmt(cap)} min, changeover ${fmt(c, 1)} min`)),
      svgEl("rect", { x: 130, y, width: Math.min(c, cap) / cap * W, height: 18, fill: "#333" }),
      svgEl("text", { x: 130 + W + 6, y: y + 14, "font-size": 11 }, `${fmt(r.load, 0)} / ${fmt(cap)}`));
  });
  return { svg, rows };
}

export function renderPlan(root, ctx) {
  const { api, store } = ctx; const st = store.get();
  clear(root); root.append(el("h2", {}, "Plan"), notice("status"));
  if (!st.session || !st.session.loaded) { root.append(empty("Load data first (Data tab).")); return; }
  const sess = st.session;
  const runState = controlState(ctl("run-plan"), st.capabilities);
  const msg = el("div", { class: "messages", "aria-live": "polite" });
  const last = st.plan && st.plan.request;
  const form = el("form", { class: "card", novalidate: true },
    el("h3", {}, "Plan settings"),
    field("Horizon days (1-31)", "days", String(last ? last.days : (sess.synthetic ? 6 : "")), { inputmode: "numeric" }),
    field("Capacity per line per day, minutes", "cap_min", String(last ? last.cap_min : (sess.suggested_cap_min ?? "")), { inputmode: "decimal", hint: sess.suggested_cap_min ? "Suggested by the demo generator." : "Required: the engine plans against this capacity." }),
    field("Horizon start (YYYY-MM-DD)", "horizon_start", (last && last.horizon_start ? last.horizon_start : (sess.horizon_start || "")).slice(0, 10), { hint: sess.synthetic ? "" : "Suggested from the earliest due date minus one day; check it." }),
    field("Bucket time limit, s (default 60)", "bucket_time_s", String(last ? last.bucket_time_s : 60), { inputmode: "decimal" }),
    field("Sequencing time limit, s (default 10)", "seq_time_s", String(last ? last.seq_time_s : 10), { inputmode: "decimal" }),
    field("Changeover allowance (default 0.15)", "chg_allowance", String(last ? last.chg_allowance : 0.15), { inputmode: "decimal" }),
    weightFields(controlState(ctl("weights-input"), st.capabilities), last),
    runState.enabled ? el("button", { type: "submit" }, "Make plan") : disabledControl(ctl("run-plan"), runState));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = validatePlanForm(readForm(form)); showFieldErrors(form, v.errors);
    if (!v.ok) return;
    const btn = form.querySelector("button"); btn.disabled = true;
    clear(msg).append(loading("Solving… this can take up to the time limits you set."));
    const r = await api.plan(v.value); btn.disabled = false; clear(msg);
    if (!r.ok) { showFieldErrors(form, r.error.fields); msg.append(errorBox(r.error)); return; }
    store.set({ plan: r.data, replanResult: null }); renderPlan(root, ctx);
  });
  root.append(form, msg);
  const p = st.plan;
  if (!p) { root.append(empty("No plan yet.")); return; }
  root.append(solverBlock(p.solver), metricsBlock(p));
  const k = p.kpis || {};
  const cards = [["Setups", k.setups], ["Changeover min", k.changeover_minutes], ["Backlog units (end)", k.backlog_units_end],
    ["Backlog unit-days", k.backlog_unit_days], ["Late SKUs", p.late.total_late_skus], ["Validator findings", p.problems.length]];
  root.append(el("div", { class: "cards" }, cards.map(([n, v]) => el("div", { class: "kpi" }, el("b", {}, fmt(v)), el("span", {}, n)))));
  // validator
  root.append(el("h3", {}, "Independent validator"),
    p.problems.length ? el("ul", { class: "findings" }, p.problems.map((x) => el("li", { class: "bad" }, x)))
      : el("p", { class: "ok" }, "No findings (capacity, changeover and sequencing recomputed from the returned assignments)."),
    el("p", { class: "hint" }, "Material/BOM checks run only if the engine's opt-in BOM linking is on; the UI does not turn it on, so material feasibility is NOT checked here."));
  const { svg, rows } = loadBars(p);
  root.append(el("h3", {}, "Line load (measured minutes)"), rows.length ? svg : empty("No production assigned."),
    el("p", { class: "hint" }, "Dark part = changeover minutes; bar = total minutes used against the capacity input."));
  root.append(el("h3", {}, `Lots in sequence (${p.assignments.length})`),
    p.assignments.length ? table(["Day", "Line", "Pos", "SKU", "Qty", "Changeover min"], p.assignments.map((a) => [a.day, a.line, a.seq_pos, a.sku, fmt(a.qty, 1), fmt(a.changeover_from_prev_min, 0)]), "Planned lots") : empty("No lots."));
  root.append(el("h3", {}, "Late orders"),
    p.late.late_skus.length ? table(["SKU", "First late day", "Shortfall units", "Demands behind it"], p.late.late_skus.map((s) => [s.sku, s.day, fmt(s.shortfall_units, 0), s.demands.map((d) => d.name).join(", ")]), "Late SKUs")
      : el("p", { class: "ok" }, "No late SKU in this plan (recomputed)."));
  const dem = (p.demands || []).filter((d) => d.late_days > 0 || (d.reason && d.reason !== "on_time"));
  root.append(el("h3", {}, "Per-demand lateness reasons"),
    p.demands && p.demands.length ? table(["Demand", "Item", "Due day", "Qty", "Covered day", "Late days", "Reason", "Detail"], p.demands.map((d) => [d.demand, d.item, d.due_day, fmt(d.quantity, 0), d.covered_day ?? "–", d.late_days, d.reason, d.detail]), "Demand reports") : empty("No demand reports."));
  const exp = controlState(ctl("export-lines"), st.capabilities);
  const expMsg = el("div", { class: "messages", "aria-live": "polite" });
  root.append(el("h3", {}, "Export"), exp.enabled ? el("button", { type: "button", onclick: async () => {
    clear(expMsg).append(loading("Checking the plan with the validator…"));
    const r = await api.planLinesCsv(); clear(expMsg);
    if (!r.ok) { expMsg.append(errorBox(r.error)); return; }
    const a = el("a", { href: URL.createObjectURL(new Blob([r.data], { type: "text/csv" })), download: "plan-lines.csv" }, "plan-lines.csv");
    document.body.append(a); a.click(); a.remove(); expMsg.append(el("p", { class: "ok" }, "Validated and downloaded."));
  } }, "Download plan lines (CSV)") : disabledControl(ctl("export-lines"), exp), expMsg);
}
