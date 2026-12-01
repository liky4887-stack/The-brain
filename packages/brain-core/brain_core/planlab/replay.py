"""Independent replay simulator for a returned plan.

Written from the factory RECORDS and the returned assignments only. It does
not call validate_window_plan, _daily_walk, _line_day_usage or any solver
code, so agreement with the validator is a real cross-check, not an echo.

What it replays (and what it does not):
- per line and day: lots in seq_pos order from minute 0, an exact matrix
  changeover before each lot except the first, run time = qty * minutes per
  unit. Checks capacity, eligibility, missing changeover rules, unknown SKUs,
  duplicate positions and the recorded changeover minutes.
- per SKU: production lands at the END of its day; each demand is covered
  FIFO by due date from opening stock plus cumulative production. Gives late
  orders (units and days), backlog/early unit-days and backlog at end.
- NOT replayed: BOM/material availability, calendars, line downtime,
  shift patterns, minute-level BOM precedence. Findings are only about what
  is replayed.
"""

from __future__ import annotations

import math
from datetime import timedelta

DAY = timedelta(days=1)
CAP_TOL = 0.05            # same minute tolerance the validator documents
CHG_TOL = 0.5
KPI_REL_TOL = 1e-6


def _records(factory):
    """sku -> (minutes per unit, eligible lines, setup state)."""
    out = {}
    for op in factory.operations:
        made = [m.item for m in op.materials if m.quantity > 0]
        if not made or op.duration_per <= timedelta(0):
            continue
        mpu = op.duration_per.total_seconds() / 60.0
        lines = list(dict.fromkeys(ld.resource for ld in op.loads))
        state = next((ld.setup for ld in op.loads if ld.setup), None)
        out[made[0]] = (mpu, lines, state)
    return out


def _due_index(due, start) -> int:
    """Day d such that start + d days < due <= start + (d+1) days."""
    return math.ceil((due - start) / DAY) - 1


def replay_plan(factory, plan, cap_min: float, inv0: dict | None = None,
                cap_min_by_line: dict | None = None) -> dict:
    sku = _records(factory)
    mtx_of = {m.name: m for m in factory.setup_matrices}
    line_mtx = {r.name: mtx_of.get(r.setup_matrix) for r in factory.resources}
    findings: list[str] = []
    timeline: list[dict] = []
    by_ld: dict = {}
    for a in plan.assignments:
        by_ld.setdefault((a.line, a.day), []).append(a)
    chg_total = 0.0
    prod_total = 0.0
    line_use: dict = {}
    for (line, day), lots in sorted(by_ld.items()):
        lots = sorted(lots, key=lambda a: a.seq_pos)
        clock = 0.0
        prev = None
        seen = set()
        cap = (cap_min_by_line or {}).get(line, cap_min)
        for a in lots:
            if a.seq_pos in seen:
                findings.append(f"{line} day {day}: duplicate position {a.seq_pos}")
            seen.add(a.seq_pos)
            if a.sku not in sku:
                findings.append(f"{line} day {day}: unknown SKU {a.sku}")
                continue
            mpu, lines, state = sku[a.sku]
            if line not in lines:
                findings.append(f"{line} day {day}: {a.sku} not eligible on {line}")
            chg = 0.0
            if prev is not None:
                m = line_mtx.get(line)
                d = m.duration_between(prev, state) if m is not None else None
                if d is None:
                    findings.append(f"{line} day {day}: no changeover rule {prev} -> {state}")
                else:
                    chg = d.total_seconds() / 60.0
                    if abs(chg - a.chg_from_prev_min) > CHG_TOL:
                        findings.append(
                            f"{line} day {day} pos {a.seq_pos}: recorded changeover "
                            f"{a.chg_from_prev_min:.1f} != replayed {chg:.1f}")
            start = clock + chg
            run = a.qty * mpu
            clock = start + run
            chg_total += chg
            prod_total += run
            timeline.append({"line": line, "day": day, "sku": a.sku,
                             "pos": a.seq_pos, "qty": a.qty,
                             "changeover_min": chg,
                             "start_min": start, "end_min": clock})
            prev = state
        line_use[(line, day)] = clock
        if not (clock <= cap + CAP_TOL):
            findings.append(f"{line} day {day}: {clock:.1f} min over capacity {cap:.1f}")
    # stock walk and FIFO coverage
    days = plan.days
    start0 = plan.horizon_start
    dem: dict = {}
    for d in factory.demands:
        di = _due_index(d.due, start0)
        if 0 <= di < days:
            dem.setdefault(d.item, []).append((di, d.due, d.name, d.quantity))
    prod: dict = {}
    for a in plan.assignments:
        if 0 <= a.day < days:
            prod.setdefault(a.sku, [0.0] * days)[a.day] += a.qty
    inv = inv0 or {}
    backlog_ud = early_ud = end_backlog = 0.0
    late_orders = []
    for item in sorted(set(dem) | set(prod)):
        p = prod.get(item, [0.0] * days)
        dd = [0.0] * days
        for di, _, _, q in dem.get(item, []):
            dd[di] += q
        stock = inv.get(item, 0.0)
        for t in range(days):
            stock += p[t] - dd[t]
            if stock < 0:
                backlog_ud += -stock
            else:
                early_ud += stock
        end_backlog += max(0.0, -stock)
        # FIFO: order is covered on the first day cumulative supply >= cumulative demand
        cum_supply = []
        s = inv.get(item, 0.0)
        for t in range(days):
            s += p[t]
            cum_supply.append(s)
        cum_dem = 0.0
        for di, due, name, q in sorted(dem.get(item, []), key=lambda r: (r[1], r[2])):
            cum_dem += q
            cover = next((t for t in range(days) if cum_supply[t] + 1e-9 >= cum_dem), None)
            late_days = None if cover is None else max(0, cover - di)
            if cover is None or (late_days or 0) > 0:
                late_orders.append({"order": name, "item": item, "due_day": di,
                                    "quantity": q,
                                    "covered_day": cover,
                                    "late_days": late_days,
                                    "status": "not covered in window" if cover is None else "late"})
    kpis = {
        "changeover_minutes": chg_total,
        "setups": len({(a.sku, a.day) for a in plan.assignments}),
        "assignments": len(plan.assignments),
        "production_minutes": prod_total,
        "backlog_unit_days": backlog_ud,
        "early_unit_days": early_ud,
        "backlog_units_end": end_backlog,
    }
    cap_default = cap_min
    util = {f"{l}|{d}": u / (cap_min_by_line or {}).get(l, cap_default)
            for (l, d), u in line_use.items()}
    return {"findings": findings, "kpis": kpis, "timeline": timeline,
            "late_orders": late_orders, "line_day_utilisation": util,
            "not_replayed": ["BOM/material availability", "calendars",
                             "line downtime", "minute-level BOM precedence"]}


def crosscheck(replay: dict, validator_kpis: dict, validator_problems: list[str]
               ) -> dict:
    """Compare the replay with validate_window_plan: KPI by KPI, and whether
    both agree there is (or is not) a problem. Disagreement is reported, never
    smoothed over."""
    rows = []
    for k, v in replay["kpis"].items():
        other = validator_kpis.get(k)
        if other is None:
            rows.append({"kpi": k, "replay": v, "validator": None, "match": None})
            continue
        ok = abs(v - other) <= KPI_REL_TOL * max(1.0, abs(v), abs(other))
        rows.append({"kpi": k, "replay": v, "validator": other, "match": ok})
    both_clean = (not replay["findings"]) == (not validator_problems)
    return {"kpi_rows": rows,
            "kpis_all_match": all(r["match"] is not False for r in rows),
            "problem_verdict_agrees": both_clean,
            "replay_findings": len(replay["findings"]),
            "validator_problems": len(validator_problems)}


FAULT_KINDS = ("over_capacity", "unknown_sku", "ineligible_line", "wrong_changeover")
_KIND_MARKERS = (("over_capacity", "over capacity"), ("unknown_sku", "unknown SKU"),
                 ("ineligible_line", "not eligible"),
                 ("wrong_changeover", "recorded changeover"),
                 ("missing_changeover_rule", "no changeover rule"),
                 ("duplicate_position", "duplicate position"))


def fault_events(replay: dict) -> list[dict]:
    """Replay findings as structured events: kind, line, day and the original
    text. Unrecognised text is kept with kind "other", never dropped."""
    import re
    out = []
    for f in replay["findings"]:
        kind = next((k for k, m in _KIND_MARKERS if m in f), "other")
        m = re.match(r"(\S+) day (\d+)", f)
        out.append({"kind": kind, "line": m.group(1) if m else None,
                    "day": int(m.group(2)) if m else None, "text": f})
    return out


def inject_fault(plan, kind: str):
    """Return a copy of a plan with ONE synthetic fault, to test the replay.
    Needs a plan with at least one line-day holding two lots for
    wrong_changeover. Never used on real plans."""
    from dataclasses import replace
    a = list(plan.assignments)
    if kind == "over_capacity":
        a = [replace(x, qty=x.qty * 1000) for x in a]
    elif kind == "unknown_sku":
        a[0] = replace(a[0], sku="NOT-A-SKU")
    elif kind == "ineligible_line":
        a[0] = replace(a[0], line="NOT-A-LINE")
    elif kind == "wrong_changeover":
        groups: dict = {}
        for x in a:
            groups.setdefault((x.line, x.day), []).append(x)
        g = sorted(next(v for v in groups.values() if len(v) > 1), key=lambda x: x.seq_pos)
        i = a.index(g[1])
        a[i] = replace(g[1], chg_from_prev_min=g[1].chg_from_prev_min + 99)
    else:
        raise ValueError(f"kind must be one of {FAULT_KINDS}")
    return replace(plan, assignments=a)
