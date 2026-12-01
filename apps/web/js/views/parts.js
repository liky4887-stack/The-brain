import { el, svgEl, clear } from "../dom.js";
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

const hue = (s) => { let h = 0; for (const ch of s) h = (h * 131 + ch.charCodeAt(0) * 97) % 360; return h; };

export function ganttChart(tl, opts = {}) {
  const all = ganttModel(tl);
  if (!all.bars.length) return empty("No production assigned.");
  const skus = [...new Set(all.bars.map((b) => b.sku))].sort();
  const holder = el("div", { class: "gantt-body" });
  const sel = (id, label, options) => el("label", { class: "flt", for: id }, label,
    el("select", { id, onchange: () => draw() }, el("option", { value: "" }, "All"), options.map((o) => el("option", { value: String(o) }, String(o)))));
  const fLine = sel("g-line", "Line", all.lines), fSku = sel("g-sku", "SKU", skus), fDay = sel("g-day", "Day", Array.from({ length: all.days }, (_, i) => i));
  const count = el("span", { class: "flt-count", role: "status", "aria-live": "polite" });
  const bar = el("div", { class: "gantt-bar" }, fLine, fSku, fDay,
    el("button", { type: "button", class: "secondary", onclick: () => { for (const f of [fLine, fSku, fDay]) f.querySelector("select").value = ""; draw(); } }, "Clear"), count,
    opts.onExport ? el("button", { type: "button", onclick: opts.onExport }, "Export .xlsx") : null);
  function draw() {
    const l = fLine.querySelector("select").value, k = fSku.querySelector("select").value, d = fDay.querySelector("select").value;
    const bars = all.bars.filter((b) => (!l || b.line === l) && (!k || b.sku === k) && (d === "" || b.day === Number(d)));
    count.textContent = `${bars.length} of ${all.bars.length} lots, ${new Set(bars.map((b) => b.line)).size} line(s)`;
    clear(holder).append(ganttSvg(all, bars, l));
  }
  const wrap = el("div", {}, el("div", { class: "banner", role: "note", "data-gantt-banner": "1" },
      el("strong", {}, "Not a full plan. "), "This chart shows only the lots the solver returned, replayed in minutes. It has no BOM or material check, no shifts and no line downtime."),
    bar, el("div", { class: "chart-wrap" }, holder),
    el("div", { class: "legend" }, el("span", {}, el("i", { style: "background:#e8654f" }), "production run"), el("span", {}, el("i", { class: "chip-c" }, "C"), "changeover (blue chip, one per lot that needs one)"), el("span", {}, "Clean/CIP cycles: not in the data, not drawn")),
    el("p", { class: "hint" }, `Minutes replayed from records and the returned assignments, one lane per line, each day ${fmt(all.cap)} min. Not replayed: ${tl.not_replayed.join(", ")}.`));
  draw();
  return wrap;
}

function ganttSvg(g, bars, lineFilter) {
  const lines = lineFilter ? g.lines.filter((x) => x === lineFilter) : g.lines;
  const L = 90, W = 900, laneH = 40, top = 22, H = top + lines.length * laneH + 6;
  const x = (m) => L + m / g.total * W;
  const svg = svgEl("svg", { width: "100%", viewBox: `0 0 ${L + W + 10} ${H}`, role: "img",
    "aria-label": "Gantt chart: lots per line over the horizon, changeovers shown before each lot" });
  for (let d = 0; d <= g.days; d++) {
    svg.append(svgEl("line", { x1: x(d * g.cap), x2: x(d * g.cap), y1: top - 4, y2: H - 4, stroke: "rgba(15,58,107,.14)", "stroke-width": 1 }));
    if (d < g.days) svg.append(svgEl("text", { class: "t-muted", x: x(d * g.cap) + 3, y: 12, "font-size": 11 }, `day ${d}`));
  }
  lines.forEach((line, i) => {
    const y = top + i * laneH;
    svg.append(svgEl("rect", { x: L, y: y + 2, width: W, height: 34, rx: 8, fill: "rgba(15,58,107,.04)" }), svgEl("text", { x: 0, y: y + 24, "font-size": 12, "font-weight": 600 }, line));
    for (const b of bars.filter((q) => q.line === line)) {
      const w = Math.max(1, x(b.end) - x(b.runStart));
      svg.append(svgEl("rect", { x: x(b.runStart), y: y + 6, width: w, height: 26, rx: 6, fill: `hsl(${6 + hue(b.sku) % 14} ${62 + hue(b.sku) % 14}% ${56 + hue(b.sku) % 10}%)`, stroke: "#fff", "stroke-width": 1 },
        svgEl("title", {}, `${b.sku}: ${fmt(b.qty, 0)} units, day ${b.day}, position ${b.pos}`)));
      if (w > 46) svg.append(svgEl("text", { class: "t-onbar", x: x(b.runStart) + 14, y: y + 23, "font-size": 10 }, b.sku));
      if (b.changeoverMin > 0) {
        const cw = Math.max(14, x(b.runStart) - x(b.chgStart));
        svg.append(svgEl("rect", { x: x(b.runStart) - cw / 2, y: y + 9, width: cw, height: 20, rx: 10, fill: "#2a7fd0", stroke: "#fff", "stroke-width": 1.5 },
            svgEl("title", {}, `changeover ${fmt(b.changeoverMin, 1)} min before ${b.sku}`)),
          svgEl("text", { class: "t-onbar", x: x(b.runStart) - 3.5, y: y + 23, "font-size": 10, "font-weight": 700 }, "C"));
      }
    }
  });
  return svg;
}

// ---- 3D line map ---------------------------------------------------------
// One isometric slab per production line. Slab height and the glowing inlay
// show the line's average load; a tick marks the peak day. It is a SCHEMATIC:
// the data has no plant coordinates, so position means name order only.
const TONES = {
  ok:   { top: ["#7fdccf", "#3fbfb0"], left: "#2a9d90", right: "#1f7d73", glow: "#0e8479" },
  warn: { top: ["#f6c27a", "#e8a24a"], left: "#c98430", right: "#a56a22", glow: "#b86a12" },
  bad:  { top: ["#f4a08f", "#e8654f"], left: "#c94b37", right: "#a63a2a", glow: "#8f2c1e" },
};
export const lineTone = (l) => (l.peakPct >= 95 ? "bad" : l.avgPct >= 70 ? "warn" : "ok");

export function isoLayout(n) {
  // footprint of one slab and the gap between slabs, in world units
  const w = 250, d = 62, gap = 40, k = 0.866;
  const P = (x, y, z = 0) => [(x - y) * k, (x + y) * 0.5 - z];
  const pts = [];
  for (let i = 0; i < n; i++) { const y = i * (d + gap); for (const [px, py] of [[0, y], [w, y], [0, y + d], [w, y + d]]) pts.push(P(px, py, 0), P(px, py, 90)); }
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  return { w, d, gap, P, minX: Math.min(...xs), maxX: Math.max(...xs), minY: Math.min(...ys), maxY: Math.max(...ys) };
}

export function lineMap(plan) {
  const ls = lineLoads(plan);
  if (!ls.length) return empty("No production assigned.");
  const lay = isoLayout(ls.length), { w, d, gap, P } = lay;
  const padX = 34, labelW = 320, padTop = 30, padBottom = 40;
  const x0 = padX - lay.minX + 60;                      // keeps the left floor corner visible
  const y0 = padTop - lay.minY;
  const VW = Math.ceil(x0 + lay.maxX + labelW), VH = Math.ceil(y0 + lay.maxY + padBottom);
  const pt = (x, y, z = 0) => { const [a, b] = P(x, y, z); return [(x0 + a).toFixed(1), (y0 + b).toFixed(1)]; };
  const poly = (arr, attrs) => svgEl("polygon", { points: arr.map((q) => q.join(",")).join(" "), ...attrs });
  const svg = svgEl("svg", { class: "iso", width: "100%", style: `max-width:${VW}px`, viewBox: `0 0 ${VW} ${VH}`, role: "img",
    "aria-label": "Schematic of production lines with their load" });
  const defs = svgEl("defs", {});
  for (const [name, t] of Object.entries(TONES)) {
    const g = svgEl("linearGradient", { id: `iso-top-${name}`, x1: 0, y1: 0, x2: 1, y2: 1 },
      svgEl("stop", { offset: "0", "stop-color": t.top[0] }), svgEl("stop", { offset: "1", "stop-color": t.top[1] }));
    const glow = svgEl("linearGradient", { id: `iso-glow-${name}`, x1: 0, y1: 0, x2: 1, y2: 0 },
      svgEl("stop", { offset: "0", "stop-color": t.glow, "stop-opacity": ".55" }), svgEl("stop", { offset: "1", "stop-color": t.glow }));
    defs.append(g, glow);
  }
  defs.append(svgEl("filter", { id: "iso-blur", x: "-20%", y: "-60%", width: "140%", height: "220%" }, svgEl("feGaussianBlur", { stdDeviation: 4 })),
    svgEl("radialGradient", { id: "iso-floor", cx: "50%", cy: "45%", r: "70%" },
      svgEl("stop", { offset: "0", "stop-color": "#ffffff" }), svgEl("stop", { offset: "1", "stop-color": "#e6edf5" })));
  svg.append(defs);
  // floor plate with a fine grid
  const Y = ls.length * (d + gap) - gap, m = 26;
  svg.append(poly([pt(-m, -m), pt(w + m, -m), pt(w + m, Y + m), pt(-m, Y + m)], { fill: "url(#iso-floor)", stroke: "rgba(16,52,92,.25)", "stroke-width": 1 }));
  for (let gx = 0; gx <= w; gx += 38) svg.append(svgEl("line", { x1: pt(gx, -m)[0], y1: pt(gx, -m)[1], x2: pt(gx, Y + m)[0], y2: pt(gx, Y + m)[1], stroke: "rgba(16,52,92,.07)" }));
  for (let gy = 0; gy <= Y; gy += 38) svg.append(svgEl("line", { x1: pt(-m, gy)[0], y1: pt(-m, gy)[1], x2: pt(w + m, gy)[0], y2: pt(w + m, gy)[1], stroke: "rgba(16,52,92,.07)" }));
  ls.forEach((l, i) => {
    const tone = lineTone(l), t = TONES[tone], y = i * (d + gap);
    const h = 14 + Math.min(100, l.avgPct) * 0.55;
    const g = svgEl("g", { "data-tone": tone });
    // soft shadow on the floor, then the three visible faces
    g.append(poly([pt(6, y + 8), pt(w + 10, y + 8), pt(w + 10, y + d + 14), pt(6, y + d + 14)], { fill: "#0f3a6b", opacity: ".22", filter: "url(#iso-blur)" }),
      poly([pt(0, y + d, 0), pt(w, y + d, 0), pt(w, y + d, h), pt(0, y + d, h)], { fill: t.left }),
      poly([pt(w, y, 0), pt(w, y + d, 0), pt(w, y + d, h), pt(w, y, h)], { fill: t.right }),
      poly([pt(0, y, h), pt(w, y, h), pt(w, y + d, h), pt(0, y + d, h)], { fill: `url(#iso-top-${tone})`, stroke: "rgba(255,255,255,.7)", "stroke-width": 0.8 }));
    // load inlay on the top face: a recessed track and a glowing fill
    const ix = 14, iw = w - 28, iy = y + 20, idp = d - 40, frac = Math.min(1, Math.max(0, l.avgPct / 100));
    g.append(poly([pt(ix, iy, h + 0.4), pt(ix + iw, iy, h + 0.4), pt(ix + iw, iy + idp, h + 0.4), pt(ix, iy + idp, h + 0.4)], { fill: "rgba(15,58,107,.28)" }),
      poly([pt(ix, iy, h + 0.8), pt(ix + iw * frac, iy, h + 0.8), pt(ix + iw * frac, iy + idp, h + 0.8), pt(ix, iy + idp, h + 0.8)], { fill: `url(#iso-glow-${tone})`, class: tone === "bad" ? "iso-pulse" : "" }));
    // one small cube per planned lot (real count, capped at 24 for legibility), set along the slab
    const nCubes = Math.min(24, l.lots), cw = (w - 28) / Math.max(1, nCubes);
    for (let c = 0; c < nCubes; c++) {
      const cx = 14 + c * cw + cw * 0.15, cwid = cw * 0.7, cy = y + 8, cd = 9, ch = 7;
      g.append(poly([pt(cx, cy + cd, h), pt(cx + cwid, cy + cd, h), pt(cx + cwid, cy + cd, h + ch), pt(cx, cy + cd, h + ch)], { fill: "#c94b37" }),
        poly([pt(cx + cwid, cy, h), pt(cx + cwid, cy + cd, h), pt(cx + cwid, cy + cd, h + ch), pt(cx + cwid, cy, h + ch)], { fill: "#a63a2a" }),
        poly([pt(cx, cy, h + ch), pt(cx + cwid, cy, h + ch), pt(cx + cwid, cy + cd, h + ch), pt(cx, cy + cd, h + ch)], { fill: "#f4a08f" }));
    }
    const pk = Math.min(1, Math.max(0, l.peakPct / 100));
    g.append(svgEl("line", { x1: pt(ix + iw * pk, iy - 4, h + 1)[0], y1: pt(ix + iw * pk, iy - 4, h + 1)[1], x2: pt(ix + iw * pk, iy + idp + 4, h + 1)[0], y2: pt(ix + iw * pk, iy + idp + 4, h + 1)[1], stroke: "#0f3a6b", "stroke-width": 1.8, "stroke-linecap": "round" },
      svgEl("title", {}, `peak ${l.peakPct.toFixed(0)} % on day ${l.peakDay}`)));
    // label to the right of the slab
    const [lx, ly] = pt(w, y + d / 2, h / 2);
    g.append(svgEl("line", { x1: Number(lx) + 4, y1: ly, x2: Number(lx) + 22, y2: ly, stroke: "rgba(15,58,107,.4)" }),
      svgEl("text", { class: "iso-name", x: Number(lx) + 28, y: Number(ly) - 4 }, l.line),
      svgEl("text", { class: "iso-meta", x: Number(lx) + 28, y: Number(ly) + 11 }, `avg ${l.avgPct.toFixed(0)} %  ·  peak ${l.peakPct.toFixed(0)} % (day ${l.peakDay})`),
      svgEl("text", { class: "iso-meta", x: Number(lx) + 28, y: Number(ly) + 25 }, `${l.lots} lots  ·  ${fmt(l.changeoverMin, 0)} min changeover  ·  ${l.days} line-days`),
      svgEl("title", {}, `${l.line}: average load ${l.avgPct.toFixed(0)} %, peak ${l.peakPct.toFixed(0)} % (day ${l.peakDay}), ${l.lots} lots, ${fmt(l.changeoverMin, 0)} min changeover, ${l.days} line-days with production`));
    svg.append(g);
  });
  return el("div", {}, el("div", { class: "chart-wrap" }, svg),
    el("p", { class: "hint" }, "Schematic: one slab per line, in name order. The data has no plant coordinates, so this is not a floor plan. Slab height and the glowing bar show average load, one small block per planned lot (up to 24), the light tick marks the peak day. Slab colour: green under 70 % average load, amber from 70 %, red when a day reaches 95 % of the capacity input."));
}
