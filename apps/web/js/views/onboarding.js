import { el } from "../dom.js";
import { fmt, table } from "./common.js";
import { modelSummary } from "../derive.js";

// Header-by-header check of a chosen CSV against the server's schema. Pure: text in, rows out.
export function mappingRows(fileName, text, spec) {
  const first = (text || "").replace(/^\uFEFF/, "").split(/\r?\n/, 1)[0] || "";
  const cols = first.split(",").map((c) => c.trim().replace(/^"|"$/g, "")).filter((c) => c !== "");
  const rows = [];
  for (const c of cols) {
    const kind = spec.required.includes(c) ? "required" : spec.optional.includes(c) ? "optional" : null;
    rows.push([fileName, c, kind ? `${spec.table}.${c}` : "(ignored: not in the schema)", kind ? `ok, ${kind}` : "unknown column"]);
  }
  for (const r of spec.required) if (!cols.includes(r)) rows.push([fileName, "(missing)", `${spec.table}.${r}`, "required column absent: import will reject"]);
  return rows;
}

export function mappingView(items) {   // items: [{name, text, spec}]
  const rows = items.flatMap((i) => mappingRows(i.name, i.text, i.spec));
  if (!rows.length) return null;
  const bad = rows.filter((r) => r[3].startsWith("required") || r[3].startsWith("unknown")).length;
  return el("section", { "aria-label": "Field mapping" }, el("h3", {}, "Field mapping and validation"),
    table(["File", "Column in your file", "Goes to", "Check"], rows, "Field mapping"),
    el("p", { class: bad ? "caution" : "ok" }, bad ? `${bad} column(s) need attention before the import.` : "Every column maps to the schema."),
    el("p", { class: "hint" }, "Names are matched exactly as written. This reads only the header line; the server still checks every row."));
}

const STEPS = [["Source", "Demo or CSV files"], ["Ingest", "Tables read"], ["Map and validate", "Findings"], ["Analyse", "Plan and validator"], ["Live", "Ready to use"]];

// Wizard card. State comes only from the session, the factory tables and the plan the server returned.
export function onboardingCard(ctx) {
  const st = ctx.store.get(), sess = st.session || {}, f = ctx.factory, plan = st.plan;
  const done = [!!sess.loaded, !!sess.loaded && !!f, !!sess.loaded && !!f, !!plan, !!plan && plan.problems.length === 0];
  const now = done.findIndex((d) => !d);
  const head = el("ol", { class: "wiz", "aria-label": "Onboarding steps" }, STEPS.map(([t, sub], i) =>
    el("li", { class: done[i] ? "done" : i === now ? "now" : "", "aria-current": i === now ? "step" : null },
      el("span", { class: "dot", "aria-hidden": "true" }, done[i] ? "✓" : String(i + 1)), el("span", {}, t, el("small", {}, sub)))));
  let body;
  if (!sess.loaded || !f) body = el("p", { class: "hint" }, "Load the synthetic demo or choose CSV files below. Each step turns on when the server confirms it.");
  else {
    const tables = [["Items", f.items.total], ["Lines (resources)", f.resources.total], ["Orders (demands)", f.demands.total], ["Inventory rows", f.inventory.total]];
    const max = Math.max(1, ...tables.map(([, n]) => n));
    body = el("div", {}, el("p", { class: "ov-eyebrow" }, "Tables read"),
      el("div", { class: "pull" }, tables.map(([n, v]) => el("div", { class: "pull-row" }, el("span", {}, n), el("b", {}, `${fmt(v)} rows`),
        el("i", { class: "bar", role: "img", "aria-label": `${n}: ${fmt(v)} rows read` }, el("u", { style: `width:${Math.max(4, v / max * 100).toFixed(0)}%` }))))),
      el("p", { class: "hint" }, `Bars are relative to the largest table; every table shown is fully read. ${sess.findings.length} import finding(s).`));
  }
  const live = plan ? (() => { const m = modelSummary(f, sess); return el("div", { class: "live" },
      el("h3", {}, plan.problems.length === 0 ? "Your plan is ready and passed the independent validator" : "Your plan is ready; the validator has findings"),
      el("div", { class: "summary-grid" }, [["rows in tables", m ? m.counts.reduce((a, [, v]) => a + v, 0) : 0], ["tables loaded", 4], ["lots planned", plan.assignments.length], ["validator findings", plan.problems.length]]
        .map(([n, v]) => el("div", {}, el("b", {}, fmt(v)), el("span", {}, n)))),
      el("button", { type: "button", onclick: () => ctx.go("overview") }, "Open the overview")); })() : null;
  return el("section", { class: "card wizard", "aria-label": "Onboarding" }, el("h3", {}, "Onboarding your data"), head, body, live);
}
