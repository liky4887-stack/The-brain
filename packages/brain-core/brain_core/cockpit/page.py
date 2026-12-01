"""G9 piece 3: single-page planner cockpit (docs/G9-COCKPIT.md).

One self-contained, dependency-free HTML page (inline CSS + SVG, no
scripts, no network, no external assets) built from the SAME payload the
JSON API serves (`plan_to_dict`, `late_order_report`): KPI cards, an SVG
Gantt, a late-order table, validator findings, and a status badge.

`status_consistency` is passed in by the caller (e.g. from the bucket MIP
result); when it is not given the badge says "not reported", it never
defaults to "ok". Existing cockpit code is untouched.
"""

from __future__ import annotations

from html import escape

from ..records.models import Factory
from ..rolling.two_level import WindowPlan
from .api import _rate, _state_of, late_order_report, plan_to_dict

_PAL = ["#4e79a7", "#f28e2b", "#59a14f", "#b07aa1", "#9c755f", "#76b7b2",
        "#edc948", "#e15759"]

_CSS = """
body{font-family:system-ui,sans-serif;margin:20px;color:#222;max-width:1100px}
h1{font-size:20px;margin:0 0 4px} h2{font-size:15px;margin:22px 0 8px}
.cards{display:flex;gap:10px;flex-wrap:wrap}
.card{border:1px solid #ccd;border-radius:6px;padding:8px 14px;min-width:120px}
.card b{display:block;font-size:20px}.card span{font-size:11px;color:#556}
.b{display:inline-block;padding:3px 10px;border-radius:10px;font-size:12px;color:#fff}
.green{background:#2e7d32}.red{background:#c62828}.gray{background:#757575}
table{border-collapse:collapse;font-size:12px;width:100%}
td,th{border:1px solid #ccd;padding:3px 8px;text-align:left}th{background:#eef}
.note{font-size:11px;color:#556}.ok{color:#2e7d32}.bad{color:#c62828}
"""


def _badge(sc: str | None) -> str:
    if sc is None:
        return ('<span class="b gray">solver status consistency: '
                'not reported</span>')
    if sc == "consistent":
        return ('<span class="b green">solver status consistency: '
                'consistent</span>')
    return ('<span class="b red">solver status consistency: '
            f'{escape(sc)} (plan worse than the solver\'s own bound; '
            'not proven optimal)</span>')


def _gantt(payload: dict, factory: Factory, cap_min: float) -> str:
    scale = 760.0 / max(cap_min, 1.0)
    by: dict[tuple[int, str], list[dict]] = {}
    for a in payload["assignments"]:
        by.setdefault((a["day"], a["line"]), []).append(a)
    colors: dict[str, str] = {}
    parts: list[str] = []
    keys = sorted(by)
    for i, (day, line) in enumerate(keys):
        y = 24 * i + 4
        parts.append(f'<text x="0" y="{y + 14}" font-size="12">'
                     f'day {day} {escape(line)}</text>')
        x = 0.0
        for a in sorted(by[(day, line)], key=lambda a: a["seq_pos"]):
            chg = a["changeover_from_prev_min"] or 0.0
            if chg > 0:
                parts.append(
                    f'<rect x="{110 + x * scale:.1f}" y="{y + 6}" '
                    f'width="{chg * scale:.1f}" height="8" fill="#444">'
                    f'<title>changeover {chg:.0f} min</title></rect>')
                x += chg
            r = _rate(factory, a["sku"]) or 1.0
            w = a["qty"] / r
            fam = (_state_of(factory, a["sku"]) or "?").split("-")[0]
            col = colors.setdefault(fam, _PAL[len(colors) % len(_PAL)])
            parts.append(
                f'<rect x="{110 + x * scale:.1f}" y="{y}" '
                f'width="{max(w * scale, 1.0):.1f}" height="18" '
                f'fill="{col}" stroke="#fff" stroke-width="1"><title>{escape(a["sku"])}: '
                f'{a["qty"]:.0f} units, {w:.0f} min</title></rect>')
            x += w
    h = 24 * len(keys) + 30
    legend = "".join(
        f'<rect x="{110 + j * 120}" y="{h - 18}" width="12" height="12" '
        f'fill="{c}"/><text x="{128 + j * 120}" y="{h - 8}" font-size="11">'
        f'{escape(f)}</text>' for j, (f, c) in enumerate(colors.items()))
    return (f'<svg width="900" height="{h}" role="img" '
            'aria-label="Gantt: one row per day and line" '
            f'xmlns="http://www.w3.org/2000/svg">{"".join(parts)}{legend}'
            '</svg>')


def render_cockpit_html(factory: Factory, plan: WindowPlan, cap_min: float,
                        status_consistency: str | None = None,
                        data_label: str = "unlabelled data") -> str:
    """The cockpit page. `data_label` is shown in the header so a demo can
    never be mistaken for real plant data."""
    payload = plan_to_dict(factory, plan, cap_min)
    late = late_order_report(factory, plan, cap_min)
    k = payload["kpis"]
    cards = [("setups", k.get("setups", 0), "{:.0f}"),
             ("changeover min", k.get("changeover_minutes", 0), "{:.0f}"),
             ("backlog units (end)", k.get("backlog_units_end", 0), "{:.0f}"),
             ("backlog unit-days", k.get("backlog_unit_days", 0), "{:.0f}"),
             ("late SKUs", late["total_late_skus"], "{:.0f}"),
             ("findings", len(payload["problems"]), "{:.0f}")]
    cards_html = "".join(
        f'<div class="card"><b>{fmt.format(v)}</b><span>{escape(n)}</span></div>'
        for n, v, fmt in cards)
    rows = "".join(
        f"<tr><td>{escape(s['sku'])}</td><td>{s['day']}</td>"
        f"<td>{s['shortfall_units']:.0f}</td>"
        f"<td>{escape(', '.join(o['name'] for o in s['demands']))}</td></tr>"
        for s in late["late_skus"])
    late_html = (
        "<table><tr><th>SKU</th><th>first late day</th><th>shortfall units"
        f"</th><th>demands behind it</th></tr>{rows}</table>"
        if rows else '<p class="ok">No late SKU in this plan (recomputed '
        'from the returned assignments).</p>')
    probs = payload["problems"]
    prob_html = ("<ul>" + "".join(f"<li class='bad'>{escape(p)}</li>"
                                  for p in probs) + "</ul>"
                 if probs else '<p class="ok">Independent validator: no '
                 'findings.</p>')
    return (
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>"
        "<title>The-brain planner cockpit</title>"
        f"<style>{_CSS}</style></head><body>"
        "<h1>Planner cockpit</h1>"
        f"<div class='note'>Data: {escape(data_label)} | plan status: "
        f"{escape(str(payload['status']))} | {payload['days']} days</div>"
        f"<p>{_badge(status_consistency)}</p>"
        f"<div class='cards'>{cards_html}</div>"
        f"<h2>Gantt (production and changeover minutes per day and line)</h2>"
        f"{_gantt(payload, factory, cap_min)}"
        f"<h2>Late orders</h2>{late_html}"
        f"<h2>Validator findings</h2>{prob_html}"
        "<p class='note'>All numbers are recomputed from the records and the "
        "returned assignments, not read from solver internals.</p>"
        "</body></html>")
