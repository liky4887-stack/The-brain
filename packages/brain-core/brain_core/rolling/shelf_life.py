"""F1 (docs/COMPETITOR-COMPARISON.md section 18.4): shelf-life analysis.

Read-only analysis of a bucket plan (``BucketResult.qty``); it changes no
solver input. Per SKU, production is pegged to demands first-in first-out
by due day (the same convention as ``why_late``), stock ages in whole
days, and any unit that reaches its SKU's shelf life without being
consumed is reported as expired.

Conventions (documented, not solver facts):
- A unit produced on day t has age 0 on day t. The maximum allowed age is
  the shelf life in days: a unit may be consumed on day t + shelf, and it
  expires at the end of that day if still on hand.
- A demand consumes stock on its due day; demands due before the horizon
  start (initial backlog) consume on day 0; demands due after the window
  end are outside the analysis.
- Consumption at an age above the shelf life cannot occur under these
  conventions, because stock expires at the end of the day it reaches the
  shelf age.
- Initial stock ``inv0`` is treated as age 0 at the horizon start, because
  its true age is not carried by the records.
- Stock on hand at the window end is reported with its age; expiry after
  the window end is outside the analysis.

All reported values are measured facts about the plan under these
conventions, not causes reported by the solver.
"""
from __future__ import annotations

from dataclasses import dataclass

from .two_level import due_day


@dataclass
class SkuShelfReport:
    item: str
    shelf_days: int
    max_age_days: int            # oldest unit consumed, expired or on hand
    expired_units: float         # units that reached shelf age unconsumed
    first_expiry_day: int | None
    end_stock_units: float
    detail: str


def shelf_life(factory, horizon_start, days: int, qty: dict,
               shelf_days: dict, inv0: dict | None = None) -> list[SkuShelfReport]:
    inv0 = inv0 or {}
    prod: dict[str, list[float]] = {}
    for (s, t, _line), q in qty.items():
        if s in shelf_days:
            prod.setdefault(s, [0.0] * days)[t] += q
    dems: dict[str, list] = {}
    for d in factory.demands:
        if d.item not in shelf_days:
            continue
        day = due_day(d.due, horizon_start)
        if day < 0:
            day = 0
        if day < days:
            dems.setdefault(d.item, []).append((day, d.name, d.quantity))
    out = []
    for s, shelf in sorted(shelf_days.items()):
        queue: list[list] = []        # [prod_day, qty] oldest first
        if inv0.get(s, 0.0) > 0:
            queue.append([0, float(inv0[s])])  # documented: age 0 at start
        max_age = 0
        expired = 0.0
        first_exp: int | None = None
        p = prod.get(s, [0.0] * days)
        due = sorted(dems.get(s, []))
        di = 0
        for t in range(days):
            if p[t] > 0:
                queue.append([t, p[t]])
            need = 0.0
            while di < len(due) and due[di][0] <= t:
                need += due[di][2]
                di += 1
            while need > 1e-9 and queue:
                lot = queue[0]
                take = min(lot[1], need)
                age = t - lot[0]
                if age > max_age:
                    max_age = age
                lot[1] -= take
                need -= take
                if lot[1] <= 1e-9:
                    queue.pop(0)
            # end-of-day expiry: age reached the shelf life
            keep = []
            for lot in queue:
                if t - lot[0] >= shelf:
                    expired += lot[1]
                    if first_exp is None:
                        first_exp = t
                    if t - lot[0] > max_age:
                        max_age = t - lot[0]
                else:
                    keep.append(lot)
            queue = keep
        end_stock = sum(lot[1] for lot in queue)
        for lot in queue:
            if days - 1 - lot[0] > max_age:
                max_age = days - 1 - lot[0]
        out.append(SkuShelfReport(
            s, shelf, max_age, expired, first_exp, end_stock,
            f"produced {sum(p):.4g}, consumed {sum(p) + inv0.get(s, 0.0) - expired - end_stock:.4g}"))
    return out
