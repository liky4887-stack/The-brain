"""Property-based tests (Hypothesis) on top of the seeded oracles.

What this adds beyond the fixed-seed differential tests: Hypothesis
explores the input space with structure-aware generation and, on any
failure, SHRINKS to a minimal counterexample that can be pasted
straight into a regression test. The seeded files stay as the frozen
regression layer; this file is the search layer.

Determinism: derandomize=True and database=None, so CI runs the same
examples every time and keeps no cross-run state.

Oracles are independent of the code under test: the knapsack DP is
checked against brute-force subset enumeration (a third method - the
seeded file uses the HiGHS MILP), and the exact simplex against HiGHS
via scipy.linprog with presolve off (see docs/DEFECTS.md, HiGHS
presolve row).
"""
import itertools
import sys
from fractions import Fraction
from pathlib import Path

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.knapsack import knapsack_01
from brain_core.lp.simplex import LPStatus, solve_lp

CI = settings(derandomize=True, database=None, deadline=None,
              max_examples=150, suppress_health_check=list(HealthCheck))


def _brute_knapsack(values, weights, capacity):
    best = 0
    n = len(values)
    for r in range(n + 1):
        for sub in itertools.combinations(range(n), r):
            if sum(weights[i] for i in sub) <= capacity:
                best = max(best, sum(values[i] for i in sub))
    return best


_items = st.lists(st.tuples(st.integers(1, 1_000_000), st.integers(1, 40)),
                  min_size=0, max_size=10)
_capacity = st.integers(0, 150)


@given(_items, _capacity)
@CI
def test_knapsack_matches_subset_brute_force(items, capacity):
    values = [v for v, _ in items]
    weights = [w for _, w in items]
    val, chosen = knapsack_01(values, weights, capacity)
    assert sum(weights[i] for i in chosen) <= capacity
    assert sum(values[i] for i in chosen) == val          # attainment
    assert val == _brute_knapsack(values, weights, capacity)


@given(_items, _capacity, st.integers(0, 60))
@CI
def test_knapsack_monotone_in_capacity(items, capacity, extra):
    values = [v for v, _ in items]
    weights = [w for _, w in items]
    v1, _ = knapsack_01(values, weights, capacity)
    v2, _ = knapsack_01(values, weights, capacity + extra)
    assert v2 >= v1


def _linprog_oracle(c, A, b, senses):
    import numpy as np
    from scipy.optimize import linprog
    a_ub, b_ub, a_eq, b_eq = [], [], [], []
    for row, rhs, sense in zip(A, b, senses):
        if sense == "<=":
            a_ub.append(row); b_ub.append(rhs)
        elif sense == ">=":
            a_ub.append([-v for v in row]); b_ub.append(-rhs)
        else:
            a_eq.append(row); b_eq.append(rhs)
    # presolve off: pinned HiGHS 1.9.0 presolve misclassifies some
    # feasible/unbounded LPs (docs/DEFECTS.md, HiGHS presolve row)
    return linprog([float(v) for v in c],
                   A_ub=np.array(a_ub, float) if a_ub else None,
                   b_ub=np.array(b_ub, float) if b_ub else None,
                   A_eq=np.array(a_eq, float) if a_eq else None,
                   b_eq=np.array(b_eq, float) if b_eq else None,
                   bounds=(0, None), method="highs",
                   options={"presolve": False})


_degenerate_row = st.lists(st.integers(-4, 5), min_size=1, max_size=6)


@st.composite
def _degenerate_lp(draw):
    """LPs biased toward degeneracy: duplicated rows, zero rows, b = 0."""
    n = draw(st.integers(1, 5))
    c = draw(st.lists(st.integers(-4, 6), min_size=n, max_size=n))
    m = draw(st.integers(1, 5))
    rows = [draw(_degenerate_row) for _ in range(m)]
    rows = [r + [0] * (n - len(r)) if len(r) < n else r[:n] for r in rows]
    if draw(st.booleans()) and rows:
        rows.append(list(rows[0]))                    # duplicated row
    if draw(st.booleans()):
        rows[0] = [0] * n                             # zero row
    senses = [draw(st.sampled_from(["<=", "<=", ">=", "=="])) for _ in rows]
    b = [draw(st.integers(-3, 10)) for _ in rows]
    if draw(st.booleans()):
        b[0] = 0
    return c, rows, b, senses


@given(_degenerate_lp())
@CI
def test_simplex_matches_linprog_on_degenerate_lps(lp):
    c, A, b, senses = lp
    r = solve_lp(c, A, b, senses)
    o = _linprog_oracle(c, A, b, senses)
    expected = {0: LPStatus.OPTIMAL, 2: LPStatus.INFEASIBLE,
                3: LPStatus.UNBOUNDED}.get(o.status)
    assert expected is not None, f"oracle status {o.status}"
    assert r.status == expected, (c, A, b, senses, r.status, expected)
    if r.status == LPStatus.OPTIMAL:
        assert float(r.objective) == pytest.approx(o.fun, rel=1e-7, abs=1e-7)


@given(_degenerate_lp())
@CI
def test_simplex_solution_is_feasible_and_attains(lp):
    """The returned x satisfies every row exactly and attains the
    reported objective (exact rational arithmetic, no tolerance)."""
    c, A, b, senses = lp
    r = solve_lp(c, A, b, senses)
    if r.status is not LPStatus.OPTIMAL:
        return
    for row, rhs, sense in zip(A, b, senses):
        lhs = sum(Fraction(ai) * xi for ai, xi in zip(row, r.x))
        if sense == "<=":
            assert lhs <= rhs
        elif sense == ">=":
            assert lhs >= rhs
        else:
            assert lhs == rhs
    assert all(xi >= 0 for xi in r.x)
    assert sum(Fraction(ci) * xi for ci, xi in zip(c, r.x)) == r.objective
