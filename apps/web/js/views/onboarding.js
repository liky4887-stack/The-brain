import { el } from "../dom.js";
import { fmt, table, disabledControl } from "./common.js";
import { controlState, CONTROLS } from "../features.js";
import { modelSummary, closeoutFinding, closeoutState, buildCloseoutCertificate } from "../derive.js";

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
  return el("section", { class: "card wizard", "aria-label": "Onboarding" }, el("h3", {}, "Onboarding your data"), head, body);
}

// First screen of the guided setup: choose a source. Only the sources the server reports as available
// can proceed; the rest are shown, selectable for their note, and never show a "connected" state.
const SOURCES = [
  { id: "upload", name: "Upload files", sub: "CSV tables", cap: "import-csv", glyph: "M12 16V4m0 0-4 4m4-4 4 4M5 20h14" },
  { id: "demo", name: "Synthetic demo", sub: "generated plant", cap: "load-demo", glyph: "M4 17l5-5 4 4 7-8M4 20h16" },
  { id: "rest", name: "REST API", sub: "pull from a URL", cap: "rest-connector", glyph: "M8 8l-4 4 4 4m8-8l4 4-4 4M14 5l-4 14" },
  { id: "erp", name: "Odoo / SAP / MES", sub: "plant systems", cap: "erp-connector", glyph: "M4 5h16v5H4zM4 14h16v5H4z" },
  { id: "db", name: "Database", sub: "SQL read access", cap: null, glyph: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 6c0 1.7 3.6 3 8 3s8-1.3 8-3" },
  { id: "line", name: "Line signals", sub: "OPC UA / MQTT", cap: null, glyph: "M3 12h4l3-8 4 16 3-8h4" },
];
let pickedSource = "upload";
export function connectView(root, ctx) {
  const st = ctx.store.get(); const draw = () => { root.replaceChildren(); connectView(root, ctx); };
  const cur = SOURCES.find((x) => x.id === pickedSource);
  const ctl = cur.cap ? CONTROLS.find((c) => c.id === cur.cap) : null;
  const state = ctl ? controlState(ctl, st.capabilities) : { enabled: false, reason: "Not built: no connector of this kind exists in this tool." };
  const tiles = el("div", { class: "src-grid", role: "group", "aria-label": "Sources" }, SOURCES.map((x) => {
    const ok = x.cap ? controlState(CONTROLS.find((c) => c.id === x.cap), st.capabilities).enabled : false;
    return el("button", { type: "button", id: `src-${x.id}`, class: "src-tile" + (x.id === pickedSource ? " sel" : "") + (ok ? "" : " off"), "aria-pressed": String(x.id === pickedSource),
      onclick: () => { pickedSource = x.id; draw(); } },
      el("span", { class: "src-name" }, x.name), el("span", { class: "src-sub" }, x.sub), el("em", { class: "src-badge" }, ok ? "Available" : "Needs setup"));
  }));
  const panel = el("section", { class: "card conn-panel", "aria-label": "Connection" },
    el("h3", {}, "Connection: " + cur.name),
    state.enabled
      ? [el("p", {}, cur.id === "upload" ? "You choose the table files on the next step. Nothing is uploaded to another service; they are read by the local engine only." : "Generates a labelled SYNTHETIC plant on this machine."),
        el("p", { class: "hint" }, "No credentials are asked or stored. Status: nothing connected, nothing sent anywhere."),
        el("button", { type: "button", id: "src-next", onclick: () => ctx.go("data") }, "Next: ingest and map")]
      : [ctl ? disabledControl(ctl, state) : el("p", { class: "why" }, state.reason),
        el("p", { class: "hint" }, "This source is not connected and not tested live. No credential fields are offered."),
        el("button", { type: "button", id: "src-next", disabled: true, "aria-disabled": "true" }, "Next: ingest and map")]);
  root.append(el("p", { class: "hint" }, "Step 1. Choose where the factory data comes from."), tiles, panel);
}

// Last guided step: the "is live" card. Counts come only from what the server returned.
export function liveView(root, ctx) {
  const st = ctx.store.get(), sess = st.session || {}, f = ctx.factory, plan = st.plan;
  if (!plan) { root.append(el("p", { class: "hint" }, "Not live yet: make a plan in the Modeling step first.")); return; }
  const m = modelSummary(f, sess);
  root.append(el("section", { class: "card wizard live-card", "aria-label": "Live" },
    el("h3", {}, plan.problems.length === 0 ? "Your plan is live and passed the independent validator" : "Your plan is live; the validator has findings"),
    el("div", { class: "summary-grid" }, [["rows in tables", m ? m.counts.reduce((a, [, v]) => a + v, 0) : 0], ["tables loaded", 4], ["lots planned", plan.assignments.length], ["validator findings", plan.problems.length]]
      .map(([n, v]) => el("div", {}, el("b", {}, fmt(v)), el("span", {}, n)))),
    el("p", { class: "hint" }, "Live here means a plan exists in this session and was checked. No connector is streaming data."),
    el("button", { type: "button", id: "open-dash", onclick: () => ctx.go("overview") }, "Open the dashboard"),
    el("button", { type: "button", class: "secondary", onclick: () => ctx.go("scheduling") }, "Open the scheduling view")),
  closeoutSection(plan, ctx));
}

// The flow's wrap-up: a recorded close-out decision on the whole plan, plus the
// downloadable close-out certificate. Records through the same audited decisions
// path as the Interventions page; it changes no plan and calls no solver.
export function closeoutSection(plan, ctx) {
  const status = el("p", { class: "hint", "aria-live": "polite" }, "Reading the audit trail…");
  const stateLine = el("p", { class: "hint" });
  const actor = el("input", { type: "text", maxlength: 80, "aria-label": "Who is closing out (typed label)", placeholder: "Your name (typed, not verified)" });
  const note = el("input", { type: "text", maxlength: 1000, "aria-label": "Close-out note", placeholder: "Note (optional)" });
  const certBtn = el("button", { type: "button", class: "secondary", disabled: true }, "Download close-out certificate (JSON)");
  const sec = el("section", { class: "card", "aria-label": "Close out this plan" },
    el("h3", {}, "Close out this plan"),
    el("p", { class: "hint" }, "The wrap-up of the planning flow: approve, reject or defer the whole plan. This writes one entry to the hash-chained audit trail and changes nothing in the plan. A new plan or a replan needs its own close-out."),
    stateLine, el("div", { class: "row" }, actor, note), status, certBtn,
    el("p", { class: "hint" }, "The certificate gathers only what the engine returned for this plan plus its audit entries. It recomputes nothing."));
  const refresh = () => ctx.api.audit().then((r) => {
    if (!r.ok) { status.textContent = "Audit trail not readable: " + ((r.error && r.error.message) || "unknown error"); return; }
    status.textContent = "";
    const c = closeoutState(r.data.entries, plan);
    stateLine.textContent = c
      ? `Close-out recorded: ${c.decision} (entry ${c.seq}, ${(c.at || "").replace("T", " ").slice(0, 19)} UTC, by ${c.actor || "untyped"})${c.note ? ` - note: ${c.note}` : ""}. Records only: the plan is unchanged.`
      : "No close-out recorded for this plan yet.";
    certBtn.disabled = false;
    certBtn.onclick = () => {
      const cert = buildCloseoutCertificate({ plan, session: ctx.store.get().session,
        auditEntries: r.data.entries, generatedAt: new Date().toISOString() });
      const a = el("a", { href: URL.createObjectURL(new Blob([JSON.stringify(cert, null, 1)], { type: "application/json" })), download: "closeout-certificate.json" }, "closeout-certificate.json");
      document.body.append(a); a.click(); a.remove();
    };
  });
  const btns = ["approve", "reject", "defer"].map((d) => el("button", { type: "button", class: d === "approve" ? "" : "secondary",
    onclick: async () => {
      btns.forEach((b) => { b.disabled = true; });
      const r = await ctx.api.decide({ finding: closeoutFinding(plan), decision: d, note: note.value, actor: actor.value });
      btns.forEach((b) => { b.disabled = false; });
      status.textContent = r.ok ? `Recorded entry ${r.data.seq}: ${d}. The plan is unchanged.`
        : ((r.error && r.error.message) || "Not recorded.") + Object.entries((r.error && r.error.fields) || {}).map(([k, v]) => ` ${k}: ${v}`).join("");
      if (r.ok) refresh();
    } }, d[0].toUpperCase() + d.slice(1)));
  sec.insertBefore(el("div", { class: "row", id: "closeout-btns" }, ...btns), status);
  refresh();
  return sec;
}
