import { el, svgEl } from "../dom.js";
import { table, empty, fmt } from "./common.js";
import { certification, needsYou, ganttModel, lineLoads, modelSummary } from "../derive.js";

export function summaryCard(factory, session) {
  const m = modelSummary(factory, session);
  if (!m) return null;
  return el("section", { class: "card", "aria-label": "Model summary" },
    el("h3", {}, "Model summary", m.synthetic ? el("span", { class: "badge synthetic" }, "SYNTHETIC") : null),
    el("div", { class: "summary-grid" }, m.counts.map(([n, v]) => el("div", {}, el("b", {}, fmt(v)), el("span", {}, n)))),
    el("p", { class: "hint" }, `Source: ${m.source}. Orders due ${m.firstDue ? m.firstDue.slice(0, 10) : "–"} to ${m.lastDue ? m.lastDue.slice(0, 10) : "–"}. ` +
      (m.quality != null ? `Data-quality score ${fmt(m.quality, 1)}; ` : "") + `${m.importFindings} import finding(s). ${m.shown}`));
}

export function certTable(plan) {
  const c = certification(plan);
  const t = table(["Check", "Result", "Where it comes from"], c.rows, "Run certification");
  t.classList.add("cert");
  return el("section", { "aria-label": "Run certification" }, el("h3", {}, "Run certification"), t,
    el("p", { class: c.validatorClean ? "ok" : "bad" }, c.validatorClean ? "Validator: no findings." : "Validator: findings present, see the list below."),
    el("p", { class: "hint" }, c.note));
}

export function needsYouList(plan, session) {
  const items = needsYou(plan, session);
  return el("section", { "aria-label": "Needs you now" }, el("h3", {}, "Needs you now"),
    items.length ? el("ul", { class: "todo-list" }, items.map((i) => el("li", { class: i.level }, el("span", { class: "lvl" }, i.level === "high" ? "act" : "check"), i.text)))
      : el("p", { class: "ok" }, "Nothing needs you now, for the checks this tool runs."),
    el("p", { class: "hint" }, "Built from validator findings, late SKUs, solver status and line load of this plan. It does not know about anything outside the data."));
}

const hue = (s) => { let h = 0; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) % 360; return h; };

export function ganttChart(tl) {
  const g = ganttModel(tl);
  if (!g.bars.length) return empty("No production assigned.");
  const L = 90, W = 900, laneH = 34, top = 22, H = top + g.lines.length * laneH + 6;
  const x = (m) => L + m / g.total * W;
  const svg = svgEl("svg", { width: "100%", viewBox: `0 0 ${L + W + 10} ${H}`, role: "img",
    "aria-label": "Gantt chart: lots per line over the horizon, changeovers shown before each lot" });
  for (let d = 0; d <= g.days; d++) {
    svg.append(svgEl("line", { x1: x(d * g.cap), x2: x(d * g.cap), y1: top - 4, y2: H - 4, stroke: "#c9d1dc", "stroke-width": 1 }));
    if (d < g.days) svg.append(svgEl("text", { x: x(d * g.cap) + 3, y: 12, "font-size": 11, fill: "#5a6472" }, `day ${d}`));
  }
  g.lines.forEach((line, i) => {
    const y = top + i * laneH;
    svg.append(svgEl("text", { x: 0, y: y + 21, "font-size": 12 }, line));
    for (const b of g.bars.filter((q) => q.line === line)) {
      if (b.changeoverMin > 0) svg.append(svgEl("rect", { x: x(b.chgStart), y: y + 4, width: Math.max(1, x(b.runStart) - x(b.chgStart)), height: 24, fill: "#b45309" },
        svgEl("title", {}, `changeover ${fmt(b.changeoverMin, 1)} min before ${b.sku}`)));
      const w = Math.max(1, x(b.end) - x(b.runStart));
      svg.append(svgEl("rect", { x: x(b.runStart), y: y + 4, width: w, height: 24, fill: `hsl(${hue(b.sku)} 45% 42%)`, stroke: "#fff", "stroke-width": 0.5 },
        svgEl("title", {}, `${b.sku}: ${fmt(b.qty, 0)} units, day ${b.day}, position ${b.pos}`)));
      if (w > 46) svg.append(svgEl("text", { x: x(b.runStart) + 3, y: y + 20, "font-size": 10, fill: "#fff" }, b.sku));
    }
  });
  return el("div", {}, el("div", { class: "banner", role: "note", "data-gantt-banner": "1" },
      el("strong", {}, "Not a full plan. "), "This chart shows only the lots the solver returned, replayed in minutes. It has no BOM or material check, no shifts and no line downtime."),
    el("div", { class: "chart-wrap" }, svg),
    el("div", { class: "legend" }, el("span", {}, el("i", { style: "background:#b45309" }), "changeover"), el("span", {}, el("i", { style: "background:#2f6f8f" }), "production run (colour = SKU)")),
    el("p", { class: "hint" }, `Minutes replayed from records and the returned assignments, one lane per line, each day ${fmt(g.cap)} min. Not replayed: ${tl.not_replayed.join(", ")}.`));
}

export function lineMap(plan) {
  const ls = lineLoads(plan);
  if (!ls.length) return empty("No production assigned.");
  const cols = Math.min(3, ls.length), bw = 250, bh = 118, gap = 16;
  const rows = Math.ceil(ls.length / cols);
  const svg = svgEl("svg", { width: "100%", style: `max-width:${cols * 270}px`, viewBox: `0 0 ${cols * (bw + gap)} ${rows * (bh + gap)}`, role: "img",
    "aria-label": "Schematic of production lines with their load" });
  ls.forEach((l, i) => {
    const gx = (i % cols) * (bw + gap), gy = Math.floor(i / cols) * (bh + gap);
    const hot = l.peakPct >= 95, tone = hot ? "#a3243b" : l.avgPct >= 70 ? "#b45309" : "#0f766e";
    svg.append(svgEl("rect", { x: gx, y: gy, width: bw, height: bh, rx: 8, fill: "#fff", stroke: tone, "stroke-width": 2 }),
      svgEl("text", { x: gx + 12, y: gy + 24, "font-size": 15, "font-weight": 600 }, l.line),
      svgEl("text", { x: gx + 12, y: gy + 44, "font-size": 12, fill: "#5a6472" }, `average load ${l.avgPct.toFixed(0)} %, peak ${l.peakPct.toFixed(0)} % (day ${l.peakDay})`),
      svgEl("text", { x: gx + 12, y: gy + 62, "font-size": 12, fill: "#5a6472" }, `${l.lots} lots, ${fmt(l.changeoverMin, 0)} min changeover`),
      svgEl("rect", { x: gx + 12, y: gy + 76, width: bw - 24, height: 14, fill: "#eef2f8" }),
      svgEl("rect", { x: gx + 12, y: gy + 76, width: (bw - 24) * Math.min(1, l.avgPct / 100), height: 14, fill: tone }),
      svgEl("text", { x: gx + 12, y: gy + 108, "font-size": 11, fill: "#5a6472" }, `${l.days} line-days with production`));
  });
  return el("div", {}, el("div", { class: "chart-wrap" }, svg),
    el("p", { class: "hint" }, "Schematic: one box per line, in name order. The data has no plant coordinates, so this is not a floor plan. Box colour: teal under 70 % average load, amber from 70 %, red when a day reaches 95 % of the capacity input."));
}
