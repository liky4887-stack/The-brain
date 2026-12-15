"""EOQ closed forms vs grid search, identities, and convexity.

Oracles:
1. Dense grid search over Q (and S) on seeded random parameters:
   the closed-form Q* must beat every grid point (up to grid
   resolution - the grid includes Q* itself via a multiplicative
   bracket around it).
2. The equal-split identity K a / Q* == h Q* / 2 (C'(Q*) = 0).
3. Exact proportionality: Q* scales as sqrt(K), sqrt(a), 1/sqrt(h).
4. Convexity of C on a grid (finite differences >= 0).
5. Planned shortages: S* = Q* h/(h+p), grid search over (Q, S), and
   the no-shortage limit (p -> inf approaches the basic Q*).
"""

import math
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.lotsizing.eoq import (
    EOQError,
    eoq_cost_rate,
    solve_eoq,
    solve_eoq_with_shortage,
    shortage_cost_rate,
)


def test_closed_form_beats_grid_random():
    rng = random.Random(3)
    for trial in range(40):
        a = rng.uniform(0.5, 50.0)
        K = rng.uniform(1.0, 500.0)
        h = rng.uniform(0.01, 5.0)
        c = rng.uniform(0.0, 10.0)
        plan = solve_eoq(a, K, h, c)
        Q = plan.quantity
        # grid around Q*: multiplicative bracket 1e-3 .. 1e3 x Q*
        for _ in range(2000):
            f = math.exp(rng.uniform(math.log(1e-3), math.log(1e3)))
            Qg = Q * f
            assert plan.total_cost_rate <= eoq_cost_rate(Qg, a, K, h, c) + 1e-9
        # equal-split identity (C'(Q*) = 0):
        assert math.isclose(plan.ordering_cost_rate, plan.holding_cost_rate,
                            rel_tol=1e-9, abs_tol=1e-9)


def test_closed_form_beats_grid_planned_shortages():
    rng = random.Random(4)
    for trial in range(30):
        a = rng.uniform(0.5, 40.0)
        K = rng.uniform(1.0, 300.0)
        h = rng.uniform(0.05, 5.0)
        p = rng.uniform(0.05, 20.0)
        plan = solve_eoq_with_shortage(a, K, h, p)
        Q, S = plan.quantity, plan.max_backorder
        # S* split identity
        assert math.isclose(S, Q * h / (h + p), rel_tol=1e-9)
        for _ in range(1500):
            Qg = Q * math.exp(rng.uniform(math.log(1e-2), math.log(1e2)))
            Sg = Qg * rng.random()
            assert (plan.total_cost_rate
                    <= shortage_cost_rate(Qg, Sg, a, K, h, p) + 1e-9)


def test_proportionality_sqrt_scaling():
    base = solve_eoq(a=10.0, K=25.0, h=4.0)
    # Q* = sqrt(2Ka/h): doubling a scales by sqrt(2), quadrupling K
    # by 2, h x9 by 1/3 - checked exactly with isclose.
    assert math.isclose(solve_eoq(40.0, 25.0, 4.0).quantity,
                        2.0 * base.quantity, rel_tol=1e-12)
    assert math.isclose(solve_eoq(10.0, 100.0, 4.0).quantity,
                        2.0 * base.quantity, rel_tol=1e-12)
    assert math.isclose(solve_eoq(10.0, 25.0, 36.0).quantity,
                        base.quantity / 3.0, rel_tol=1e-12)


def test_convexity_on_grid():
    a, K, h = 13.0, 7.0, 0.9
    Qs = [solve_eoq(a, K, h).quantity * math.exp(-3 + 6 * i / 200)
          for i in range(201)]
    Cs = [eoq_cost_rate(Q, a, K, h) for Q in Qs]
    for i in range(1, len(Cs) - 1):
        # second difference of a convex function on an increasing grid
        left = (Cs[i] - Cs[i - 1]) / (Qs[i] - Qs[i - 1])
        right = (Cs[i + 1] - Cs[i]) / (Qs[i + 1] - Qs[i])
        assert right >= left - 1e-9


def test_no_shortage_limit_of_the_shortage_model():
    # as p -> inf, Q*_shortage -> Q*_basic (shortages become useless)
    basic = solve_eoq(a=20.0, K=50.0, h=2.0)
    big_p = solve_eoq_with_shortage(a=20.0, K=50.0, h=2.0, p=1e8)
    assert math.isclose(big_p.quantity, basic.quantity, rel_tol=1e-4)


def test_purchase_cost_is_irrelevant_to_q():
    # c enters C only as the constant c*a: Q* must not move
    assert solve_eoq(10, 25, 4, c=0).quantity == solve_eoq(10, 25, 4, c=99).quantity


def test_bad_parameters_raise():
    with pytest.raises(EOQError):
        solve_eoq(0, 1, 1)
    with pytest.raises(EOQError):
        solve_eoq(1, 0, 1)
    with pytest.raises(EOQError):
        solve_eoq(1, 1, -1)
    with pytest.raises(EOQError):
        solve_eoq(1, 1, 1, c=-1)
    with pytest.raises(EOQError):
        solve_eoq_with_shortage(1, 1, 1, 0)
    with pytest.raises(EOQError):
        eoq_cost_rate(0, 1, 1, 1)
    with pytest.raises(EOQError):
        shortage_cost_rate(10, 11, 1, 1, 1, 1)
