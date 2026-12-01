"""Department metrics reported from a returned plan (REPORT ONLY).

None of these is a constraint or an objective term. They are recomputed from
the records and the returned lots, like the replay:
- warehouse space: peak and unit-days of finished-goods stock (units only;
  records carry no pallet/volume data, so no "space" number exists beyond units)
- cash: stock value-days = stock * item cost, only when item cost records are
  non-zero; otherwise "not measured" with the reason. A cash CYCLE needs
  payment terms and receivable dates that the records do not have: not computed.
- purchasing: raw-material quantity needed per day from the recipe lines
  (operation materials with negative quantity) of what is produced that day.
"""

from __future__ import annotations

import math
from datetime import timedelta

_DAY = timedelta(days=1)


def stock_and_purchasing_metrics(factory, plan, inv0: dict | None = None) -> dict:
    inv0 = inv0 or {}
    days = plan.days
    made, recipe = set(), {}
    for op in factory.operations:
        out = [m.item for m in op.materials if m.quantity > 0]
        if not out:
            continue
        made.add(out[0])
        recipe[out[0]] = {m.item: -m.quantity for m in op.materials if m.quantity < 0}
    cost = {i.name: float(i.cost or 0.0) for i in factory.items}
    dem: dict = {}
    for d in factory.demands:
        di = math.ceil((d.due - plan.horizon_start) / _DAY) - 1
        if 0 <= di < days:
            dem.setdefault(d.item, [0.0] * days)[di] += d.quantity
    prod: dict = {}
    for a in plan.assignments:
        if 0 <= a.day < days:
            prod.setdefault(a.sku, [0.0] * days)[a.day] += a.qty
    peak_by_day = [0.0] * days
    unit_days = value_days = 0.0
    for item in sorted(set(dem) | set(prod)):
        s = inv0.get(item, 0.0)
        for t in range(days):
            s += prod.get(item, [0.0] * days)[t] - dem.get(item, [0.0] * days)[t]
            held = max(0.0, s)
            peak_by_day[t] += held
            unit_days += held
            value_days += held * cost.get(item, 0.0)
    raw: dict = {}
    for sku, per_day in prod.items():
        for mat, per_unit in recipe.get(sku, {}).items():
            row = raw.setdefault(mat, [0.0] * days)
            for t in range(days):
                row[t] += per_day[t] * per_unit
    any_cost = any(cost.get(i, 0.0) > 0 for i in set(dem) | set(prod))
    return {
        "warehouse": {"peak_stock_units": max(peak_by_day) if peak_by_day else 0.0,
                      "stock_unit_days": unit_days,
                      "basis": "finished-goods units only (no volume/pallet records)"},
        "cash": ({"stock_value_days": value_days, "basis": "stock x item cost record"}
                 if any_cost else
                 {"stock_value_days": None,
                  "not_measured": "item cost records are zero or absent"}),
        "cash_cycle": {"value": None,
                       "not_computed": "payment terms and receivable dates are not in the records"},
        "purchasing": {"raw_material_units_needed": {m: [round(x, 3) for x in v] for m, v in sorted(raw.items())},
                       "basis": "recipe lines of lots produced per day; supplier lead times not modeled"},
        "label": "report only: not constraints, not objective terms",
    }
