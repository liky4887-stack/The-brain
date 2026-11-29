"""Opt-in master dual check (BRAIN_CG_MASTER_CHECK=1, default OFF)."""
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                       / "packages" / "brain-core"))
from brain_core.rolling import coupled_dw as D  # noqa: E402
import scipy.optimize as so  # noqa: E402

COLS = [[{"cost": 5.0, "mat": {"m": 1.0}, "lab": {}},
         {"cost": 6.0, "mat": {"m": 0.5}, "lab": {}}],
        [{"cost": 7.0, "mat": {"m": 1.0}, "lab": {}}]]
real = so.linprog


def _bad_when_presolve(monkeypatch):
    """Presolve-on solves return duals that leave a column with negative
    reduced cost (the measured failure shape); presolve-off is real."""
    def f(*a, **k):
        r = real(*a, **k)
        if (k.get("options") or {}).get("presolve") is False:
            return r
        m = np.asarray(r.ineqlin.marginals).copy() + 1.0   # u too high
        return SimpleNamespace(
            status=r.status, x=r.x, fun=r.fun, message=r.message,
            ineqlin=SimpleNamespace(marginals=m), eqlin=r.eqlin)
    monkeypatch.setattr(so, "linprog", f)


def test_default_is_off_and_unchanged(monkeypatch):
    assert D.MASTER_DUAL_CHECK is False
    base = D._solve_master(COLS, ["m"], [10.0])
    _bad_when_presolve(monkeypatch)
    out = D._solve_master(COLS, ["m"], [10.0])
    assert out[4] == "optimal" and out[0] == base[0]


def test_check_on_healthy_master_is_identical(monkeypatch):
    base = D._solve_master(COLS, ["m"], [10.0])
    monkeypatch.setattr(D, "MASTER_DUAL_CHECK", True)
    out = D._solve_master(COLS, ["m"], [10.0])
    assert out[4] == "optimal" and out[0] == base[0]
    assert np.array_equal(out[1], base[1]) and np.array_equal(out[2], base[2])


def test_check_on_violation_resolves_without_presolve(monkeypatch):
    base = D._solve_master(COLS, ["m"], [10.0])
    _bad_when_presolve(monkeypatch)
    monkeypatch.setattr(D, "MASTER_DUAL_CHECK", True)
    out = D._solve_master(COLS, ["m"], [10.0])
    assert out[0] == base[0]
    assert "dual check" in out[4] and "; used" in out[4], out[4]
