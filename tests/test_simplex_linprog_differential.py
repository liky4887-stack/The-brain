"""Exact simplex vs scipy.linprog (HiGHS) on seeded random LPs.

The existing simplex oracle (tests/test_simplex.py) is brute-force
vertex enumeration written in this repo; this file adds an independent
third-party implementation as the oracle, which catches shared-author
convention blind spots (sense handling, negative right-hand sides).
Seeded and deterministic; statuses must agree exactly and optimal
objectives within float tolerance (the simplex is exact rational).
"""
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.lp.simplex import LPStatus, solve_lp


def _linprog_oracle(c, A, b, senses):
    """Independent oracle: the same LP via HiGHS (scipy.optimize.linprog)."""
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
    # presolve=False: with presolve on, HiGHS 1.9.0 misclassifies the
    # seeded trial-114 instance below (feasible, unbounded) as
    # INFEASIBLE; without presolve it agrees with the exact simplex.
    # Recorded in docs/DEFECTS.md (HiGHS presolve row).
    res = linprog(
        [float(v) for v in c],
        A_ub=np.array(a_ub, float) if a_ub else None,
        b_ub=np.array(b_ub, float) if b_ub else None,
        A_eq=np.array(a_eq, float) if a_eq else None,
        b_eq=np.array(b_eq, float) if b_eq else None,
        bounds=(0, None), method="highs", options={"presolve": False})
    return res


def test_status_and_objective_agree_with_linprog():
    rng = random.Random(20261216)
    counts = {LPStatus.OPTIMAL: 0, LPStatus.INFEASIBLE: 0, LPStatus.UNBOUNDED: 0}
    for trial in range(250):
        n = rng.randint(1, 6)
        m = rng.randint(1, 6)
        c = [rng.randint(-4, 6) for _ in range(n)]
        A = [[rng.randint(-4, 5) for _ in range(n)] for _ in range(m)]
        senses = [rng.choice(["<=", "<=", ">=", "=="]) for _ in range(m)]
        if trial % 2 == 0:
            # feasible-by-construction half: every <= row admits the
            # origin and every >= / == row admits a known point x0
            x0 = [rng.randint(0, 4) for _ in range(n)]
            b = []
            for row, sense in zip(A, senses):
                if sense == "<=":
                    b.append(sum(max(0, v) for v in row) + rng.randint(0, 5))
                else:
                    b.append(sum(r * x for r, x in zip(row, x0)))
        else:
            b = [rng.randint(-5, 15) for _ in range(m)]
        r = solve_lp(c, A, b, senses)
        o = _linprog_oracle(c, A, b, senses)
        counts[r.status] += 1
        expected = {0: LPStatus.OPTIMAL, 2: LPStatus.INFEASIBLE,
                    3: LPStatus.UNBOUNDED}.get(o.status)
        assert expected is not None, f"trial {trial}: oracle status {o.status}"
        assert r.status == expected, (
            f"trial {trial}: simplex {r.status} vs linprog {expected} "
            f"(c={c}, A={A}, b={b}, senses={senses})")
        if r.status == LPStatus.OPTIMAL:
            assert float(r.objective) == pytest.approx(o.fun, rel=1e-7, abs=1e-7), (
                f"trial {trial}: simplex {float(r.objective)} vs linprog {o.fun}")
    # the sample must actually exercise all three statuses
    assert counts[LPStatus.OPTIMAL] >= 100, counts
    assert counts[LPStatus.INFEASIBLE] >= 5, counts
    assert counts[LPStatus.UNBOUNDED] >= 5, counts


def test_known_negative_rhs_flip_case():
    # b < 0 rows are flipped internally (sec. 4.6); lock against HiGHS.
    # min -(x1+x2) s.t. -x1-2x2 >= -4 (i.e. x1+2x2 <= 4): optimum (4,0).
    c, A, b = [-1, -1], [[-1, -2]], [-4]
    r = solve_lp(c, A, b, [">="])
    o = _linprog_oracle(c, A, b, [">="])
    assert r.status == LPStatus.OPTIMAL
    assert r.objective == Fraction(-4)
    assert float(r.objective) == pytest.approx(o.fun, rel=1e-9)
    assert -r.x[0] - 2 * r.x[1] == Fraction(-4)  # binding row
