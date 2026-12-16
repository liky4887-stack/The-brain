"""Multi-vendor procurement allocation with capacity shadow prices.

Source: transportation-problem formulation - Hillier & Lieberman,
Introduction to Operations Research, sec. 8.1 (The Transportation
Problem): minimize sum c_ij x_ij subject to supply/demand balances.
Here vendors are sources with per-product capacities and optional
shared total capacities, products are destinations with demands;
unmet demand is an explicit penalty variable, so an over-committed
plan reports its shortfall instead of failing silently.

Solved with the repo's exact-Fraction two-phase simplex and priced
with lp.sensitivity: the shadow price of a capacity row is dz*/db,
so the value of one more unit of vendor capacity is exactly
-shadow price - the number a buyer renegotiates over (open-source
procurement tooling reports this same figure; ours is exact rational
arithmetic with a bracketed re-solve range from the sensitivity
module).

Structure: for integer caps/demands the allocation comes out
integral - the constraint matrix is a network (product nodes ->
vendor nodes -> sink), which is totally unimodular; tests assert it.

Oracles (tests/test_procurement.py):
- Single product, no shared caps: greedy fill-by-price is exactly
  optimal for linear costs - locked example + random cross-checks.
- Locked shadow prices: vendors at 2/4/5, caps 10, demand 15 ->
  allocation A:10 B:5; capacity value A = 2 (binding, next price 4),
  B = 0 and C = 0 (slack rows must price at 0 by complementary
  slackness), each confirmed by an exact cap+1 re-solve
  (dz = -2, 0, 0).
- Shared-capacity case locked: p1 (V:1, W:3), p2 (V:1.5, W:4),
  V shared cap 12, both demands 10 -> V goes to p2 first (saves
  2.5/unit vs 2/unit); cost 41; shared-V capacity value 2.5,
  confirmed by exact re-solve.
- Random shared instances cross-checked against scipy.linprog
  (float oracle) to 1e-6; shortfall equals demand minus total
  capacity exactly when over-committed.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from ..lp.sensitivity import analyze_sensitivity

Cell = Tuple[str, str]


class ProcurementError(ValueError):
    """Invalid inputs or a non-optimal solve in procurement."""


@dataclass(frozen=True)
class ProcurementPlan:
    """Optimal allocation plus the exact marginal values of capacity."""

    allocation: Dict[Cell, Fraction]        # (product, vendor) -> qty > 0
    unmet: Dict[str, Fraction]              # product -> shortfall > 0
    total_cost: Fraction                    # variable cost incl. penalty
    capacity_value: Dict[Cell, Fraction]    # value of +1 cell capacity >= 0
    vendor_capacity_value: Dict[str, Fraction]  # shared rows, if any
    shortfall_penalty: Fraction


def _frac(value, what: str) -> Fraction:
    if isinstance(value, Fraction):
        out = value
    elif isinstance(value, int):
        out = Fraction(value)
    elif isinstance(value, float):
        out = Fraction(value)
    else:
        raise ProcurementError(f"{what} must be a number, got {value!r}")
    if out < 0:
        raise ProcurementError(f"{what} must be non-negative, got {value}")
    return out


def solve_procurement(
    products: Sequence[str],
    vendors: Sequence[str],
    unit_cost: Mapping[Cell, object],
    vendor_capacity: Mapping[Cell, object],
    demand: Mapping[str, object],
    shared_capacity: Optional[Mapping[str, object]] = None,
    shortfall_penalty: Optional[object] = None,
) -> ProcurementPlan:
    """Allocate each product's demand across vendors at minimum cost.

    unit_cost[(p, v)]        price per unit (cells not listed are not
                             purchasable).
    vendor_capacity[(p, v)]  max units of p from v.
    demand[p]                units of p required.
    shared_capacity[v]       optional total units of ALL products
                             from v (couples the products).
    shortfall_penalty        per unit of unmet demand; defaults to
                             1 + max(unit_cost), which is above any
                             rational capacity price, so shortfall is
                             used only when capacity runs out.
    """
    if not products or not vendors:
        raise ProcurementError("products and vendors must be non-empty")
    if len(set(products)) != len(products) or len(set(vendors)) != len(vendors):
        raise ProcurementError("duplicate product or vendor names")
    if not unit_cost:
        raise ProcurementError("unit_cost must have at least one cell")
    pset, vset = set(products), set(vendors)

    costs: Dict[Cell, Fraction] = {}
    caps: Dict[Cell, Fraction] = {}
    for cell, value in unit_cost.items():
        p, v = cell
        if p not in pset or v not in vset:
            raise ProcurementError(f"unknown product/vendor in {cell!r}")
        costs[cell] = _frac(value, f"unit_cost{cell}")
    for cell, value in vendor_capacity.items():
        if cell not in costs:
            raise ProcurementError(f"capacity for non-costed cell {cell!r}")
        caps[cell] = _frac(value, f"vendor_capacity{cell}")
    for cell in costs:
        if cell not in caps:
            raise ProcurementError(f"missing vendor_capacity for {cell!r}")

    demands: Dict[str, Fraction] = {}
    for p, value in demand.items():
        if p not in pset:
            raise ProcurementError(f"demand for unknown product {p!r}")
        demands[p] = _frac(value, f"demand[{p}]")
    for p in products:
        demands.setdefault(p, Fraction(0))

    penalty: Fraction
    if shortfall_penalty is None:
        penalty = max(costs.values()) + 1
    else:
        penalty = _frac(shortfall_penalty, "shortfall_penalty")
        if penalty <= max(costs.values()):
            raise ProcurementError(
                "shortfall_penalty must exceed every unit cost, "
                "otherwise buying shortfall is preferred to capacity")

    shared: Dict[str, Fraction] = {}
    if shared_capacity:
        for v, value in shared_capacity.items():
            if v not in vset:
                raise ProcurementError(f"shared capacity for unknown vendor {v!r}")
            shared[v] = _frac(value, f"shared_capacity[{v}]")

    # Variables: one x per costed cell, then one shortfall u per product.
    cells: List[Cell] = sorted(costs)
    cell_index = {cell: i for i, cell in enumerate(cells)}
    n_x = len(cells)
    products_in_order = list(products)
    u_index = {p: n_x + k for k, p in enumerate(products_in_order)}
    n = n_x + len(products_in_order)

    c = [costs[cell] for cell in cells] + [penalty] * len(products_in_order)

    A: List[List[Fraction]] = []
    b: List[Fraction] = []
    senses: List[str] = []
    row_cell: Dict[int, Cell] = {}     # row index -> capacity cell
    row_vendor: Dict[int, str] = {}    # row index -> shared vendor

    # Product balance: sum_v x[p][v] + u[p] == demand[p]
    for p in products_in_order:
        row = [Fraction(0)] * n
        for cell in cells:
            if cell[0] == p:
                row[cell_index[cell]] = Fraction(1)
        row[u_index[p]] = Fraction(1)
        A.append(row)
        b.append(demands[p])
        senses.append("==")

    # Per-cell capacity: x[p][v] <= cap[p][v]
    for cell in cells:
        row = [Fraction(0)] * n
        row[cell_index[cell]] = Fraction(1)
        A.append(row)
        b.append(caps[cell])
        senses.append("<=")
        row_cell[len(A) - 1] = cell

    # Shared vendor capacity: sum_p x[p][v] <= shared[v]
    for v in sorted(shared):
        row = [Fraction(0)] * n
        for cell in cells:
            if cell[1] == v:
                row[cell_index[cell]] = Fraction(1)
        A.append(row)
        b.append(shared[v])
        senses.append("<=")
        row_vendor[len(A) - 1] = v

    report = analyze_sensitivity(c, A, b, senses)
    if report.status != "optimal":
        raise ProcurementError(f"LP not optimal: {report.status}")
    assert report.x is not None and report.shadow_prices is not None
    assert report.objective is not None

    allocation: Dict[Cell, Fraction] = {}
    for cell in cells:
        qty = report.x[cell_index[cell]]
        if qty > 0:
            allocation[cell] = qty
    unmet: Dict[str, Fraction] = {}
    for p in products_in_order:
        short = report.x[u_index[p]]
        if short > 0:
            unmet[p] = short

    capacity_value: Dict[Cell, Fraction] = {}
    vendor_capacity_value: Dict[str, Fraction] = {}
    # shadow price is dz*/db; extra capacity can only lower cost, so
    # the negotiated value is its negation (>= 0 for cap rows).
    for i, cell in row_cell.items():
        value = -report.shadow_prices[i]
        capacity_value[cell] = value if value > 0 else Fraction(0)
    for i, v in row_vendor.items():
        value = -report.shadow_prices[i]
        vendor_capacity_value[v] = value if value > 0 else Fraction(0)

    return ProcurementPlan(
        allocation=allocation,
        unmet=unmet,
        total_cost=report.objective,
        capacity_value=capacity_value,
        vendor_capacity_value=vendor_capacity_value,
        shortfall_penalty=penalty,
    )
