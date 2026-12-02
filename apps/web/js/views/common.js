import { el } from "../dom.js";
import { NOTICES } from "../notices.js";

export function notice(key, tone = "info") {
  const n = NOTICES[key];
  return el("p", { class: `notice ${tone}`, role: "note" },
    el("span", { lang: "en" }, n.en), " ", el("span", { lang: "ar", dir: "rtl" }, n.ar));
}
export function loading(text = "Working…") {
  return el("div", { class: "state loading", role: "status", "aria-live": "polite" }, text);
}
export function errorBox(error) {
  const fields = Object.entries(error.fields || {});
  return el("div", { class: "state error", role: "alert" },
    el("strong", {}, `${error.kind || "error"}: `), error.message || "Request failed",
    fields.length ? el("ul", {}, fields.map(([k, v]) => el("li", {}, `${k}: ${v}`))) : null);
}
export function empty(text) { return el("div", { class: "state empty" }, text); }
export function field(label, name, value = "", opts = {}) {
  const id = `f-${name}`;
  return el("div", { class: "field" },
    el("label", { for: id }, label),
    opts.textarea
      ? el("textarea", { id, name, rows: opts.rows || 6, "aria-describedby": `${id}-err` }, value)
      : el("input", { id, name, value, type: opts.type || "text", inputmode: opts.inputmode, "aria-describedby": `${id}-err` }),
    el("span", { class: "hint" }, opts.hint || ""),
    el("span", { id: `${id}-err`, class: "field-error", role: "alert" }));
}
export function readForm(form) {
  const out = {};
  for (const e of form.querySelectorAll("input,textarea,select")) out[e.name] = e.value;
  return out;
}
export function showFieldErrors(form, errors) {
  for (const s of form.querySelectorAll(".field-error")) s.textContent = "";
  for (const i of form.querySelectorAll("[aria-invalid]")) i.removeAttribute("aria-invalid");
  let first = null;
  for (const [k, v] of Object.entries(errors || {})) {
    const key = k.replace(/\[.*$/, "");
    const input = form.querySelector(`[name="${key}"]`);
    const slot = form.querySelector(`#f-${key}-err`);
    if (slot) slot.textContent = v;
    if (input) { input.setAttribute("aria-invalid", "true"); first = first || input; }
  }
  if (first) first.focus();
}
export function table(headers, rows, caption, wrapLast = false) {
  return el("div", { class: wrapLast ? "table-wrap full" : "table-wrap", tabindex: "0", role: "region", "aria-label": caption },
    el("table", {}, el("caption", {}, caption),
      el("thead", {}, el("tr", {}, headers.map((h) => el("th", { scope: "col" }, h)))),
      el("tbody", {}, rows.map((r) => el("tr", {}, r.map((c, i) => el("td", wrapLast && i === r.length - 1 ? { class: "wrap" } : {}, c)))))));
}
export function disabledControl(control, state) {
  return el("div", { class: "disabled-control" },
    el("button", { type: "button", disabled: true, "aria-disabled": "true", "data-control": control.id }, control.label),
    el("span", { class: "why" }, state.reason));
}
export const fmt = (v, d = 0) => (v === null || v === undefined || Number.isNaN(v)) ? "–" : Number(v).toLocaleString("en-US", { maximumFractionDigits: d });
