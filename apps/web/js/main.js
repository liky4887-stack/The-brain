import { el, clear } from "./dom.js";
import { api as makeApi } from "./api.js";
import { createStore } from "./store.js";
import { renderData } from "./views/data.js";
import { renderPlan } from "./views/plan.js";
import { renderReplan } from "./views/replan.js";
import { renderCapabilities } from "./views/capabilities.js";
import { errorBox } from "./views/common.js";
import { NOTICES } from "./notices.js";

const TABS = [["data", "Data", renderData], ["plan", "Plan", renderPlan], ["replan", "Replan", renderReplan], ["capabilities", "Capabilities", renderCapabilities]];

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
  const banner = el("div", { class: "banner", role: "note" }, NOTICES.synthetic.en, " ", el("span", { dir: "rtl", lang: "ar" }, NOTICES.synthetic.ar));
  const tablist = el("div", { role: "tablist", "aria-label": "Sections" });
  const panel = el("main", { id: "panel", role: "tabpanel", tabindex: "-1" });
  clear(rootEl).append(el("header", {}, el("h1", {}, "The Brain: planner (local)"), el("p", { class: "sub" }, "Local single-user tool. No login, no hosting, no external connection.")), banner, tablist, panel);

  function draw() {
    const { tab } = store.get();
    clear(tablist);
    TABS.forEach(([id, label], i) => tablist.append(el("button", { role: "tab", id: `tab-${id}`, "aria-selected": String(id === tab), "aria-controls": "panel", tabindex: id === tab ? "0" : "-1", type: "button",
      onclick: () => ctx.go(id),
      onkeydown: (e) => { const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (!d) return; e.preventDefault(); const n = TABS[(i + d + TABS.length) % TABS.length][0]; ctx.go(n); document.getElementById(`tab-${n}`).focus(); } }, label)));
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
