"""F3 stage 1 (docs/COMPETITOR-COMPARISON.md section 18.4): multi-level
BOM representation and read-only requirements explosion.

The engine's day model plans single-level: production of an intermediate
is not a decision variable linked to the upper level that consumes it
(the measured limit behind SET1-5 of the tablets dataset staying
unmapped). This module changes no solver input; it measures the
multi-level structure a factory carries and what a committed plan
requires at each level, so the gap is exact instead of asserted.

Definitions (records only):
  level 0: item with demand or not consumed by any operation here.
  level k: consumed by an operation whose product is level k - 1.
  raw: consumed but never produced here (external supply).
Ratios come from OperationMaterial.quantity (produced positive,
consumed negative), as _recipe_data already records them.

Stated limits: explosion is same-day (no lead-time offset: operations
carry no cross-day lead time); an operation producing several items is
represented by its first product, like _sku_data (measured, not new);
cycles are reported, not followed; alternative BOMs are not selected
here (FREPLE alternates are records the engine does not read).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

TOL = 1e-6


@dataclass
class BomStructure:
    parents: dict       # consumed item -> [(produced item, ratio)]
    produces: dict      # item -> True when an operation produces it
    levels: dict        # item -> level (0 = top); raw items omitted
    cycles: list = field(default_factory=list)   # items on a cycle
    multi_output: list = field(default_factory=list)  # operations with >1 product


def bom_structure(factory) -> BomStructure:
    parents: dict = {}
    produces: dict = {}
    multi_output: list = []
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        consumed = {m.item: -m.quantity for m in op.materials
                    if m.quantity < 0}
        if not produced:
            continue
        if len(produced) > 1:
            multi_output.append(op.name)
        top = produced[0]
        produces[top] = True
        for item, qty in consumed.items():
            parents.setdefault(item, []).append((top, qty))
    levels: dict = {}
    cycles: set = set()

    def level(item, stack):
        if item in levels:
            return levels[item]
        if item in stack:            # cycle: cut, report, count as 0
            cycles.add(item)
            return 0
        if item not in produces:
            return None              # raw: no level
        ups = parents.get(item)
        if not ups:
            levels[item] = 0         # top: produced, consumed by nothing
            return 0
        pls = [level(p, stack | {item}) for p, _ in ups]
        pls = [x for x in pls if x is not None]
        levels[item] = max(pls) + 1 if pls else 0
        return levels[item]

    for item in list(produces):
        level(item, frozenset())
    return BomStructure(parents, produces, levels, sorted(cycles),
                        multi_output)


@dataclass
class RequirementRow:
    item: str
    day: int
    required: float     # units the plan's production consumes that day
    kind: str           # "intermediate" (produced here) or "raw"


def explode_plan(factory, horizon_start: datetime, days: int,
                 qty: dict) -> list[RequirementRow]:
    """Material requirements of a committed bucket plan, per item per
    day: production q of SKU s on day t consumes q * ratio of each of
    its recorded inputs on day t (same-day, see module limits)."""
    bom = bom_structure(factory)
    recipes: dict = {}
    for op in factory.operations:
        produced = [m.item for m in op.materials if m.quantity > 0]
        consumed = {m.item: -m.quantity for m in op.materials
                    if m.quantity < 0}
        if produced and consumed:
            recipes[produced[0]] = consumed
    req: dict = {}
    for (s, t, _line), q in qty.items():
        if not 0 <= t < days:
            continue
        for item, ratio in recipes.get(s, {}).items():
            key = (item, t)
            req[key] = req.get(key, 0.0) + q * ratio
    return sorted(
        (RequirementRow(item, t, q,
                        "intermediate" if item in bom.produces else "raw")
         for (item, t), q in req.items() if q > TOL),
        key=lambda r: (r.day, r.item))


def explode_demands(factory, horizon_start: datetime, days: int,
                    qty: dict) -> dict:
    """Coverage check per level: for every intermediate, units the plan
    requires (explode_plan) vs units the plan produces. A shortfall is
    the measured F3 gap made concrete: the day model never links the
    two, so nothing guarantees the intermediate exists."""
    req: dict = {}
    for r in explode_plan(factory, horizon_start, days, qty):
        if r.kind == "intermediate":
            req[(r.item, r.day)] = req.get((r.item, r.day), 0.0) + r.required
    prod: dict = {}
    for (s, t, _line), q in qty.items():
        if 0 <= t < days:
            prod[(s, t)] = prod.get((s, t), 0.0) + q
    out = {}
    for (item, t), need in sorted(req.items()):
        made = prod.get((item, t), 0.0)
        out[f"{item}@{t}"] = {"required": need, "produced_same_day": made,
                              "unlinked_shortfall": max(0.0, need - made)}
    return out
