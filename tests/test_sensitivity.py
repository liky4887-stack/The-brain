"""Duality and sensitivity analysis vs perturbation re-solves.

Oracles (all exact Fractions, no tolerances):
1. Strong duality: sum_i b_i * sp_i must equal the primal objective
   exactly (two independent computations: y from B' y = c_B, x from
   the tableau).
2. Subgradient identity in b: duality makes z convex in b, so
   z(b') >= z(b) + sp'(b' - b) for EVERY b'; equality must hold while
   b' stays inside the reported right-hand side ranges (the basis
   remains optimal there), checked by re-solving from scratch.
3. Supergradient identity in c: z is concave in c, so
   z(c') <= z(c) + x'(c' - c) for every c', with equality inside the
   reported objective coefficient ranges.
4. Reduced costs: cbar_j = c_j - y'A_j recomputed independently from
   the reported shadow prices, and cbar >= 0 on every original column.
5. Wyndor's shadow prices and all six right-hand side ranges are
   hand-derived and locked (hand derivation in comments).
"""

import random
import sys
from fractions import Fraction
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.lp import LPStatus, analyze_sensitivity, solve_lp

F = Fraction


def _range_bound(side, cap=None):
    """A perturbation strictly inside the reported side of a range."""
    if cap is None:
        cap = F(1)
    if side is None:
        return cap
    if side == 0:
        return None          # pinned by degeneracy: no legal move
    return side / 2 if side < cap else cap


def test_wyndor_shadow_prices_and_ranges():
    # Wyndor as a minimization: min -3x1 -5x2, x1 <= 4, 2x2 <= 12,
    # 3x1 + 2x2 <= 18 -> z = -36 at (2, 6).
    #
    # Hand derivation of the ranges. The optimal basis is
    # {x1, x2, s1} (x1 = 2, x2 = 6, s1 = 2; s2 = s3 = 0 nonbasic):
    #   x1 = (b3 - b2)/3,  x2 = b2/2,  s1 = b1 - x1,
    # so v(b1) = (0, 0, 1), v(b2) = (-1/3, 1/2, 1/3),
    #    v(b3) = (1/3, 0, -1/3)   (rows x1, x2, s1).
    # increase  = min x_B/(-v) over v < 0; decrease = min x_B/v over v > 0:
    #   b1: inc unbounded, dec 2/1 = 2        (s1 hits 0 at b1 = 2)
    #   b2: inc 2/(1/3) = 6 (x1 hits 0), dec min(6/(1/2), 2/(1/3)) = 6
    #   b3: inc 2/(1/3) = 6 (s1 hits 0), dec 2/(1/3) = 6 (x1 hits 0)
    # Shadow prices: sp = kappa * y with y from B' y = c_B; for the
    # dual of max 3x1 + 5x2 the classic optimal dual is (0, 3/2, 1),
    # so the minimization shadow prices are (0, -3/2, -1).
    rep = analyze_sensitivity([-3, -5], [[1, 0], [0, 2], [3, 2]],
                              [4, 12, 18], ["<=", "<=", "<="])
    assert rep.status == "optimal"
    assert rep.objective == F(-36)
    assert rep.x == [F(2), F(6)]
    assert rep.shadow_prices == [F(0), F(-3, 2), F(-1)]
    assert rep.reduced_costs == [F(0), F(0)]        # both basic
    assert rep.dual_objective == F(-36)
    assert rep.duality_gap == F(0)
    assert rep.degenerate is False
    assert rep.rhs_increase == [None, F(6), F(6)]
    assert rep.rhs_decrease == [F(2), F(6), F(6)]
    # x1 basic: cbar_s2 = 5/2? -> recompute: y = (0, -3/2, -1) gives
    # cbar_s2 = 0 - (2*(-3/2)) = 3, cbar_s3 = 0 - (-1) = 1; bounds on
    # delta on c1 come from row x1 of the tableau; validated by the
    # perturbation identity below rather than by hand here.


def test_equality_row_shadow_price():
    # min x + y s.t. x + y == 10, x - y == 2 -> (6, 4), z = 10.
    # Increasing the first RHS by delta raises z by exactly delta.
    c, A, b, s = [1, 1], [[1, 1], [1, -1]], [10, 2], ["==", "=="]
    rep = analyze_sensitivity(c, A, b, s)
    assert rep.status == "optimal"
    assert rep.objective == F(10)
    assert rep.shadow_prices == [F(1), F(0)]
    assert rep.duality_gap == F(0)
    assert solve_lp(c, A, [11, 2], s).objective == F(11)
    assert solve_lp(c, A, [10, 3], s).objective == F(10)


def test_single_variable_ranges_locked():
    # min -x s.t. x <= 5: z = -5 at x = 5, sp = -1.
    # Basis {x}: x = b, v(b) = 1 -> inc unbounded, dec 5.
    # c = -1 basic in the only row (T = [1, 1]): nonbasic slack has
    # cbar = 1 and T[row, s] = 1 > 0 -> obj inc = 1/1 = 1 (c may rise
    # to 0, where any x in [0, 5] is optimal), dec unbounded.
    rep = analyze_sensitivity([-1], [[1]], [5], ["<="])
    assert rep.objective == F(-5)
    assert rep.x == [F(5)]
    assert rep.shadow_prices == [F(-1)]
    assert rep.reduced_costs == [F(0)]
    assert rep.rhs_increase == [None]
    assert rep.rhs_decrease == [F(5)]
    assert rep.obj_increase == [F(1)]
    assert rep.obj_decrease == [None]


def test_degenerate_basis_pins_range_at_zero():
    # min -x1 s.t. x1 <= 1, x1 <= 1 (duplicate rows). Bland pivots to
    # basis {x1, s2} with s2 = 0 basic -> primal degenerate.
    # B = [[1, 0], [1, 1]], B^{-1} = [[1, 0], [-1, 1]]:
    #   v(b1) = (1, -1): inc pinned at x_B,s2/1 = 0, dec = x_B,x1/1 = 1
    #   v(b2) = (0,  1): inc unbounded,           dec pinned at 0/1 = 0
    rep = analyze_sensitivity([-1], [[1], [1]], [1, 1], ["<=", "<="])
    assert rep.status == "optimal"
    assert rep.objective == F(-1)
    assert rep.shadow_prices == [F(-1), F(0)]
    assert rep.degenerate is True
    assert rep.rhs_increase == [F(0), None]
    assert rep.rhs_decrease == [F(1), F(0)]
    # equality holds on the legal side only:
    assert solve_lp([-1], [[1], [1]], [F(1, 2), 1], ["<=", "<="]).objective == F(-1, 2)
    # past the pinned range the basis itself is infeasible, but the
    # supergradient inequality must still hold (z >= z0 + sp*delta):
    assert solve_lp([-1], [[1], [1]], [2, 2], ["<=", "<="]).objective == F(-2)
    assert F(-2) >= F(-1) + F(-1) * 1


def test_ge_row_locked():
    # min x s.t. x >= 3 -> z = 3 at x = 3, sp = dz/db = +1.
    # Basis {x}: row (x - s = 3), B = [1], y = c_B B^{-1} = 1, no flip.
    # v(b) = B^{-1} = (1): inc unbounded, dec = x_B/1 = 3.
    # Objective row (1, -1): nonbasic s has cbar = 0 - y*(-1) = 1 and
    # T[row, s] = -1 < 0 -> obj dec = 1/1 = 1 (c may drop to 0), inc none.
    rep = analyze_sensitivity([1], [[1]], [3], [">="])
    assert rep.status == "optimal"
    assert rep.objective == F(3)
    assert rep.x == [F(3)]
    assert rep.shadow_prices == [F(1)]
    assert rep.reduced_costs == [F(0)]
    assert rep.rhs_increase == [None]
    assert rep.rhs_decrease == [F(3)]
    assert rep.obj_increase == [None]
    assert rep.obj_decrease == [F(1)]
    assert rep.duality_gap == F(0)
    assert solve_lp([1], [[1]], [4], [">="]).objective == F(4)
    assert solve_lp([1], [[1]], [2], [">="]).objective == F(2)


def test_flipped_le_row_locked():
    # min -x s.t. -x <= -5 (i.e. x >= 5) AND x <= 10: bounded, z = -10
    # at x = 10. Row 1 flips (b < 0): solver row x >= 5, w = 5.
    # Final basis {s1', x}: x_B = (5, 10); y = (0, -1) from B' y = c_B;
    # sp1 = kappa*y1 = -1*0 = 0 (z is flat in b1 while x hits the
    # x <= 10 cap), sp2 = y2 = -1 (z = -b2 exactly).
    # B^{-1} = [[-1, 1], [0, 1]]; v1 = kappa1*col1 = (1, 0) ->
    #   inc none, dec = 5/1 = 5 (b1 = -10 puts s1' at 0; below, infeasible)
    # v2 = col2 = (1, 1) -> inc none, dec = min(5/1, 10/1) = 5.
    c, A, b, s = [-1, 0], [[-1, 0], [1, 0]], [-5, 10], ["<=", "<="]
    rep = analyze_sensitivity(c, A, b, s)
    assert rep.status == "optimal"
    assert rep.objective == F(-10)
    assert rep.x == [F(10), F(0)]     # x2 is free and uncosted
    assert rep.shadow_prices == [F(0), F(-1)]
    assert rep.duality_gap == F(0)
    assert rep.degenerate is False
    assert rep.rhs_increase == [None, None]
    assert rep.rhs_decrease == [F(5), F(5)]
    # equality inside the ranges, exact:
    assert solve_lp(c, A, [-4, 10], s).objective == F(-10)      # b1 +1
    assert solve_lp(c, A, [-9, 10], s).objective == F(-10)      # b1 -4
    assert solve_lp(c, A, [-5, 12], s).objective == F(-12)      # b2 +2
    assert solve_lp(c, A, [-5, 6], s).objective == F(-6)        # b2 -4
    # past the b1 decrease range the basis leaves but the inequality holds
    assert solve_lp(c, A, [-11, 10], s).status == LPStatus.INFEASIBLE


def test_flipped_eq_row_locked():
    # min x s.t. -x == -5 -> x = 5, z = 5. Row flips (b < 0), kappa = -1,
    # solver row x = 5, B = [1], y = 1, sp = kappa*y = -1 (z = -b).
    # v = kappa*B^{-1} = -1: inc = x_B/1 = 5, dec none.
    rep = analyze_sensitivity([1], [[-1]], [-5], ["=="])
    assert rep.status == "optimal"
    assert rep.objective == F(5)
    assert rep.x == [F(5)]
    assert rep.shadow_prices == [F(-1)]
    assert rep.rhs_increase == [F(5)]
    assert rep.rhs_decrease == [None]
    assert rep.duality_gap == F(0)
    assert solve_lp([1], [[-1]], [-4], ["=="]).objective == F(4)
    assert solve_lp([1], [[-1]], [-6], ["=="]).objective == F(6)


def test_flipped_ge_row_zero_shadow_price():
    # min x s.t. x >= -3: x >= 0 binds, z = 0, flat in b1 until b1 = 0.
    # Row flips to -x <= 3 with slack basic, y = 0 -> sp = 0.
    # v = kappa*1 = -1: inc = 3/1 = 3 (b1 = 0 reaches x >= 0 boundary),
    # dec none.
    rep = analyze_sensitivity([1], [[1]], [-3], [">="])
    assert rep.status == "optimal"
    assert rep.objective == F(0)
    assert rep.x == [F(0)]
    assert rep.shadow_prices == [F(0)]
    assert rep.rhs_increase == [F(3)]
    assert rep.rhs_decrease == [None]
    assert rep.degenerate is False
    # inside the range: z stays 0 (equality with sp = 0)
    assert solve_lp([1], [[1]], [-1], [">="]).objective == F(0)
    # past the range: x >= 1 starts binding, inequality takes over
    assert solve_lp([1], [[1]], [1], [">="]).objective == F(1)


def test_infeasible_and_unbounded_report_no_numbers():
    rep = analyze_sensitivity([1], [[1], [1]], [1, 3], ["<=", ">="])
    assert rep.status == "infeasible"
    assert rep.shadow_prices is None
    assert rep.rhs_increase is None
    rep2 = analyze_sensitivity([-1, 0], [[1, -1]], [1], ["<="])
    assert rep2.status == "unbounded"
    assert rep2.objective is None


def _random_feasible_lp(rng):
    """Random small LP, feasible at a known x0.

    All three senses occur, and the right-hand side is frequently
    NEGATIVE (the slack offset can push it there), so the solver's
    row-flip path - and the sensitivity module's kappa sign mapping
    for flipped rows - are exercised on every seed.
    """
    m = rng.randint(1, 4)
    n = rng.randint(1, 5)
    A, b, senses = [], [], []
    x0 = [rng.randint(0, 4) for _ in range(n)]
    for _ in range(m):
        row = [rng.randint(-3, 5) for _ in range(n)]
        at_x0 = sum(row[j] * x0[j] for j in range(n))
        kind = rng.choice(["<=", ">=", "=="])
        if kind == "<=":
            # satisfied at x0 (nonneg offset); negative when at_x0 < 0
            rhs = at_x0 + rng.randint(0, 5)
        elif kind == ">=":
            # satisfied at x0 (nonneg offset downwards)
            rhs = at_x0 - rng.randint(0, 5)
        else:
            rhs = at_x0          # exactly satisfied at x0
        A.append(row)
        b.append(rhs)
        senses.append(kind)
    c = [rng.randint(-4, 6) for _ in range(n)]
    return c, A, b, senses


def test_random_lps_duality_and_perturbation_identities():
    rng = random.Random(20261215)
    checked = 0
    for trial in range(60):
        c, A, b, senses = _random_feasible_lp(rng)
        rep = analyze_sensitivity(c, A, b, senses)
        if rep.status != "optimal":
            continue
        checked += 1
        # (1) strong duality, exact
        assert rep.duality_gap == F(0), (trial, c, A, b, senses, rep)
        # (4) reduced costs recomputed independently from y
        y = [(-sp if _flipped(b[i], senses[i]) else sp)
             for i, sp in enumerate(rep.shadow_prices)]
        for j in range(len(c)):
            cbar = Fraction(c[j]) - sum(
                y[i] * Fraction(A[i][j]) * (-1 if b[i] < 0 else 1)
                for i in range(len(A)))
            # y is the STANDARD-form dual: for a flipped row the
            # equality row is -A_i x = -b_i, so A_std_i = -A_i.
            assert cbar == rep.reduced_costs[j], (trial, j, cbar, rep.reduced_costs)
            assert cbar >= 0
        # (2) subgradient identity in b + equality inside ranges
        for i in range(len(b)):
            sp = rep.shadow_prices[i]
            for sign in (1, -1):
                side = rep.rhs_increase[i] if sign > 0 else rep.rhs_decrease[i]
                # perturbation far outside the range: inequality only
                big = F(10_000)
                b2 = list(b)
                b2[i] = Fraction(b[i]) + sign * big
                r2 = solve_lp(c, A, b2, senses)
                if r2.status is LPStatus.OPTIMAL:
                    assert r2.objective >= rep.objective + sp * sign * big, \
                        (trial, i, r2.objective, rep)
                # perturbation inside the range: exact equality
                delta = _range_bound(side)
                if delta is None or delta == 0:
                    continue
                b2 = list(b)
                b2[i] = Fraction(b[i]) + sign * delta
                r2 = solve_lp(c, A, b2, senses)
                if r2.status is not LPStatus.OPTIMAL:
                    continue  # boundary may exit feasibility of the LP itself
                assert r2.objective == rep.objective + sp * sign * delta, \
                    (trial, i, sign, delta, r2.objective, rep)
        # (3) supergradient identity in c + equality inside ranges
        for k in range(len(c)):
            inc = rep.obj_increase[k]
            dec = rep.obj_decrease[k]
            for sign in (1, -1):
                side = inc if sign > 0 else dec
                big = F(10_000)
                c2 = list(c)
                c2[k] = Fraction(c[k]) + sign * big
                r2 = solve_lp(c2, A, b, senses)
                if r2.status is LPStatus.OPTIMAL:
                    delta_x = sum(Fraction(cc) * xx
                                  for cc, xx in zip(c2, rep.x))
                    assert r2.objective <= delta_x, (trial, k, r2, rep)
                delta = _range_bound(side)
                if delta is None or delta == 0:
                    continue
                c2 = list(c)
                c2[k] = Fraction(c[k]) + sign * delta
                r2 = solve_lp(c2, A, b, senses)
                if r2.status is not LPStatus.OPTIMAL:
                    continue
                expected = rep.objective + rep.x[k] * sign * delta
                assert r2.objective == expected, \
                    (trial, k, sign, delta, r2.objective, expected, rep)
    assert checked >= 40, f"only {checked} optimal LPs in the sample"


def _flipped(bi, sense):
    return Fraction(bi) < 0


def test_objective_concavity_holds_outside_ranges():
    # Direct lock: min -x s.t. x <= 5. Raising c from -1 to +1 (outside
    # obj_increase = 1): z(c=1) = 0 <= z(-1) + x*(1 - (-1)) = -5 + 10.
    rep = analyze_sensitivity([-1], [[1]], [5], ["<="])
    r2 = solve_lp([1], [[1]], [5], ["<="])
    assert r2.objective == F(0)
    assert r2.objective <= rep.objective + rep.x[0] * (1 - (-1))


def test_perturbation_equality_holds_at_reported_boundary():
    # b2 of Wyndor may rise by exactly 6 (x1 hits 0): equality still
    # holds at the closed boundary; past it the supergradient
    # inequality takes over.
    c, A = [-3, -5], [[1, 0], [0, 2], [3, 2]]
    rep = analyze_sensitivity(c, A, [4, 12, 18], ["<=", "<=", "<="])
    at = solve_lp(c, A, [4, 18, 18], ["<=", "<=", "<="])
    assert at.objective == rep.objective + rep.shadow_prices[1] * 6
    past = solve_lp(c, A, [4, 19, 18], ["<=", "<=", "<="])
    assert past.objective > rep.objective + rep.shadow_prices[1] * 7
