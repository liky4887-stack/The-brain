import { el, clear } from "../dom.js";
import { controlState, CONTROLS } from "../features.js";
import { inspectCsvText, modelSummary } from "../derive.js";
import { summaryCard } from "./parts.js";
import { onboardingCard, mappingView } from "./onboarding.js";
import { notice, loading, errorBox, empty, field, readForm, showFieldErrors, table, disabledControl, fmt } from "./common.js";

const ctl = (id) => CONTROLS.find((c) => c.id === id);

async function readFiles(fileList) {
  const out = {};
  for (const f of fileList) out[f.name] = await f.text();
  return out;
}

export function renderData(root, ctx) {
  const { api, store } = ctx; const st = store.get();
  clear(root);
  root.append(el("h2", {}, "Data"), notice("synthetic"));
  const msg = el("div", { class: "messages", "aria-live": "polite" });

  const demoState = controlState(ctl("load-demo"), st.capabilities);
  const demoForm = el("form", { class: "card", novalidate: true },
    el("h3", {}, "Synthetic demo plant"),
    field("Seed", "seed", "3", { inputmode: "numeric" }), field("Lines (1-6)", "n_lines", "2", { inputmode: "numeric" }),
    field("SKUs (2-60)", "n_skus", "12", { inputmode: "numeric" }), field("Days (2-14)", "days", "6", { inputmode: "numeric" }),
    field("Utilization (0.1-0.9)", "utilization", "0.5", { inputmode: "decimal" }),
    demoState.enabled ? el("button", { type: "submit" }, "Load synthetic demo") : disabledControl(ctl("load-demo"), demoState));
  demoForm.addEventListener("submit", async (e) => {
    e.preventDefault(); clear(msg).append(loading("Generating demo plant…"));
    const raw = readForm(demoForm); const body = {};
    for (const [k, v] of Object.entries(raw)) body[k] = Number(v);
    const r = await api.loadDemo(body);
    clear(msg);
    if (!r.ok) { showFieldErrors(demoForm, r.error.fields); msg.append(errorBox(r.error)); return; }
    showFieldErrors(demoForm, {});
    await ctx.refresh(); ctx.go("model");
  });

  const csvState = controlState(ctl("import-csv"), st.capabilities);
  const imported = st.session && st.session.loaded && st.session.source === "CSV import";
  const stepsEl = el("ol", { class: "stepper", "aria-label": "CSV import steps" });
  const checkBox = el("div", { class: "messages", "aria-live": "polite" });
  let schema = null;
  const drawSteps = (n) => { clear(stepsEl); ["Choose files", "Check file names", "Import", "Review findings", "Make plan"].forEach((t, i) =>
    stepsEl.append(el("li", { class: i < n ? "done" : i === n ? "now" : "" }, el("b", {}, `Step ${i + 1}`), i < n ? el("span", { class: "tick" }, "✓ ") : null, t))); };
  drawSteps(imported ? 4 : 0);
  const csvForm = el("form", { class: "card", novalidate: true },
    el("h3", {}, "Import CSV files"),
    el("p", { class: "hint" }, "CSV only. Choose the table files (items.csv, resources.csv, demands.csv, …). Bad rows become findings; nothing is silently fixed."),
    stepsEl,
    el("div", { class: "field" }, el("label", { for: "csv-files" }, "CSV files"),
      el("input", { id: "csv-files", type: "file", name: "csvfiles", multiple: true, accept: ".csv",
        onchange: async (e) => {
          clear(checkBox); const names = [...e.target.files].map((f) => f.name);
          if (!names.length) { drawSteps(0); return; }
          if (!schema) { const r = await api.csvSchema(); if (r.ok) schema = r.data; }
          if (!schema) { checkBox.append(errorBox({ kind: "network", message: "Could not read the file schema from the server.", fields: {} })); return; }
          const known = new Map(schema.files.map((f) => [f.file, f]));
          const bad = names.filter((n) => !known.has(n));
          checkBox.append(el("p", { class: bad.length ? "bad" : "ok" }, bad.length ? `Not a known file name: ${bad.join(", ")}. The server will reject the import.` : `All ${names.length} file name(s) match the schema.`),
            el("ul", {}, names.filter((n) => known.has(n)).map((n) => el("li", {}, `${n}: required columns ${known.get(n).required.join(", ")}`))));
          const warns = []; const mapItems = [];
          for (const f of e.target.files) if (known.has(f.name)) { const txt = await f.text(); warns.push(...inspectCsvText(f.name, txt)); mapItems.push({ name: f.name, text: txt, spec: known.get(f.name) }); }
          const mv = mappingView(mapItems); if (mv) checkBox.append(mv);
          if (warns.length) checkBox.append(el("ul", { class: "findings" }, warns.map((x) => el("li", { class: "caution" }, x))), el("p", { class: "hint" }, "These are warnings from a local look at the files. The server still checks every row on import."));
          drawSteps(bad.length ? 1 : 2);
        } })),
    checkBox,
    csvState.enabled ? el("button", { type: "submit" }, "Import CSV") : disabledControl(ctl("import-csv"), csvState));
  csvForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const files = csvForm.querySelector("#csv-files").files;
    if (!files.length) { clear(msg).append(errorBox({ kind: "invalid_input", message: "Choose at least one CSV file.", fields: {} })); return; }
    clear(msg).append(loading("Importing…"));
    const r = await api.loadCsv(await readFiles(files)); clear(msg);
    if (!r.ok) { msg.append(errorBox(r.error)); return; }
    await ctx.refresh();
  });

  const jsonState = controlState(ctl("import-json"), st.capabilities);
  const jsonForm = el("form", { class: "card", novalidate: true },
    el("h3", {}, "Import JSON tables"),
    field("JSON: {\"items\": [{…}], \"demands\": [{…}]}", "json", "", { textarea: true, rows: 6, hint: "Same table and column names as the CSV schema. Not an Odoo/SAP field mapping." }),
    jsonState.enabled ? el("button", { type: "submit" }, "Import JSON") : disabledControl(ctl("import-json"), jsonState));
  jsonForm.addEventListener("submit", async (e) => {
    e.preventDefault(); let tables;
    try { tables = JSON.parse(readForm(jsonForm).json); }
    catch { showFieldErrors(jsonForm, { json: "not valid JSON" }); return; }
    if (tables === null || typeof tables !== "object" || Array.isArray(tables)) { showFieldErrors(jsonForm, { json: "expected an object {table: [rows]}" }); return; }
    showFieldErrors(jsonForm, {}); clear(msg).append(loading("Importing…"));
    const r = await api.loadJson(tables); clear(msg);
    if (!r.ok) { msg.append(errorBox(r.error)); return; }
    await ctx.refresh();
  });

  const restState = controlState(ctl("rest-connector"), st.capabilities);
  const erpState = controlState(ctl("erp-connector"), st.capabilities);
  const conn = el("div", { class: "card" }, el("h3", {}, "Connectors that need an account"),
    notice("needsAccount", "warn"), disabledControl(ctl("rest-connector"), restState), disabledControl(ctl("erp-connector"), erpState));

  root.append(onboardingCard(ctx), el("div", { class: "grid" }, demoForm, csvForm, conn), el("details", { class: "adv" }, el("summary", {}, "Advanced: JSON import (not the main path)"), jsonForm), msg);
  const sess = st.session;
  if (sess && sess.loaded) {
    if (ctx.factory) { const ms = modelSummary(ctx.factory, sess);
      root.append(el("section", { class: "card ready", "aria-label": "Data ready" }, el("h3", {}, "Data is ready"),
        el("div", { class: "summary-grid" }, ms.counts.map(([n, v]) => el("div", {}, el("b", {}, fmt(v)), el("span", {}, n)))),
        el("p", { class: "hint" }, `Source: ${sess.source}. ${ms.importFindings} import finding(s).`),
        el("button", { type: "button", onclick: () => ctx.go("model") }, "Open the plan"))); }
    root.append(el("h3", {}, "Current data"),
      el("p", {}, `Source: ${sess.source}`),
      sess.synthetic ? el("p", { class: "badge synthetic" }, "SYNTHETIC") : null,
      sess.data_quality_score != null ? el("p", {}, `Data-quality score: ${fmt(sess.data_quality_score, 1)} (rows read ${fmt(sess.rows_read)}, kept ${fmt(sess.rows_kept)}). The score summarises the findings; read them.`) : null);
    if (ctx.factory) root.append(summaryCard(ctx.factory, sess));
    if (sess.findings.length) root.append(table(["Severity", "Code", "Table", "Row", "Detail"], sess.findings.map((f) => [f.severity, f.code, f.table, f.row, f.detail]), "Import findings"));
    const fr = ctx.factory;
    if (fr) {
      const sec = (title, d, cols, map) => [el("h3", {}, `${title} (${fmt(d.total)}${d.total > d.shown ? `, first ${fmt(d.shown)} shown` : ""})`),
        d.total ? table(cols, d.rows.map(map), title) : empty(`No ${title.toLowerCase()} in the data.`)];
      root.append(...sec("Items", fr.items, ["Name", "Unit", "Cost"], (r) => [r.name, r.unit || "(undeclared)", r.cost]),
        ...sec("Resources (lines)", fr.resources, ["Name", "Location", "Efficiency", "Max concurrent", "Setup matrix", "Calendar"], (r) => [r.name, r.location || "–", r.efficiency, r.maximum, r.setup_matrix || "–", r.calendar || "–"]),
        ...sec("Demands (orders)", fr.demands, ["Name", "Item", "Due", "Quantity", "Priority"], (r) => [r.name, r.item, r.due, fmt(r.quantity, 2), r.priority]),
        ...sec("Inventory (on hand)", fr.inventory, ["Item", "Location", "On hand", "Min", "Max"], (r) => [r.item, r.location, fmt(r.onhand, 2), fmt(r.minimum, 2), r.maximum ?? "–"]),
        el("p", { class: "hint" }, fr.note));
    }
  } else root.append(empty("No data loaded yet. Load the synthetic demo or import files."));
}
