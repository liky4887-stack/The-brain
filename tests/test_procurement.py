"""Tests for multi-vendor procurement allocation + capacity pricing.

Oracles: the hand-locked single-product example with greedy fill
(exact for linear costs), exact cap+1 re-solves confirming every
shadow price, an inline greedy re-implementation on random instances,
scipy.linprog cross-checks on shared-capacity cases, and exact
shortfall accounting.
"""

import random
from fractions import Fraction

import pytest
from scipy.optimize import linprog

from brain_core.network import ProcurementError, solve_procurement

# Vendors A(2), B(4), C(5), caps 10, demand 15 -> A:10, B:5, cost 40.
LOCKED = dict(
    products=["steel"],
    vendors=["A", "B", "C"],
    unit_cost={("steel", "A"): 2, ("steel", "B"): 4, ("steel", "C"): 5},
    vendor_capacity={("steel", "A"): 10, ("steel", "B"): 10,
                     ("steel", "C"): 10},
    demand={"steel": 15},
)


def test_locked_greedy_allocation_and_prices():
    plan = solve_procurement(**LOCKED)
    assert dict(plan.allocation) == {
        ("steel", "A"): Fraction(10), ("steel", "B"): Fraction(5)}
    assert plan.total_cost == Fraction(40)
    # A is binding at the cheapest price: +1 A capacity displaces a
    # B unit -> worth 2. B and C are slack -> worth 0 (complementary
    # slackness).
    assert plan.capacity_value[("steel", "A")] == Fraction(2)
    assert plan.capacity_value[("steel", "B")] == Fraction(0)
    assert plan.capacity_value[("steel", "C")] == Fraction(0)
    assert plan.unmet == {}


def test_capacity_values_confirmed_by_exact_resolve():
    """Every priced value is dz from an independent re-solve."""
    base = solve_procurement(**LOCKED)
    assert base.total_cost == Fraction(40)

    more_a = dict(LOCKED)
    more_a["vendor_capacity"] = dict(LOCKED["vendor_capacity"])
    more_a["vendor_capacity"][("steel", "A")] = 11
    dz_a = solve_procurement(**more_a).total_cost - base.total_cost
    assert dz_a == -base.capacity_value[("steel", "A")]   # -2

    more_b = dict(LOCKED)
    more_b["vendor_capacity"] = dict(LOCKED["vendor_capacity"])
    more_b["vendor_capacity"][("steel", "B")] = 11
    dz_b = solve_procurement(**more_b).total_cost - base.total_cost
    assert dz_b == -base.capacity_value[("steel", "B")]   # 0 (slack)

    more_c = dict(LOCKED)
    more_c["vendor_capacity"] = dict(LOCKED["vendor_capacity"])
    more_c["vendor_capacity"][("steel", "C")] = 11
    dz_c = solve_procurement(**more_c).total_cost - base.total_cost
    assert dz_c == -base.capacity_value[("steel", "C")]   # 0 (unused)


def test_greedy_oracle_on_random_single_product_instances():
    """No shared caps: per-product greedy fill-by-price is exactly
    optimal for linear costs - inline re-implementation as oracle."""
    def greedy(cost, caps, demand):
        remaining = demand
        alloc = {}
        for v in sorted(cost, key=lambda v: (cost[v], v)):
            take = min(remaining, caps[v])
            if take > 0:
                alloc[v] = take
                remaining -= take
            if remaining == 0:
                break
        assert remaining == 0
        return alloc

    rng = random.Random(20261215)
    for _ in range(15):
        vendors = [f"v{i}" for i in range(rng.randint(2, 5))]
        cost = {v: rng.randint(1, 9) for v in vendors}
        caps = {v: rng.randint(0, 15) for v in vendors}
        total = sum(caps.values())
        demand = rng.randint(1, max(1, total))
        plan = solve_procurement(
            products=["p"], vendors=vendors,
            unit_cost={("p", v): cost[v] for v in vendors},
            vendor_capacity={("p", v): caps[v] for v in vendors},
            demand={"p": demand})
        expected = greedy(cost, caps, demand)
        got = {v: int(q) for (p, v), q in plan.allocation.items()}
        assert got == expected
        expected_cost = sum(cost[v] * q for v, q in expected.items())
        assert plan.total_cost == Fraction(expected_cost)


def test_shared_capacity_locked_two_products():
    """p1(V:1, W:3), p2(V:1.5, W:4); V shared cap 12; demands 10/10.
    V is worth 2.5/unit to p2 and 2/unit to p1, but p2 saturates V
    first (10 units), so V's remaining 2 go to p1: cost =
    10*1.5 + 2*1 + 8*3 = 41, and +1 shared V is worth 2 (displaces
    p1's W, the only W left)."""
    args = dict(
        products=["p1", "p2"], vendors=["V", "W"],
        unit_cost={("p1", "V"): 1, ("p1", "W"): 3,
                   ("p2", "V"): 1.5, ("p2", "W"): 4},
        vendor_capacity={("p1", "V"): 10, ("p1", "W"): 10,
                         ("p2", "V"): 10, ("p2", "W"): 10},
        demand={"p1": 10, "p2": 10},
        shared_capacity={"V": 12, "W": 20},
    )
    plan = solve_procurement(**args)
    assert plan.total_cost == Fraction(41)
    assert dict(plan.allocation) == {
        ("p2", "V"): Fraction(10), ("p1", "V"): Fraction(2),
        ("p1", "W"): Fraction(8)}
    assert plan.vendor_capacity_value["V"] == Fraction(2)

    # exact re-solve with V cap 13: cost drops by exactly 2
    more = dict(args)
    more["shared_capacity"] = {"V": 13, "W": 20}
    assert solve_procurement(**more).total_cost == Fraction(39)


def test_shared_capacity_vs_scipy_and_integrality():
    """Random shared-capacity instances: exact simplex cost matches
    scipy.linprog (float oracle) to 1e-6; allocations stay integral
    (network matrix is totally unimodular)."""
    rng = random.Random(4242)
    for _ in range(10):
        products = ["p0", "p1"]
        vendors = ["v0", "v1", "v2"]
        cost = {(p, v): rng.randint(1, 9)
                for p in products for v in vendors}
        caps = {(p, v): rng.randint(5, 20)
                for p in products for v in vendors}
        shared = {v: rng.randint(8, 25) for v in vendors}
        demand = {p: rng.randint(5, 18) for p in products}
        plan = solve_procurement(
            products=products, vendors=vendors, unit_cost=cost,
            vendor_capacity=caps, demand=demand, shared_capacity=shared)

        # scipy: same LP, floats; same default penalty = max cost + 1
        cells = sorted(cost)
        n_x = len(cells)
        n = n_x + len(products)
        maxc = max(float(x) for x in cost.values())
        c_obj = [float(cost[cell]) for cell in cells] + [maxc + 1.0] * 2
        A_eq, b_eq = [], []
        for k, p in enumerate(products):
            row = [0.0] * n
            for i, cell in enumerate(cells):
                if cell[0] == p:
                    row[i] = 1.0
            row[n_x + k] = 1.0
            A_eq.append(row)
            b_eq.append(float(demand[p]))
        A_ub, b_ub = [], []
        for cell in cells:
            row = [0.0] * n
            row[cells.index(cell)] = 1.0
            A_ub.append(row)
            b_ub.append(float(caps[cell]))
        for v in vendors:
            row = [0.0] * n
            for i, cell in enumerate(cells):
                if cell[1] == v:
                    row[i] = 1.0
            A_ub.append(row)
            b_ub.append(float(shared[v]))
        res = linprog(c_obj, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                      bounds=[(0, None)] * n, method="highs")
        assert res.success
        assert float(plan.total_cost) == pytest.approx(res.fun, abs=1e-6)
        for q in plan.allocation.values():
            assert q.denominator == 1          # integral allocation


def test_shortfall_reported_exactly():
    """Total capacity 15 < demand 30: unmet is exactly 15 and every
    unit of capacity is used."""
    plan = solve_procurement(
        products=["p"], vendors=["a", "b"],
        unit_cost={("p", "a"): 2, ("p", "b"): 3},
        vendor_capacity={("p", "a"): 10, ("p", "b"): 5},
        demand={"p": 30})
    assert plan.unmet == {"p": Fraction(15)}
    assert sum(plan.allocation.values()) == Fraction(15)
    # default penalty = max cost + 1 = 3 + 1 = 4
    assert plan.shortfall_penalty == Fraction(4)
    assert plan.total_cost == (Fraction(10 * 2 + 5 * 3)
                               + Fraction(4) * Fraction(15))


def test_penalty_must_beat_every_unit_cost():
    with pytest.raises(ProcurementError):
        solve_procurement(
            products=["p"], vendors=["a"],
            unit_cost={("p", "a"): 5},
            vendor_capacity={("p", "a"): 10},
            demand={"p": 4}, shortfall_penalty=5)
    with pytest.raises(ProcurementError):
        solve_procurement(
            products=["p"], vendors=["a"],
            unit_cost={("p", "a"): 5},
            vendor_capacity={("p", "a"): 10},
            demand={"p": 4}, shortfall_penalty=4)


def test_validation_errors():
    with pytest.raises(ProcurementError):
        solve_procurement([], ["a"], {}, {}, {})
    with pytest.raises(ProcurementError):
        solve_procurement(["p"], ["a"], {}, {}, {"p": 1})
    # unknown vendor in cost cell
    with pytest.raises(ProcurementError):
        solve_procurement(["p"], ["a"], {("p", "zz"): 1},
                          {("p", "zz"): 5}, {"p": 1})
    # capacity cell with no cost
    with pytest.raises(ProcurementError):
        solve_procurement(["p"], ["a"], {("p", "a"): 1},
                          {("p", "a"): 5, ("p", "b"): 1}, {"p": 1})
    # missing capacity for a costed cell
    with pytest.raises(ProcurementError):
        solve_procurement(["p"], ["a"], {("p", "a"): 1}, {}, {"p": 1})
    # negative cost
    with pytest.raises(ProcurementError):
        solve_procurement(["p"], ["a"], {("p", "a"): -1},
                          {("p", "a"): 5}, {"p": 1})
    # duplicate product names
    with pytest.raises(ProcurementError):
        solve_procurement(["p", "p"], ["a"], {("p", "a"): 1},
                          {("p", "a"): 5}, {"p": 1})
    # demand for unknown product
    with pytest.raises(ProcurementError):
        solve_procurement(["p"], ["a"], {("p", "a"): 1},
                          {("p", "a"): 5}, {"q": 1})
