import { el, svgEl, clear } from "../dom.js";
import { controlState, CONTROLS } from "../features.js";
import { describeSolver, describeGap } from "../status.js";
import { validatePlanForm } from "../validate.js";
import { closeoutState, versionRecord } from "../derive.js";
import { summaryCard, certTable, needsYouList, ganttChart, lineMap } from "./parts.js";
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
  svg.append(svgEl("defs", {}, svgEl("linearGradient", { id: "load-grad", x1: 0, y1: 0, x2: 1, y2: 0 },
    svgEl("stop", { offset: "0", "stop-color": "#13a89a" }), svgEl("stop", { offset: "1", "stop-color": "#0e8479" }))));
  rows.forEach((r, i) => {
    const y = i * 26 + 4; const c = chg[`${r.line}|${r.day}`] || 0;
    svg.append(svgEl("text", { x: 0, y: y + 14, "font-size": 12 }, `day ${r.day} ${r.line}`),
      svgEl("rect", { x: 130, y, width: W, height: 18, rx: 5, fill: "rgba(15,58,107,.08)" }),
      svgEl("rect", { x: 130, y, width: Math.max(0, Math.min(r.load, cap) / cap * W), height: 18, rx: 5, fill: "url(#load-grad)" },
        svgEl("title", {}, `${fmt(r.load, 1)} of ${fmt(cap)} min, changeover ${fmt(c, 1)} min`)),
      svgEl("rect", { x: 130, y, width: Math.min(c, cap) / cap * W, height: 18, rx: 5, fill: "#f2b04a" }),
      svgEl("text", { class: "t-muted", x: 130 + W + 6, y: y + 14, "font-size": 11 }, `${fmt(r.load, 0)} / ${fmt(cap)}`));
  });
  return { svg, rows };
}

export function renderPlan(root, ctx, part = "make") {
  const { api, store } = ctx; const st = store.get();
  clear(root); root.append(el("h2", {}, { make: "Make a plan", model: "Modeling and composition", cert: "Certification", schedule: "Scheduling" }[part]), ...(part === "cert" || part === "model" ? [notice("status")] : []));
  if (!st.session || !st.session.loaded) { root.append(empty("No data yet."), el("button", { type: "button", onclick: () => ctx.go("connect") }, "Start guided setup")); return; }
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
    runState.enabled ? el("button", { type: "submit" }, "Make plan") : disabledControl(ctl("run-plan"), runState));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = validatePlanForm(readForm(form)); showFieldErrors(form, v.errors);
    if (!v.ok) return;
    const btn = form.querySelector("button"); btn.disabled = true;
    clear(msg).append(loading("Solving… this can take up to the time limits you set."));
    const r = await api.plan(v.value); btn.disabled = false; clear(msg);
    if (!r.ok) { showFieldErrors(form, r.error.fields); msg.append(errorBox(r.error)); return; }
    const cur = store.get();
    store.set({ plan: r.data, replanResult: null,
      planVersions: [...(cur.planVersions || []), versionRecord(r.data, (cur.planVersions || []).length + 1, new Date().toISOString())] });
  });
  if (part === "make" || part === "model") root.append(form, msg);
  const p = st.plan;
  if (!p) { root.append(empty("No plan yet."), part === "make" || part === "model" ? null : el("button", { type: "button", onclick: () => ctx.go("model") }, "Make a plan")); return; }
  const k = p.kpis || {};
  const cards = [["Setups", k.setups], ["Changeover min", k.changeover_minutes], ["Backlog units (end)", k.backlog_units_end],
    ["Backlog unit-days", k.backlog_unit_days], ["Late SKUs", p.late.total_late_skus], ["Validator findings", p.problems.length]];
  root.append(el("div", { class: "cards" }, cards.map(([n, v]) => el("div", { class: "kpi" }, el("b", {}, fmt(v)), el("span", {}, n)))));
  if (part === "make") { root.append(el("p", { class: "ok" }, "Plan made."), el("button", { type: "button", onclick: () => ctx.go("cert") }, "Next: check the certification")); return; }
  if (part === "cert" || part === "model") {
  if (part === "model") { const ms = p.solver && p.solver.model_size;
    root.append(el("section", { class: "card", "aria-label": "Model assembly" }, el("h3", {}, "Model assembly"),
      ms ? el("div", { class: "summary-grid" }, [["decision variables", ms.variables], ["integer (setup) variables", ms.integer_variables], ["constraints", ms.constraints]].map(([n, v]) => el("div", {}, el("b", {}, fmt(v)), el("span", {}, n)))) : null,
      el("p", { class: "hint" }, ms ? `Measured on the ${ms.level} as built for this plan (${sess.synthetic ? "SYNTHETIC data" : "loaded data"}). The sequencing models are not counted. Rule counts: not computed (the engine does not return them).` : "Decision variables, constraints and rules: not computed (no model size was returned for this plan)."))); }
  root.append(needsYouList(p, sess), certTable(p), solverBlock(p.solver));
  if (part === "model") {
    const cs = el("p", { class: "hint" }, "Close-out: reading the audit trail…");
    ctx.api.audit().then((r) => {
      const c = r.ok && closeoutState(r.data.entries, p);
      cs.textContent = c ? `Close-out: ${c.decision} recorded (entry ${c.seq}).` : "Close-out: not recorded yet for this plan. The close-out is the last guided step.";
    });
    root.append(el("section", { class: "card", "aria-label": "Wrap-up" }, el("h3", {}, "Wrap-up"), cs,
      el("button", { type: "button", class: "secondary", onclick: () => ctx.go("live") }, "Go to the close-out step")));
  }
  if (ctx.factory) root.append(summaryCard(ctx.factory, sess));
  // validator
  root.append(el("h3", {}, "Independent validator"),
    p.problems.length ? el("ul", { class: "findings" }, p.problems.map((x) => el("li", { class: "bad" }, x)))
      : el("p", { class: "ok" }, "No findings (capacity, changeover and sequencing recomputed from the returned assignments)."),
    el("p", { class: "hint" }, "Material/BOM checks run only if the engine's opt-in BOM linking is on; the UI does not turn it on, so material feasibility is NOT checked here."));
  const { svg, rows } = loadBars(p);
  root.append(el("h3", {}, "Line load (measured minutes)"), rows.length ? el("div", { class: "chart-wrap" }, svg) : empty("No production assigned."),
    el("p", { class: "hint" }, "Amber part = changeover minutes; teal bar = total minutes used against the capacity input."));
  root.append(part === "model" ? el("button", { type: "button", id: "model-next", onclick: () => ctx.go("live") }, "Next: go live") : el("button", { type: "button", onclick: () => ctx.go("replan") }, "Next: replan")); return; }
  root.append(el("h3", {}, "Line map"), lineMap(p));
  const xlsState = controlState(ctl("export-xlsx"), st.capabilities);
  const exportXlsx = xlsState.enabled ? async () => {
    const r = await api.planXlsx(); if (!r.ok) { tlBox.prepend(errorBox(r.error)); return; }
    const a = el("a", { href: URL.createObjectURL(r.data), download: "plan.xlsx" }, "plan.xlsx");
    document.body.append(a); a.click(); a.remove();
  } : null;
  const tlState = controlState(ctl("timeline"), st.capabilities);
  const tlBox = el("div", { class: "messages", "aria-live": "polite" });
  root.append(el("h3", {}, "Gantt with changeovers"), tlBox);
  if (tlState.enabled) api.planTimeline().then((r) => { clear(tlBox); tlBox.append(r.ok ? ganttChart(r.data, { onExport: exportXlsx }) : errorBox(r.error)); });
  else tlBox.append(disabledControl(ctl("timeline"), tlState));
  root.append(el("h3", {}, `Lots in sequence (${p.assignments.length})`),
    p.assignments.length ? table(["Day", "Line", "Pos", "SKU", "Qty", "Changeover min"], p.assignments.map((a) => [a.day, a.line, a.seq_pos, a.sku, fmt(a.qty, 1), fmt(a.changeover_from_prev_min, 0)]), "Planned lots") : empty("No lots."));
  root.append(el("h3", {}, "Late orders"),
    p.late.late_skus.length ? table(["SKU", "First late day", "Shortfall units", "Demands behind it"], p.late.late_skus.map((s) => [s.sku, s.day, fmt(s.shortfall_units, 0), s.demands.map((d) => d.name).join(", ")]), "Late SKUs")
      : el("p", { class: "ok" }, "No late SKU in this plan (recomputed)."));
  const dem = (p.demands || []).filter((d) => d.late_days > 0 || (d.reason && d.reason !== "on_time"));
  root.append(el("h3", {}, "Per-demand lateness reasons"),
    p.demands && p.demands.length ? table(["Demand", "Item", "Due day", "Qty", "Covered day", "Late days", "Reason", "Detail"], p.demands.map((d) => [d.demand, d.item, d.due_day, fmt(d.quantity, 0), d.covered_day ?? "–", d.late_days, d.reason, d.detail]), "Demand reports") : empty("No demand reports."));
  const exp = controlState(ctl("export-lines"), st.capabilities);
  const xl = controlState(ctl("export-xlsx"), st.capabilities);
  const xlMsg = el("div", { class: "messages", "aria-live": "polite" });
  const expMsg = el("div", { class: "messages", "aria-live": "polite" });
  root.append(el("h3", {}, "Export"), exp.enabled ? el("button", { type: "button", onclick: async () => {
    clear(expMsg).append(loading("Checking the plan with the validator…"));
    const r = await api.planLinesCsv(); clear(expMsg);
    if (!r.ok) { expMsg.append(errorBox(r.error)); return; }
    const a = el("a", { href: URL.createObjectURL(new Blob([r.data], { type: "text/csv" })), download: "plan-lines.csv" }, "plan-lines.csv");
    document.body.append(a); a.click(); a.remove(); expMsg.append(el("p", { class: "ok" }, "Validated and downloaded."));
  } }, "Download plan lines (CSV)") : disabledControl(ctl("export-lines"), exp),
    xl.enabled ? el("button", { type: "button", class: "secondary", onclick: async () => {
      clear(xlMsg).append(loading("Checking the plan with the validator…"));
      const r = await api.planXlsx(); clear(xlMsg);
      if (!r.ok) { xlMsg.append(errorBox(r.error)); return; }
      const a = el("a", { href: URL.createObjectURL(r.data), download: "plan.xlsx" }, "plan.xlsx");
      document.body.append(a); a.click(); a.remove(); xlMsg.append(el("p", { class: "ok" }, "Validated and downloaded (sheets: Plan lines, Timeline)."));
    } }, "Download plan (Excel)") : disabledControl(ctl("export-xlsx"), xl), expMsg, xlMsg);
}
