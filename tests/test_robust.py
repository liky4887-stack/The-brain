"""Tests for the Bertsimas-Sim budget-of-uncertainty robust LP.

Oracles: hand-locked example, scenario-set enumeration (every
deviation subset as a row of one big nominal LP), direct worst-case
re-verification of the returned x, the Gamma endpoints (nominal /
Soyster), monotonicity, and a Hypothesis property layer.
"""

import itertools
from fractions import Fraction

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from brain_core.lp import (LPStatus, RobustError, solve_lp,
                           solve_robust_lp, worst_case_lhs)

# Hand-locked: min -x1-x2, a_bar = (1,1), a_hat = (1/2,1/2), b = 4.
# Gamma=1: x1+x2 + max(1/2 x1, 1/2 x2) <= 4 -> symmetric x = 8/5,
# obj = -16/5 (nominal -4, Soyster (Gamma=2) -8/3).
HAND = dict(c=[-1, -1], A_bar=[[1, 1]], A_hat=[[Fraction(1, 2),
           Fraction(1, 2)]], b=[4])


def _scenario_objective(c, A_bar, A_hat, b, gamma, ub=None):
    """Independent oracle: enumerate every per-row deviation set
    |S| <= Gamma and solve ONE nominal LP with all those rows."""
    m, n = len(A_bar), len(c)
    rows, rhs, senses = [], [], []
    for i in range(m):
        for k in range(gamma + 1):
            for S in itertools.combinations(range(n), k):
                rows.append([Fraction(A_bar[i][j])
                             + (Fraction(A_hat[i][j]) if j in S else 0)
                             for j in range(n)])
                rhs.append(Fraction(b[i]))
                senses.append("<=")
    if ub is not None:
        for j in range(n):
            row = [Fraction(0)] * n
            row[j] = 1
            rows.append(row)
            rhs.append(Fraction(ub))
            senses.append("<=")
    r = solve_lp([Fraction(v) for v in c], rows, rhs, senses)
    if r.status is LPStatus.UNBOUNDED:
        return None
    if r.status is not LPStatus.OPTIMAL:
        return None
    return r.objective


def test_locked_hand_example():
    res = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=1)
    assert res.x == [Fraction(8, 5), Fraction(8, 5)]
    assert res.objective == Fraction(-16, 5)
    assert res.nominal_objective == Fraction(-4)
    assert res.price_of_robustness == Fraction(4, 5)


def test_gamma_zero_is_nominal_exactly():
    res = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=0)
    nom = solve_lp(HAND["c"], HAND["A_bar"], HAND["b"], ["<="])
    assert res.objective == nom.objective == Fraction(-4)


def test_gamma_n_is_soyster_exactly():
    res = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=2)
    worst = solve_lp(HAND["c"],
                     [[Fraction(3, 2), Fraction(3, 2)]], [4], ["<="])
    assert res.objective == worst.objective == Fraction(-8, 3)


def test_fractional_gamma_locked():
    """Gamma = 1/2: worst case = x1+x2 + 1/2 * (1/2 max(x1,x2));
    symmetric optimum x = 16/9, obj = -32/9."""
    res = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=Fraction(1, 2))
    assert res.objective == Fraction(-32, 9)
    assert res.x == [Fraction(16, 9), Fraction(16, 9)]
    assert res.nominal_objective == Fraction(-4)


def test_monotone_in_gamma_exact():
    objs = [solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                            HAND["b"], gamma=g).objective
            for g in range(3)]
    assert objs == [Fraction(-4), Fraction(-16, 5), Fraction(-8, 3)]


def test_scenario_enumeration_oracle():
    """Every deviation subset as a nominal row must reproduce the
    counterpart's optimum exactly (tiny random instances)."""
    import random
    rng = random.Random(20261216)
    for _ in range(8):
        m, n = rng.randint(1, 2), rng.randint(2, 4)
        A_bar = [[rng.randint(1, 4) for _ in range(n)] for _ in range(m)]
        A_hat = [[rng.randint(0, 3) for _ in range(n)] for _ in range(m)]
        # feasible at x = (1,...,1) for every Gamma: b covers Soyster
        b = [sum(A_bar[i][j] + A_hat[i][j] for j in range(n)) + 1
             for i in range(m)]
        c = [-rng.randint(1, 5) for _ in range(n)]
        gamma = rng.randint(0, n)
        res = solve_robust_lp(c, A_bar, A_hat, b, gamma)
        oracle = _scenario_objective(c, A_bar, A_hat, b, gamma)
        assert res.objective == oracle
        # direct worst-case re-verification of the returned x
        for i in range(m):
            lhs = worst_case_lhs(A_bar[i], A_hat[i], res.x, gamma)
            assert lhs <= b[i]


def test_worst_case_helper_on_locked_x():
    res = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=1)
    lhs = worst_case_lhs([1, 1], [Fraction(1, 2), Fraction(1, 2)],
                         res.x, 1)
    # at the optimum the worst-case row is exactly tight: 8/5+8/5+4/5
    assert lhs == Fraction(4)
    # Gamma = 0: just a_bar'x
    assert worst_case_lhs([1, 1], [1, 1], res.x, 0) == Fraction(16, 5)


def test_robust_infeasible_while_nominal_feasible():
    """x <= 1 (nominal) vs x >= 1: with a_hat = 1, Gamma = 1 the
    robust x <= 1/2 collides with x >= 1 -> infeasible."""
    with pytest.raises(RobustError, match="infeasible"):
        solve_robust_lp([1], [[1], [-1]], [[1], [0]], [1, -1], gamma=1)
    # nominal is feasible (x = 1)
    nom = solve_lp([1], [[1], [-1]], [1, -1], ["<=", "<="])
    assert nom.status is LPStatus.OPTIMAL and nom.objective == 1


def test_ub_rows_are_respected():
    res = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=1, ub=1)
    # unconstrained robust optimum is 8/5 > 1 -> ub binds at x = 1
    assert res.x == [Fraction(1), Fraction(1)]
    assert res.objective == -2
    nom = solve_robust_lp(HAND["c"], HAND["A_bar"], HAND["A_hat"],
                          HAND["b"], gamma=0, ub=1)
    assert nom.objective == -2 and nom.nominal_objective == -2


def test_validation_errors():
    with pytest.raises(RobustError):
        solve_robust_lp([], [[1]], [[1]], [1], 1)         # no variables
    with pytest.raises(RobustError):
        solve_robust_lp([1], [], [], [], 1)               # no rows
    with pytest.raises(RobustError):
        solve_robust_lp([1], [[1, 2]], [[1]], [1], 1)     # shape mismatch
    with pytest.raises(RobustError):
        solve_robust_lp([1], [[1]], [[-1]], [1], 1)       # negative a_hat
    with pytest.raises(RobustError):
        solve_robust_lp([1], [[1]], [[1]], [1], -1)       # negative gamma
    with pytest.raises(RobustError):
        solve_robust_lp([1], [[1]], [[1]], [1], [1, 0])   # gamma length
    with pytest.raises(RobustError):
        solve_robust_lp([1], [[1]], [[1]], [1], 1, ub=-1) # negative ub


@settings(max_examples=30, deadline=None, derandomize=True,
          suppress_health_check=[HealthCheck.too_slow])
@given(st.integers(1, 9), st.integers(0, 4), st.integers(1, 6),
       st.integers(0, 5))
def test_property_endpoints_and_monotone(a_bar0, a_hat0, slack, c_abs):
    """Property layer: feasible-by-construction rows (b covers the
    Soyster case at the all-ones point), so every Gamma solves; then
    Gamma=0 == nominal, objectives are nondecreasing, and the
    returned x passes the direct worst-case check."""
    A_bar = [[a_bar0, a_bar0 + 1]]
    A_hat = [[a_hat0, max(0, a_hat0 - 1)]]
    b = [sum(A_bar[0]) + sum(A_hat[0]) + slack]
    c = [-c_abs, -(c_abs + 1)]
    objs = []
    for g in range(3):
        res = solve_robust_lp(c, A_bar, A_hat, b, gamma=g)
        objs.append(res.objective)
        for i in range(1):
            assert worst_case_lhs(A_bar[i], A_hat[i], res.x, g) <= b[i]
    nom = solve_lp(c, A_bar, b, ["<="])
    assert objs[0] == nom.objective
    assert objs == sorted(objs)   # nondecreasing in Gamma
