import { el, svgEl, clear } from "./dom.js";
import { api as makeApi } from "./api.js";
import { createStore } from "./store.js";
import { renderOverview } from "./views/overview.js";
import { connectView, liveView } from "./views/onboarding.js";
import * as PG from "./views/pages.js";
import { renderData } from "./views/data.js";
import { renderPlan } from "./views/plan.js";
import { renderReplan } from "./views/replan.js";
import { renderCapabilities } from "./views/capabilities.js";
import { errorBox } from "./views/common.js";
import { NOTICES } from "./notices.js";

// Each section names the backend capability it is tied to (shown under its label).
const BACKEND = { overview: "read-only view of GET /api/plan", interventions: "from the validator and late list", strategy: "settings of the last plan", audit: "GET /api/audit (hash-chained log)", lines: "measured line load", quality: "no data", forecast: "orders from the plan", backtest: "GET /api/backtest (stored, synthetic)", procurement: "BOM not checked", scheduling: "GET /api/plan/timeline , exports", capabilities: "GET /api/capabilities" };
const ICONS = { overview: "M3 11l9-8 9 8v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z", data: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 4c0 1.7 3.6 3 8 3s8-1.3 8-3m-16 4c0 1.7 3.6 3 8 3s8-1.3 8-3", scheduling: "M4 6h10M4 12h16M4 18h12", replan: "M20 12a8 8 0 1 1-2.4-5.7M20 4v5h-5", capabilities: "M12 3l2.5 5.5L20 9l-4 4 1 6-5-3-5 3 1-6-4-4 5.5-.5z" };
const icon = (id) => svgEl("svg", { class: "nav-ico", viewBox: "0 0 24 24", "aria-hidden": "true", fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round" }, svgEl("path", { d: ICONS[id] || ICONS.scheduling }));
const TABS = [["overview", "Home", renderOverview], ["interventions", "Interventions", PG.renderInterventions], ["strategy", "Strategy control", PG.renderStrategy], ["audit", "Audit trail", PG.renderAudit],
  ["lines", "Lines and machines", PG.renderLines], ["quality", "Quality and food safety", PG.renderQuality], ["scheduling", "Scheduling", (r, c) => renderPlan(r, c, "schedule")],
  ["forecast", "Demand and output", PG.renderForecast], ["backtest", "Back-test", PG.renderBacktest], ["procurement", "Procurement", PG.renderProcurement], ["capabilities", "System limits", renderCapabilities]];
// Guided flow (overlay): the onboarding path. Not a main page.
const FLOW = [["connect", "Connect", connectView], ["data", "Ingest", renderData], ["model", "Modeling and composition", (r, c) => renderPlan(r, c, "model")], ["live", "Live", liveView], ["replan", "Replan", renderReplan]];
const PAGES = TABS.map((t) => t[0]);

// Faceted hexagon with a small node graph: the product mark (own drawing).
function brandMark() {
  const svg = svgEl("svg", { class: "brand-mark", viewBox: "0 0 48 48", "aria-hidden": "true", focusable: "false" },
    svgEl("defs", {}, svgEl("linearGradient", { id: "bm-g", x1: 0, y1: 0, x2: 1, y2: 1 },
      svgEl("stop", { offset: "0", "stop-color": "#f08a73" }), svgEl("stop", { offset: "1", "stop-color": "#0f3a6b" }))),
    svgEl("polygon", { points: "24,3 42,13.5 42,34.5 24,45 6,34.5 6,13.5", fill: "rgba(232,101,79,.08)", stroke: "url(#bm-g)", "stroke-width": 1.6 }),
    svgEl("polygon", { points: "24,10 36,17 36,31 24,38 12,31 12,17", fill: "none", stroke: "rgba(15,58,107,.3)", "stroke-width": 1 }),
    svgEl("path", { d: "M24 10 L24 24 L12 31 M24 24 L36 31 M12 17 L24 24 L36 17", fill: "none", stroke: "url(#bm-g)", "stroke-width": 1.2 }),
    svgEl("circle", { cx: 24, cy: 24, r: 3.2, fill: "url(#bm-g)" }));
  return svg;
}

export async function start(rootEl) {
  const api = makeApi(); const store = createStore({ capabilities: [], session: null, plan: null, replanResult: null, planVersions: [], tab: "overview", flow: null });
  const ctx = { api, store, factory: null,
    async refresh() {
      const s = await api.session(); if (s.ok) store.set({ session: s.data });
      ctx.factory = null;
      if (s.ok && s.data.loaded) { const f = await api.factory(); if (f.ok) ctx.factory = f.data; }
      const p = s.ok && s.data.has_plan ? await api.getPlan() : null;
      store.set({ plan: p && p.ok ? p.data : null, replanResult: null, replanActualsText: null, replanAsOf: null });
    },
    go(tab) { if (PAGES.includes(tab)) store.set({ tab, flow: null }); else store.set({ flow: tab }); },
    closeFlow() { store.set({ flow: null }); } };
  const banner = el("div", { class: "banner", role: "note" }, NOTICES.synthetic.en, el("span", { dir: "rtl", lang: "ar" }, NOTICES.synthetic.ar));
  const tablist = el("nav", { role: "tablist", "aria-label": "Sections", "aria-orientation": "vertical", class: "sidenav" });
  const panel = el("main", { id: "panel", role: "tabpanel", tabindex: "-1", class: "content" });
  const chips = el("div", { class: "chips", "aria-label": "Session state" });
  const top = el("header", { class: "topbar" }, el("div", { class: "brand" }, brandMark(), el("div", {}, el("h1", {}, "The Brain"), el("p", { class: "sub" }, "Planner, local single-user tool. No login, no hosting, no external connection."))), chips);
  const side = el("aside", { class: "sidebar" }, tablist, el("p", { class: "sub side-note" }, "Every section is tied to a backend function. Gap from a returned plan: not computed."));
  const overlay = el("div", { class: "flow-overlay", hidden: true });
  clear(rootEl).append(top, banner, el("div", { class: "shell" }, side, panel), overlay);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && store.get().flow) ctx.closeFlow(); });

  function draw() {
    const { tab, flow } = store.get();
    clear(tablist); clear(chips);
    const ses = { ...(store.get().session || {}) }; if (store.get().plan) ses.has_plan = true;
    chips.append(el("span", { class: "chip " + (ses.loaded ? "on" : "off") }, ses.loaded ? "Data loaded" : "No data"), el("span", { class: "chip " + (ses.has_plan ? "on" : "off") }, ses.has_plan ? "Plan ready" : "No plan"), el("span", { class: "chip syn" }, "SYNTHETIC unless you imported your own"));
    tablist.append(el("button", { type: "button", id: "open-flow", class: "flow-open", onclick: () => ctx.go("connect") }, "Guided setup", el("span", { class: "nav-backend" }, "load data, plan, certify, replan")));
    const GROUPS = { overview: "Main", interventions: "Control", lines: "Operations", scheduling: "Planning", capabilities: "System" };
    TABS.forEach(([id, label], i) => { if (GROUPS[id]) tablist.append(el("p", { class: "nav-group", role: "presentation" }, GROUPS[id])); tablist.append(el("button", { role: "tab", id: `tab-${id}`, "aria-selected": String(id === tab), "aria-controls": "panel", tabindex: id === tab ? "0" : "-1", type: "button",
      onclick: () => ctx.go(id),
      onkeydown: (e) => { const d = (e.key === "ArrowRight" || e.key === "ArrowDown") ? 1 : (e.key === "ArrowLeft" || e.key === "ArrowUp") ? -1 : 0; if (!d) return; e.preventDefault(); const n = TABS[(i + d + TABS.length) % TABS.length][0]; ctx.go(n); document.getElementById(`tab-${n}`).focus(); } }, icon(id), el("span", { class: "nav-label" }, label, id === "overview" && store.get().plan && store.get().plan.problems.length ? el("em", { class: "nav-badge" }, String(store.get().plan.problems.length)) : null), el("span", { class: "nav-backend" }, BACKEND[id]))); });
    panel.setAttribute("aria-labelledby", `tab-${tab}`);
    (TABS.find((t) => t[0] === tab)[2])(panel, ctx);
    clear(overlay);
    overlay.hidden = !flow;
    if (flow) {
      const done = { connect: !!ses.loaded, data: !!ses.loaded, model: !!ses.has_plan, live: !!ses.has_plan, replan: !!store.get().replanResult };
      const body = el("div", { id: "flow-body", class: "flow-body", tabindex: "-1" });
      const steps = el("ol", { class: "journey flow-steps", "aria-label": "Guided steps" }, FLOW.map(([id, label], i) =>
        el("li", { class: done[id] ? "done" : id === flow ? "now" : "" }, el("button", { type: "button", id: `flow-step-${id}`, "aria-current": id === flow ? "step" : null, onclick: () => ctx.go(id) }, el("span", { class: "dot", "aria-hidden": "true" }, done[id] ? "✓" : String(i + 1)), label))));
      overlay.append(el("div", { class: "flow-card", role: "dialog", "aria-modal": "true", "aria-label": "Guided setup" },
        el("div", { class: "flow-head" }, el("h2", {}, "Guided setup"), el("button", { type: "button", class: "secondary", id: "flow-close", onclick: () => ctx.closeFlow() }, "Close")), steps, body));
      (FLOW.find((f) => f[0] === flow)[2])(body, ctx);
    }
  }
  let lastTab = null;
  store.subscribe((s) => { if (s.tab !== lastTab || true) { lastTab = s.tab; draw(); } });
  const caps = await api.capabilities();
  if (!caps.ok) { clear(panel).append(errorBox(caps.error)); return; }
  store.set({ capabilities: caps.data.capabilities });
  await ctx.refresh(); if (!(store.get().session || {}).loaded) store.set({ flow: "connect" }); else draw();
}
if (typeof document !== "undefined" && document.getElementById("app")) start(document.getElementById("app"));
