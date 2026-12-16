"""Tests for two-stage SAA (sample average approximation).

Oracles: the T = 0 split identity (hand-locked), independent
recomputation of the objective from the returned vectors, scipy
cross-checks on coupled instances, and the CI formula recomputed
from the scenario costs.
"""

from fractions import Fraction
from math import sqrt
from statistics import NormalDist

import pytest
from scipy.optimize import linprog

from brain_core.stochastic import SaaError, solve_saa


def test_split_locked_t0():
    """Stage 1: min x s.t. x >= 2 -> 2. Recourse scenarios with
    W = 1, q = 1, h = 1,2,3 -> y = 1,2,3. Objective = 2 + mean =
    4; scenario costs 3,4,5."""
    s = solve_saa(c=[1], A=[[1]], a=[2], senses=[">="], T=[[0]],
                  W=[[[1]], [[1]], [[1]]], h=[[1], [2], [3]], q=[1])
    assert s.x == [Fraction(2)]
    assert s.recourse == [[Fraction(1)], [Fraction(2)], [Fraction(3)]]
    assert s.objective == Fraction(4)
    assert s.scenario_costs == [Fraction(3), Fraction(4), Fraction(5)]


def test_objective_recomputes_exactly():
    """Independent recomputation: c'x + mean(q'y_s) from the returned
    vectors must equal the reported objective (coupled instance)."""
    s = solve_saa(c=[1], A=[[1]], a=[4], senses=["<="], T=[[1]],
                  W=[[[1]], [[1]]], h=[[5], [9]], q=[2])
    stage1 = sum(Fraction(1) * v for v in s.x)
    rec = [sum(Fraction(2) * v for v in y) for y in s.recourse]
    recomputed = stage1 + (rec[0] + rec[1]) / 2
    assert recomputed == s.objective == Fraction(10)
    assert s.scenario_costs == [stage1 + r for r in rec]


def test_coupling_matches_scipy():
    """T != 0: the exact simplex must agree with scipy.linprog."""
    for q in ([1], [2], [3]):
        s = solve_saa(c=[1], A=[[1]], a=[4], senses=["<="], T=[[1]],
                      W=[[[1]], [[1]]], h=[[5], [9]], q=q)
        w = q[0] / 2.0
        # vars x, y1, y2: min x + w*y1 + w*y2; x+y1=5; x+y2=9; x<=4
        res = linprog([1, w, w], A_eq=[[1, 1, 0], [1, 0, 1]],
                      b_eq=[5, 9], A_ub=[[1, 0, 0]], b_ub=[4],
                      bounds=[(0, None)] * 3, method="highs")
        assert res.success
        assert float(s.objective) == pytest.approx(res.fun, abs=1e-6)


def test_ci_recomputes_from_scenario_costs():
    s = solve_saa(c=[1], A=[[1]], a=[2], senses=[">="], T=[[0]],
                  W=[[[1]], [[1]], [[1]]], h=[[1], [2], [3]], q=[1])
    costs = [float(v) for v in s.scenario_costs]
    mean = sum(costs) / len(costs)
    var = sum((v - mean) ** 2 for v in costs) / (len(costs) - 1)
    se = sqrt(var) / sqrt(len(costs))
    z = NormalDist().inv_cdf(0.975)
    assert float(s.ci95_lo) == pytest.approx(mean - z * se, abs=1e-9)
    assert float(s.ci95_hi) == pytest.approx(mean + z * se, abs=1e-9)
    assert float(s.ci95_lo) <= mean <= float(s.ci95_hi)


def test_single_scenario_ci_collapses():
    s = solve_saa(c=[1], A=[[1]], a=[2], senses=[">="], T=[[0]],
                  W=[[[1]]], h=[[3]], q=[1])
    assert s.objective == Fraction(5)   # x=2 + y=3
    assert s.ci95_lo == s.ci95_hi == s.objective


def test_validation_errors():
    with pytest.raises(SaaError):
        solve_saa([], [], [], [], [[1]], [[[1]]], [[1]], [1])
    with pytest.raises(SaaError):
        solve_saa([1], [], [], [], [[1]], [[[1]]], [[1]], [])  # no q
    with pytest.raises(SaaError):
        solve_saa([1], [], [], [], [], [], [], [1])            # no T
    with pytest.raises(SaaError):
        solve_saa([1], [[1, 2]], [2], ["<="], [[1]], [[[1]]],
                  [[1]], [1])                                  # row width
    with pytest.raises(SaaError):
        solve_saa([1], [], [], [], [[1]], [[[1]], [[1, 2]]],
                  [[1]], [1])                                  # W mismatch
    with pytest.raises(SaaError):
        solve_saa([1], [], [], [], [[1]], [[[1]], [[1]]],
                  [[1]], [1])                                  # len W/h
    with pytest.raises(SaaError):
        solve_saa([1], [[1]], [2], ["?"], [[1]], [[[1]]],
                  [[1]], [1])                                  # bad sense
