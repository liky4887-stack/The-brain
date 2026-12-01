"""Report-only consistency check in solve_mip (2026-12-01).

Evidence: docs/HIGHS-OPTIMAL-INCONSISTENT.md. The solve path and the
returned x / objective / status / gap / dual_bound / node_count are
unchanged; only two NEW keys are added (gap_from_solution,
status_consistency)."""
from pathlib import Path

import numpy as np
import pytest

from brain_core.solvers import highs_mip
from brain_core.solvers.highs_mip import (MIP, OPTIMAL_CONSISTENCY_TOL,
                                          optimal_consistency, solve_mip)

FIXTURE = Path(__file__).parent / "data" / "highs_optimal_inconsistent_w3_v2.npz"


def _w3_mip():
    z = np.load(FIXTURE, allow_pickle=False)
    return MIP("w3", z["c"], z["A"], tuple(str(s) for s in z["sense"]),
               z["rhs"], z["lb"], z["ub"], z["integrality"])


def test_label_function_cases():
    assert optimal_consistency(0, 100.0, 100.0) == (0.0, "consistent")
    g, lab = optimal_consistency(0, 129700500.0, 125300549.99996813)
    assert lab == "optimal-inconsistent" and g == pytest.approx(0.0339239, rel=1e-4)
    # within tolerance on either side stays consistent
    assert optimal_consistency(0, 1e6, 1e6 - 0.5)[1] == "consistent"   # 5e-7
    assert optimal_consistency(0, 1e6, 1e6 - 5.0)[1] == "optimal-inconsistent"
    # bound ABOVE the objective by more than tol is also flagged
    assert optimal_consistency(0, 1e6, 1e6 + 5.0)[1] == "optimal-inconsistent"
    # small objectives use the max(1, |obj|) denominator
    assert optimal_consistency(0, 0.0, -2e-6)[1] == "optimal-inconsistent"
    assert optimal_consistency(0, 0.0, -5e-7)[1] == "consistent"
    # not-checked: limit exit / infeasible status, no incumbent, no bound
    assert optimal_consistency(1, 10.0, 1.0) == (None, "not-checked")
    assert optimal_consistency(0, None, 1.0) == (None, "not-checked")
    assert optimal_consistency(0, 10.0, None) == (None, "not-checked")
    assert OPTIMAL_CONSISTENCY_TOL == 1e-6


class _Res:
    def __init__(self, status, x, bound, gap=0.0, nodes=7,
                 msg="Optimization terminated successfully. (HiGHS Status 7: Optimal)"):
        self.status, self.x, self.message = status, x, msg
        self.mip_dual_bound, self.mip_gap, self.mip_node_count = bound, gap, nodes
        self.fun = None


def _tiny():
    return MIP("t", np.array([1.0, 1.0]), np.array([[1.0, 1.0]]), ("G",),
               np.array([2.0]), np.zeros(2), np.full(2, 10.0), np.array([1, 1]))


def test_inconsistent_case_changes_label_only(monkeypatch):
    """Solver says Optimal + gap 0, but the returned x is worse than the
    reported bound (the observed HiGHS behaviour, replayed)."""
    import scipy.optimize
    x = np.array([2.0, 1.0])            # objective 3, bound claimed 2
    monkeypatch.setattr(scipy.optimize, "milp", lambda *a, **k: _Res(0, x, 2.0))
    r = solve_mip(_tiny())
    assert r["status"].endswith("(HiGHS Status 7: Optimal)")   # untouched
    assert r["gap"] == 0.0 and r["objective"] == 3.0 and r["dual_bound"] == 2.0
    assert r["node_count"] == 7 and r["x"] is x
    assert r["status_consistency"] == "optimal-inconsistent"
    assert r["gap_from_solution"] == pytest.approx(1.0 / 3.0)


def test_normal_optimal_and_limit_exit_unchanged(monkeypatch):
    import scipy.optimize
    x = np.array([1.0, 1.0])
    monkeypatch.setattr(scipy.optimize, "milp", lambda *a, **k: _Res(0, x, 2.0))
    r = solve_mip(_tiny())
    assert r["status_consistency"] == "consistent" and r["gap_from_solution"] == 0.0
    # time-limit exit with an incumbent: never labelled inconsistent
    lim = "Time limit reached. (HiGHS Status 13: Time limit reached)"
    monkeypatch.setattr(scipy.optimize, "milp", lambda *a, **k: _Res(1, np.array([3.0, 3.0]), 2.0, gap=2.0, msg=lim))
    r = solve_mip(_tiny())
    assert r["status"] == lim and r["status_consistency"] == "not-checked"
    assert r["gap_from_solution"] is None and r["objective"] == 6.0
    # no incumbent: the old return shape, no new keys
    monkeypatch.setattr(scipy.optimize, "milp", lambda *a, **k: _Res(1, None, 2.0, msg=lim))
    r = solve_mip(_tiny())
    assert set(r) == {"status", "objective", "x", "dual_bound"} and r["x"] is None


def test_real_model_invariant_and_unchanged_solution():
    """Real MODEL001 window-3 MIP (anonymised real-derived, CC BY 4.0).
    HiGHS behaviour can differ by build/threads, so the test pins the
    INVARIANT (label == tolerance rule on the recomputed objective) and that
    the returned fields equal a direct scipy milp call, not the HiGHS
    outcome itself."""
    from scipy.optimize import Bounds, LinearConstraint, milp
    mip = _w3_mip()
    r = solve_mip(mip, time_limit_s=60.0, mip_rel_gap=0.0)
    sense = np.array(mip.sense)
    lo = np.where(sense == "G", mip.rhs, -np.inf)
    hi = np.where(sense == "L", mip.rhs, np.inf)
    eq = sense == "E"
    lo[eq] = hi[eq] = mip.rhs[eq]
    d = milp(mip.c, integrality=mip.integrality, bounds=Bounds(mip.lb, mip.ub),
             constraints=LinearConstraint(mip.A, lo, hi),
             options={"time_limit": 60.0, "mip_rel_gap": 0.0, "disp": False})
    assert r["status"] == d.message
    assert np.array_equal(r["x"], d.x)                  # same solve path
    assert r["objective"] == float(mip.c @ d.x)
    assert r["gap"] == d.mip_gap and r["dual_bound"] == d.mip_dual_bound
    gap, label = optimal_consistency(int(d.status), r["objective"], r["dual_bound"])
    assert r["gap_from_solution"] == gap and r["status_consistency"] == label
    assert label in ("consistent", "optimal-inconsistent")


def test_module_exposes_tolerance_and_docstring_names_it():
    assert "OPTIMAL_CONSISTENCY_TOL" in highs_mip.solve_mip.__doc__
