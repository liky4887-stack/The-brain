import { el, clear } from "../dom.js";
import { controlState, CONTROLS } from "../features.js";
import { validateReplanForm } from "../validate.js";
import { notice, loading, errorBox, empty, field, readForm, showFieldErrors, table, disabledControl, fmt } from "./common.js";
import { solverBlock } from "./plan.js";
import { adherence } from "../derive.js";

const ctl = (id) => CONTROLS.find((c) => c.id === id);

export function renderReplan(root, ctx) {
  const { api, store } = ctx; const st = store.get();
  clear(root); root.append(el("h2", {}, "Replan"), notice("replan", "warn"), notice("downtime", "warn"));
  if (!st.plan) { root.append(empty("Make a plan first (the Modeling step): replan continues from a planned horizon.")); return; }
  const req = st.plan.request; const state = controlState(ctl("run-replan"), st.capabilities);
  const msg = el("div", { class: "messages", "aria-live": "polite" });
  const form = el("form", { class: "card", novalidate: true },
    el("h3", {}, "Actual production so far"),
    field("Replan from day (as_of_day, 1+)", "as_of_day", "2", { inputmode: "numeric", hint: "Actuals must be for days before this." }),
    field("Replan window, days", "window_days", String(Math.max(1, req.days - 2)), { inputmode: "numeric" }),
    field("Capacity per line per day, minutes", "cap_min", String(req.cap_min), { inputmode: "decimal" }),
    field("Actuals: one line per sku,day,qty", "actuals", "", { textarea: true, rows: 6, hint: "Quantities actually produced (day = absolute day index). Production quantity only; no downtime." }),
    el("button", { type: "button", class: "secondary", onclick: () => {
      const per = {}; for (const a of st.plan.assignments) per[`${a.sku},${a.day}`] = (per[`${a.sku},${a.day}`] || 0) + a.qty;
      const asOf = Number(form.querySelector("#f-as_of_day").value) || 2;
      form.querySelector("#f-actuals").value = Object.entries(per).filter(([k]) => Number(k.split(",")[1]) < asOf).map(([k, q]) => `${k},${(q * 0.5).toFixed(2)}`).join("\n");
    } }, "Fill with 50% of the planned quantities (test scenario)"),
    state.enabled ? el("button", { type: "submit" }, "Replan") : disabledControl(ctl("run-replan"), state));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const v = validateReplanForm(readForm(form), req.days); showFieldErrors(form, v.errors);
    if (!v.ok) return;
    clear(msg).append(loading("Replanning…"));
    const r = await api.replan(v.value); clear(msg);
    if (!r.ok) { showFieldErrors(form, r.error.fields); msg.append(errorBox(r.error)); return; }
    store.set({ replanResult: r.data, replanActualsText: form.querySelector("#f-actuals").value, replanAsOf: Number(form.querySelector("#f-as_of_day").value) || 2 });
    renderReplan(root, ctx);
  });
  root.append(form, msg);
  const r = st.replanResult; if (!r) { root.append(empty("No replan yet.")); return; }
  root.append(solverBlock(r.solver, "Replan solver status"));
  const adh = adherence(st.plan, st.replanActualsText || "", st.replanAsOf || 2);
  if (adh) root.append(el("p", { class: "hint" },
    `Schedule adherence from the actuals you entered: ${fmt(adh.actual_units, 0)} of ${fmt(adh.planned_units, 0)} planned units for days before day ${st.replanAsOf || 2}` +
    (adh.pct === null ? " (no planned units in those days)." : ` (${adh.pct}%). ${adh.lots_matched} of ${adh.lots_total} planned sku-day lots met or exceeded. Measured on your typed actuals, not on live line data.`)));
  const o = r.outcome_with_replan, k = r.outcome_keep_old_plan;
  root.append(table(["Measure", "With replan", "Keeping the old plan"],
    [["Backlog units at end", fmt(o.backlog_units_end), fmt(k.backlog_units_end)], ["Backlog unit-days", fmt(o.backlog_unit_days), fmt(k.backlog_unit_days)], ["Early unit-days", fmt(o.early_unit_days), fmt(k.early_unit_days)]],
    "Outcome comparison (same stock walk and the same actuals; naive shifting not shown here)"),
    el("p", { class: "hint" }, r.note),
    el("h3", {}, "Independent validation of the replan"),
    [...r.problems, ...r.validator_problems].length ? el("ul", {}, [...r.problems, ...r.validator_problems].map((x) => el("li", { class: "bad" }, x))) : el("p", { class: "ok" }, "No findings."),
    el("h3", {}, "Opening state used"),
    table(["SKU", "Opening stock", "Opening backlog"], [...new Set([...Object.keys(r.opening_inventory), ...Object.keys(r.opening_backlog)])].map((s) => [s, fmt(r.opening_inventory[s] || 0, 1), fmt(r.opening_backlog[s] || 0, 1)]), "Opening inventory and backlog"),
    el("h3", {}, `New lots (${r.assignments.length})`),
    r.assignments.length ? table(["Day", "Line", "Pos", "SKU", "Qty", "Changeover min"], r.assignments.map((a) => [a.day, a.line, a.seq_pos, a.sku, fmt(a.qty, 1), fmt(a.changeover_from_prev_min, 0)]), "Replanned lots") : empty("No lots."));
}
