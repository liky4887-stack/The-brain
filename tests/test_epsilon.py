"""Tests for the epsilon-constraint Pareto sweep.

Oracles: a hand-locked front, the independent vertex-enumeration
brute force from tests.test_simplex (no shared code with the sweep),
monotonicity of f1 in epsilon, and dominance filtering.
"""

from fractions import Fraction

import pytest

from brain_core.lp import (EpsilonError, LPStatus, epsilon_sweep,
                           nondominated, solve_lp)
from tests.test_simplex import brute_force_min


def test_locked_front():
    """min x1 s.t. x1 + x2 = 2, x2 <= eps, x >= 0: f1 = 2 - eps on
    [0, 2], capped at 0 beyond."""
    pts = epsilon_sweep([1, 0], [0, 1], [[1, 1]], [2], ["=="],
                        [0, 1, Fraction(3, 2), 5])
    assert [p.f1 for p in pts] == [2, 1, Fraction(1, 2), 0]
    assert [p.f2 for p in pts] == [0, 1, Fraction(3, 2), 2]
    assert pts[1].x == [Fraction(1), Fraction(1)]
    # all four are on the efficient segment; none dominates another
    assert len(nondominated(pts)) == 4


def test_infeasible_eps_are_omitted():
    # min x1 s.t. x1 + x2 = 2, x2 <= eps: eps < 0 is infeasible
    pts = epsilon_sweep([1, 0], [0, 1], [[1, 1]], [2], ["=="], [-1, 1])
    assert len(pts) == 1 and pts[0].epsilon == 1


def test_f1_nonincreasing_in_eps():
    eps = [Fraction(k, 4) for k in range(0, 9)]
    pts = epsilon_sweep([2, 1], [1, 3], [[1, 1], [1, 0]], [10, 4],
                        ["<=", "<="], eps)
    f1s = [p.f1 for p in pts]
    assert f1s == sorted(f1s, reverse=True)


def test_brute_force_vertex_oracle():
    """For each swept eps, tests.test_simplex.brute_force_min (BFS
    enumeration, independent implementation) must return the same
    exact objective as the sweep on tiny random LPs."""
    import random
    rng = random.Random(4242)
    for _ in range(8):
        m, n = rng.randint(2, 4), rng.randint(2, 3)
        A, b, senses = [], [], []
        for _i in range(m):
            row = [rng.randint(-2, 4) for _ in range(n)]
            A.append(row)
            b.append(rng.randint(4, 14))
            senses.append("<=")
        A.append([1] * n); b.append(8); senses.append("<=")  # bound
        c1 = [rng.randint(-4, 4) for _ in range(n)]
        c2 = [rng.randint(1, 5) for _ in range(n)]
        eps_values = [rng.randint(0, 30) for _ in range(6)]
        pts = epsilon_sweep(c1, c2, A, b, senses, eps_values)
        by_eps = {p.epsilon: p for p in pts}
        for eps in eps_values:
            brute = brute_force_min(c1, A + [c2], b + [eps],
                                    senses + ["<="])
            key = Fraction(eps)
            if brute is None:
                # no BFS found: the sweep should have skipped it too
                # (infeasible) or the instance has no vertex - only
                # assert agreement when the sweep produced a point
                assert key not in by_eps
                continue
            assert key in by_eps, (eps, brute)
            assert by_eps[key].f1 == brute


def test_nondominated_filters_and_dedupes():
    pts = epsilon_sweep([1, 0], [0, 1], [[1, 1]], [2], ["=="],
                        [0, 1, 2])
    # inject a dominated duplicate pair
    from brain_core.lp import ParetoPoint
    fat = ParetoPoint(x=[Fraction(9), Fraction(9)], f1=Fraction(9),
                      f2=Fraction(9), epsilon=Fraction(99))
    dup = pts[0]
    nd = nondominated(pts + [fat, dup])
    assert (Fraction(9), Fraction(9)) not in [(p.f1, p.f2) for p in nd]
    assert len(nd) == 3   # fat dropped, exact dup collapsed


def test_weighted_sum_points_are_on_the_front():
    """Every weighted-sum optimum's objective pair must survive the
    dominance filter of the sweep (supported-point cross-check).

    Instance: x1 + x2 = 10, x <= 6 - a segment whose endpoints
    trade f1 = (3,1)'x against f2 = (1,4)'x (a down-closed set would
    collapse every nonnegative weighted sum to the origin, so the
    equality is load-bearing here)."""
    A = [[1, 1], [1, 0], [0, 1]]
    b = [10, 6, 6]
    senses = ["==", "<=", "<="]
    sweep = nondominated(epsilon_sweep([3, 1], [1, 4], A, b, senses,
                                       range(0, 31)))
    pairs = {(p.f1, p.f2) for p in sweep}
    for lam in range(0, 21):
        c = [3 + lam * 1, 1 + lam * 4]
        r = solve_lp(c, A, b, senses)
        assert r.status is LPStatus.OPTIMAL
        assert r.x is not None
        f1 = Fraction(3) * r.x[0] + Fraction(1) * r.x[1]
        f2 = Fraction(1) * r.x[0] + Fraction(4) * r.x[1]
        assert (f1, f2) in pairs


def test_validation_errors():
    with pytest.raises(EpsilonError):
        epsilon_sweep([], [1], [], [], [], [0])
    with pytest.raises(EpsilonError):
        epsilon_sweep([1], [1, 2], [], [], [], [0])       # length mismatch
    with pytest.raises(EpsilonError):
        epsilon_sweep([1], [1], [[1, 2]], [1], ["<="], [0])  # row width
    with pytest.raises(EpsilonError):
        epsilon_sweep([1], [1], [[1]], [1], ["!!"], [0])     # bad sense
    with pytest.raises(EpsilonError):
        epsilon_sweep([1], [1], [[1]], [1], ["<="], ["x"])   # bad eps
