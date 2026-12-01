import { el, svgEl, clear } from "./dom.js";
import { api as makeApi } from "./api.js";
import { createStore } from "./store.js";
import { renderData } from "./views/data.js";
import { renderPlan } from "./views/plan.js";
import { renderReplan } from "./views/replan.js";
import { renderCapabilities } from "./views/capabilities.js";
import { errorBox } from "./views/common.js";
import { NOTICES } from "./notices.js";

// Each section names the backend capability it is tied to (shown under its label).
const BACKEND = { data: "POST /api/data/* , GET /api/factory", plan: "POST /api/plan , GET /api/plan", replan: "POST /api/replan", capabilities: "GET /api/capabilities" };
const TABS = [["data", "Data", renderData], ["plan", "Plan", renderPlan], ["replan", "Replan", renderReplan], ["capabilities", "Capabilities", renderCapabilities]];

// Faceted hexagon with a small node graph: the product mark (own drawing).
function brandMark() {
  const svg = svgEl("svg", { class: "brand-mark", viewBox: "0 0 48 48", "aria-hidden": "true", focusable: "false" },
    svgEl("defs", {}, svgEl("linearGradient", { id: "bm-g", x1: 0, y1: 0, x2: 1, y2: 1 },
      svgEl("stop", { offset: "0", "stop-color": "#f1dcae" }), svgEl("stop", { offset: "1", "stop-color": "#9c7a3c" }))),
    svgEl("polygon", { points: "24,3 42,13.5 42,34.5 24,45 6,34.5 6,13.5", fill: "rgba(217,185,122,.08)", stroke: "url(#bm-g)", "stroke-width": 1.6 }),
    svgEl("polygon", { points: "24,10 36,17 36,31 24,38 12,31 12,17", fill: "none", stroke: "rgba(241,220,174,.35)", "stroke-width": 1 }),
    svgEl("path", { d: "M24 10 L24 24 L12 31 M24 24 L36 31 M12 17 L24 24 L36 17", fill: "none", stroke: "url(#bm-g)", "stroke-width": 1.2 }),
    svgEl("circle", { cx: 24, cy: 24, r: 3.2, fill: "url(#bm-g)" }));
  return svg;
}

export async function start(rootEl) {
  const api = makeApi(); const store = createStore({ capabilities: [], session: null, plan: null, replanResult: null, tab: "data" });
  const ctx = { api, store, factory: null,
    async refresh() {
      const s = await api.session(); if (s.ok) store.set({ session: s.data });
      ctx.factory = null;
      if (s.ok && s.data.loaded) { const f = await api.factory(); if (f.ok) ctx.factory = f.data; }
      const p = s.ok && s.data.has_plan ? await api.getPlan() : null;
      store.set({ plan: p && p.ok ? p.data : null, replanResult: null });
    },
    go(tab) { store.set({ tab }); } };
  const banner = el("div", { class: "banner", role: "note" }, NOTICES.synthetic.en, el("span", { dir: "rtl", lang: "ar" }, NOTICES.synthetic.ar));
  const tablist = el("nav", { role: "tablist", "aria-label": "Sections", "aria-orientation": "vertical", class: "sidenav" });
  const panel = el("main", { id: "panel", role: "tabpanel", tabindex: "-1", class: "content" });
  const chips = el("div", { class: "chips", "aria-label": "Session state" });
  const top = el("header", { class: "topbar" }, el("div", { class: "brand" }, brandMark(), el("div", {}, el("h1", {}, "The Brain"), el("p", { class: "sub" }, "Planner, local single-user tool. No login, no hosting, no external connection."))), chips);
  const side = el("aside", { class: "sidebar" }, tablist, el("p", { class: "sub side-note" }, "Every section is tied to a backend function. Gap from a returned plan: not computed."));
  clear(rootEl).append(top, banner, el("div", { class: "shell" }, side, panel));

  function draw() {
    const { tab } = store.get();
    clear(tablist); clear(chips);
    const ses = store.get().session || {};
    chips.append(el("span", { class: "chip " + (ses.loaded ? "on" : "off") }, ses.loaded ? "Data loaded" : "No data"), el("span", { class: "chip " + (ses.has_plan ? "on" : "off") }, ses.has_plan ? "Plan ready" : "No plan"), el("span", { class: "chip syn" }, "SYNTHETIC unless you imported your own"));
    TABS.forEach(([id, label], i) => tablist.append(el("button", { role: "tab", id: `tab-${id}`, "aria-selected": String(id === tab), "aria-controls": "panel", tabindex: id === tab ? "0" : "-1", type: "button",
      onclick: () => ctx.go(id),
      onkeydown: (e) => { const d = (e.key === "ArrowRight" || e.key === "ArrowDown") ? 1 : (e.key === "ArrowLeft" || e.key === "ArrowUp") ? -1 : 0; if (!d) return; e.preventDefault(); const n = TABS[(i + d + TABS.length) % TABS.length][0]; ctx.go(n); document.getElementById(`tab-${n}`).focus(); } }, el("span", { class: "nav-label" }, label), el("span", { class: "nav-backend" }, BACKEND[id]))));
    panel.setAttribute("aria-labelledby", `tab-${tab}`);
    (TABS.find((t) => t[0] === tab)[2])(panel, ctx);
  }
  let lastTab = null;
  store.subscribe((s) => { if (s.tab !== lastTab || true) { lastTab = s.tab; draw(); } });
  const caps = await api.capabilities();
  if (!caps.ok) { clear(panel).append(errorBox(caps.error)); return; }
  store.set({ capabilities: caps.data.capabilities });
  await ctx.refresh(); draw();
}
if (typeof document !== "undefined" && document.getElementById("app")) start(document.getElementById("app"));
