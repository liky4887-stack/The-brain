"""F7 (docs/COMPETITOR-COMPARISON.md section 18.4): per-order
missing-materials explosion (MRP/CRP-style netting).

Read-only analysis over a committed bucket plan (`BucketResult.qty`);
it changes no solver input and mutates nothing it is given. For every
demand (order) it explodes the ordered quantity through the
multi-level BOM recorded on the factory (bom_explosion.bom_structure),
nets each level against initial stock plus the plan's cumulative
production, and reports exactly what the order is missing: raw items
as missing purchases, produced items as missing planned production.

Netting conventions (documented, deterministic):
  orders are processed in (due day, demand name) order; the same pool
  of stock + planned production is shared, so earlier orders net first
  and no unit is promised twice;
  production on day t counts as available for needs on day t
  (cumulative netting, the same convention atp_ctp and
  explode_demands use); the physical order inside a day is the F3
  day-model's job and is not re-checked here;
  only the NET requirement of a produced item explodes into its
  components (stock covering a level removes the need below it);
  explosion is same-day, no lead-time offset (bom_explosion's stated
  limit, inherited);
  demand due outside the window is reported fully missing at its due
  day and not exploded.

Stated limits: one rate per SKU (F6 known limit); the minutes on a
row are missing/rate at the recorded rate, an order's load, not a
re-plan (CRP in the gap-list sense: the load behind the shortage, not
a re-optimised schedule); cycles are reported, not followed; an
operation producing several items is represented by its first product
(bom_explosion's convention); alternative BOMs are not selected.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from datetime import datetime

from .bom_explosion import bom_structure
from .two_level import _sku_data, due_day

TOL = 1e-6


@dataclass
class ShortageRow:
    order: str          # demand name
    item: str
    need_day: int
    required: float     # gross requirement attributed to this order
    available: float    # supply netted to this order up to need_day
    missing: float      # max(0, required - available)
    kind: str           # "product" | "intermediate" | "raw"
    minutes: float | None  # missing / recorded rate; None for raw


@dataclass
class MrpReport:
    orders: list[str]
    rows: list[ShortageRow]
    cycles: list = field(default_factory=list)
    multi_output: list = field(default_factory=list)
    limits: list = field(default_factory=list)


def _recipes(factory):
    recipes: dict = {}
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        consumed = {m.item: -m.quantity for m in op.materials
                    if m.quantity < 0}
        if produced and consumed:
            recipes[produced[0]] = consumed
    return recipes


def mrp_shortage(factory, horizon_start: datetime, days: int,
                 qty: dict, inv0: dict | None = None) -> MrpReport:
    """Per-order missing materials for a committed bucket plan.

    qty: BucketResult.qty, {(sku, day, line): units}. inv0: initial
    stock per item; None derives it from factory.buffers onhand."""
    bom = bom_structure(factory)
    recipes = _recipes(factory)
    sku = _sku_data(factory)
    if inv0 is None:
        inv0 = {}
        for b in factory.buffers:
            inv0[b.item] = inv0.get(b.item, 0.0) + b.onhand

    prod_by_day: dict[int, list] = {}
    for (s, t, _line), q in qty.items():
        if 0 <= t < days:
            prod_by_day.setdefault(t, []).append((s, q))

    orders = sorted(factory.demands,
                    key=lambda d: (due_day(d.due, horizon_start),
                                   d.name))
    # supply lots per item: stock (day -1) then production by day;
    # consumed FIFO, a lot only serves needs on or after its day
    lots: dict[str, list] = {}
    for item, q in inv0.items():
        if q > TOL:
            lots.setdefault(item, []).append([-1, q])
    for (s, t, _line), q in qty.items():
        if 0 <= t < days and q > TOL:
            lots.setdefault(s, []).append([t, q])
    for item in lots:
        lots[item].sort(key=lambda lot: lot[0])

    # requirement heap: (need day, level, item, seq, order, qty)
    heap: list = []
    late_rows: list[ShortageRow] = []
    seq = 0
    for d in orders:
        dd = due_day(d.due, horizon_start)
        if not 0 <= dd < days:
            kind = ("raw" if d.item not in bom.produces else
                    "product" if bom.levels.get(d.item) == 0 else
                    "intermediate")
            late_rows.append(ShortageRow(
                d.name, d.item, dd, d.quantity, 0.0, d.quantity,
                kind, None))
            continue
        heapq.heappush(heap, (dd, bom.levels.get(d.item, 1 << 30),
                              d.item, seq, d.name, d.quantity))
        seq += 1

    rows: list[ShortageRow] = []
    cycle_set = set(bom.cycles)

    def push(item, day, order, q):
        nonlocal seq
        heapq.heappush(heap, (day, bom.levels.get(item, 1 << 30),
                              item, seq, order, q))
        seq += 1

    while heap:
        day, _, item, _, order, q = heapq.heappop(heap)
        available = 0.0
        ilots = lots.get(item, [])
        while ilots and ilots[0][0] <= day and q - available > TOL:
            lot = ilots[0]
            take = min(lot[1], q - available)
            lot[1] -= take
            available += take
            if lot[1] <= TOL:
                ilots.pop(0)
            # committed consumption: production serving this order
            # consumes the item's recorded inputs on the lot's day
            if lot[0] >= 0 and item in recipes and item not in cycle_set:
                for c, r in recipes[item].items():
                    push(c, lot[0], order, take * r)
        missing = q - available
        if missing <= TOL:
            continue
        kind = ("raw" if item not in bom.produces else
                "product" if bom.levels.get(item) == 0 else
                "intermediate")
        minutes = missing / sku[item][0] if item in sku else None
        rows.append(ShortageRow(order, item, day, q, available,
                                missing, kind, minutes))
        # the materials BEHIND a missing produced item are part of the
        # order's gap: explode the missing production need at the need
        # day (projected need, not committed consumption)
        if item in recipes and item not in cycle_set:
            for c, r in recipes[item].items():
                push(c, day, order, missing * r)
    rows.extend(late_rows)
    return MrpReport(
        [d.name for d in orders], rows, bom.cycles, bom.multi_output,
        limits=[
            "same-day explosion, no lead-time offset "
            "(bom_explosion limit, inherited)",
            "same-day production counts as available (cumulative "
            "netting, as atp_ctp); intra-day physical order is the "
            "F3 day-model's job",
            "production serving an order explodes into its inputs at \
the production day (committed consumption); a missing produced item \
explodes into its inputs at the need day (projected need behind \
the gap)",
            "allocation order (due day, demand name) is a convention",
            "minutes = missing / recorded rate; a load figure, "
            "not a re-plan",
            "cycles reported, not followed; multi-output operations "
            "represented by first product",
        ])
