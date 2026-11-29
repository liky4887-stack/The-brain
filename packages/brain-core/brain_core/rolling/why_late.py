"""G3 (docs/COMPETITOR-COMPARISON.md): per-demand pegging and "why late".

Read-only analysis of a bucket plan (`BucketResult.qty`); it changes no
solver input. Production of each SKU is pegged to its demands first-in
first-out by due day (the same order the lateness constraint uses), so
each demand gets: the day its last unit is covered, lateness in days, and
facts about eligible-line load on the days up to its due day.

Reason codes are measured facts about the plan, not causes the solver
reported:
  on_time                 covered by its due day.
  eligible_lines_full     late, and every eligible line was at or above
                          capacity on every day up to the due day: capacity
                          is binding in the plan.
  capacity_free_before_due  late although some eligible line had free
                          capacity before the due day: the plan chose a
                          later slot (setup or priority tradeoff; the
                          reason for the choice is NOT determined here).
  not_produced_in_window  no coverage by the end of the window.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .two_level import _sku_data, due_day

TOL = 1e-6


@dataclass
class DemandReport:
    demand: str
    item: str
    due_day: int
    quantity: float
    covered_day: int | None   # day on which cumulative supply covers it
    late_days: int | None     # None when not covered in the window
    reason: str
    detail: str


def why_late(factory, horizon_start: datetime, days: int, qty: dict,
             cap_min: float, chg_allowance: float,
             inv0: dict | None = None) -> list[DemandReport]:
    sku = _sku_data(factory)
    inv0 = inv0 or {}
    cap_eff = cap_min * (1.0 - chg_allowance)
    prod: dict[str, list[float]] = {}
    load: dict[tuple, float] = {}       # (line, day) -> minutes used
    for (s, t, l), q in qty.items():
        prod.setdefault(s, [0.0] * days)[t] += q
        if s in sku:
            load[(l, t)] = load.get((l, t), 0.0) + q / sku[s][0]
    by_sku: dict[str, list] = {}
    for d in factory.demands:
        day = due_day(d.due, horizon_start)
        if 0 <= day < days:
            by_sku.setdefault(d.item, []).append((day, d))
    out = []
    for s, items in by_sku.items():
        items.sort(key=lambda x: (x[0], x[1].name))
        cum_sup, run = [], inv0.get(s, 0.0)
        for t in range(days):
            run += prod.get(s, [0.0] * days)[t]
            cum_sup.append(run)
        need = 0.0
        lines = sku[s][1] if s in sku else []
        for day, d in items:
            need += d.quantity
            cov = next((t for t in range(days)
                        if cum_sup[t] >= need - TOL), None)
            if cov is not None and cov <= day:
                out.append(DemandReport(d.name, s, day, d.quantity, cov,
                                        0, "on_time", ""))
                continue
            if cov is None:
                reason = "not_produced_in_window"
                detail = (f"cumulative supply {cum_sup[-1]:.4g} < "
                          f"cumulative demand {need:.4g}")
            else:
                free = [(l, t) for l in lines for t in range(day + 1)
                        if load.get((l, t), 0.0) < cap_eff - TOL]
                if free:
                    reason = "capacity_free_before_due"
                    detail = (f"{len(free)} eligible line-days with free "
                              "capacity up to the due day; choice not "
                              "determined here")
                else:
                    reason = "eligible_lines_full"
                    detail = (f"all {len(lines)} eligible lines at "
                              f"capacity (>= {cap_eff:.4g} min) on days "
                              f"0..{day}")
            out.append(DemandReport(d.name, s, day, d.quantity, cov,
                                    None if cov is None else cov - day,
                                    reason, detail))
    return sorted(out, key=lambda r: (r.item, r.due_day, r.demand))
