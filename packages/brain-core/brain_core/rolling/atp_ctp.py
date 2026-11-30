"""F2 (docs/COMPETITOR-COMPARISON.md section 18.4): ATP/CTP order promising.

Read-only analysis over a solved bucket plan (`BucketResult.qty`); it
changes no solver input and mutates nothing it is given.

ATP (available-to-promise): the quantity the committed plan can promise
for an item at a due day, netted in due-date order (the same pegging
order why_late uses): cumulative supply (initial inventory plus planned
production) up to the due day minus every existing demand due up to that
day, including demands the plan already covers late. A new order due at
day dd ranks ahead of demands due after dd, so stock the plan holds early
for later demands counts as available to it.

CTP (capable-to-promise): when ATP falls short, the earliest day the
order could be fully covered by also using the eligible lines' free
capacity (free minutes after planned load and the changeover allowance,
at the SKU's recorded rate).

Stated limits (measured structure, not modelled here):
  one rate per SKU (F6 known limit); changeovers enter only through the
  global allowance, no per-lot setup is charged for the inserted order;
  shared material and labour pools are not checked; single-level (F3);
  sequence-level interactions of an inserted lot are not modelled, so a
  "ctp" verdict is a first-feasible day under cumulative netting, not a
  re-optimised plan.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .two_level import _sku_data, due_day

TOL = 1e-6


@dataclass
class Promise:
    item: str
    quantity: float
    due_day: int
    atp: float              # promise-able from the committed plan at the due day
    shortfall: float        # max(0, quantity - atp)
    promise_day: int | None  # earliest day the full quantity can be covered; None = not in window
    status: str             # "atp" | "ctp" | "cannot_promise"
    detail: str


def promise(factory, horizon_start: datetime, days: int, qty: dict,
            cap_min: float, chg_allowance: float, item: str,
            quantity: float, due: datetime,
            inv0: dict | None = None) -> Promise:
    sku = _sku_data(factory)
    inv0 = inv0 or {}
    dd = due_day(due, horizon_start)
    if item not in sku:
        return Promise(item, quantity, dd, 0.0, quantity, None,
                       "cannot_promise",
                       f"no operation produces {item!r}")
    if not 0 <= dd < days:
        return Promise(item, quantity, dd, 0.0, quantity, None,
                       "cannot_promise",
                       f"due day {dd} outside the planned window 0..{days - 1}")

    prod = [0.0] * days
    load: dict[tuple, float] = {}       # (line, day) -> minutes used
    for (s, t, l), q in qty.items():
        if s == item:
            prod[t] += q
        if s in sku:
            load[(l, t)] = load.get((l, t), 0.0) + q / sku[s][0]
    dem = [0.0] * days
    for d in factory.demands:
        if d.item != item:
            continue
        day = due_day(d.due, horizon_start)
        if 0 <= day < days:
            dem[day] += d.quantity

    rate, lines, _ = sku[item]
    cap_eff = cap_min * (1.0 - chg_allowance)
    free_prod = [0.0] * days
    for t in range(days):
        free_prod[t] = sum(max(0.0, cap_eff - load.get((l, t), 0.0))
                           for l in lines) * rate

    sup = inv0.get(item, 0.0)
    need = 0.0
    extra = 0.0
    atp = 0.0
    promise_day = None
    for t in range(days):
        sup += prod[t]
        need += dem[t]
        extra += free_prod[t]
        if t == dd:
            atp = max(0.0, sup - need)
        # stock can only ship what exists; capacity adds new supply
        avail = max(0.0, sup - need) + extra
        if promise_day is None and avail >= quantity - TOL:
            promise_day = t

    shortfall = max(0.0, quantity - atp)
    if atp >= quantity - TOL:
        status, detail = "atp", (f"{atp:.4g} units available at due day "
                                 f"{dd} from the committed plan")
    elif promise_day is not None:
        status = "ctp"
        when = ("on the due day" if promise_day == dd else
                f"on day {promise_day} (due day {dd})")
        detail = (f"shortfall {shortfall:.4g} coverable from free "
                  f"eligible-line capacity; full quantity promise-able "
                  f"{when}")
    else:
        status = "cannot_promise"
        detail = (f"shortfall {shortfall:.4g} exceeds ATP plus all free "
                  f"eligible-line capacity in the window")
    return Promise(item, quantity, dd, atp, shortfall, promise_day,
                   status, detail)
