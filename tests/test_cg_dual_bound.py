"""Opt-in Lagrangian dual bound (BRAIN_CG_DUAL_BOUND=1, default OFF)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "packages" / "brain-core"))
from brain_core.rolling import coupled_dw as D  # noqa: E402

COLS = [[{"cost": 5.0, "mat": {"m": 1.0}, "lab": {}},
         {"cost": 6.0, "mat": {"m": 0.5}, "lab": {}}],
        [{"cost": 7.0, "mat": {"m": 1.0}, "lab": {}}]]


def test_default_is_off():
    assert D.DUAL_BOUND is False


def test_bound_equals_master_value_at_optimal_duals_and_exact_pricing():
    obj, u, sigma, art, st, lam = D._solve_master(COLS, ["m"], [10.0])
    # exact pricing over the same columns: plant minima of cost - u.usage
    priced = [min(c["cost"] - u[0] * c["mat"]["m"] for c in cs)
              for cs in COLS]
    L = D.lagrangian_bound(u, [10.0], priced)
    assert L is not None and abs(L - obj) < 1e-6 * max(1.0, abs(obj))


def test_bound_never_exceeds_a_feasible_value_for_any_nonpositive_u():
    # feasible value: each plant picks its cheapest column, usage within cap
    feas = 5.0 + 7.0
    for uu in (0.0, -0.5, -3.0, -100.0):
        priced = [min(c["cost"] - uu * c["mat"]["m"] for c in cs)
                  for cs in COLS]
        L = D.lagrangian_bound(np.array([uu]), [10.0], priced)
        assert L <= feas + 1e-9


def test_positive_dual_or_missing_pricing_gives_none():
    assert D.lagrangian_bound(np.array([0.5]), [10.0], [1.0, 2.0]) is None
    assert D.lagrangian_bound(np.array([-1.0]), [10.0], [1.0, None]) is None


def test_bound_is_below_a_wrongly_high_master_value():
    # a suboptimal 'optimal' master reports obj above the true optimum;
    # L(u) at ANY u <= 0 stays a valid bound, so it cannot exceed the truth
    obj, u, sigma, art, st, lam = D._solve_master(COLS, ["m"], [10.0])
    wrong_u = np.array([u[0] * 0.5])
    priced = [min(c["cost"] - wrong_u[0] * c["mat"]["m"] for c in cs)
              for cs in COLS]
    assert D.lagrangian_bound(wrong_u, [10.0], priced) <= obj + 1e-9
