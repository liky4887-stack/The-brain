"""F1 stage 2 (docs/COMPETITOR-COMPARISON.md section 18.4): opt-in
shelf-life stock bound in the bucket MILP. Default None must leave the
model bit-identical."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.rolling import build_bucket_mip, solve_buckets
from tests.test_priority_maxlateness import CAP, CHG, H0, dem, factory


def _mip_digest(mip):
    """Full structural digest of a MIP: matrix contents, senses, rhs,
    bounds, integrality and objective. Two models with equal digests are
    the same model."""
    import hashlib
    h = hashlib.sha256()
    coo = mip.A.tocoo()
    for arr in (coo.row, coo.col, coo.data, mip.c, mip.lb, mip.ub,
                mip.integrality, mip.rhs):
        h.update(np.ascontiguousarray(arr).tobytes())
    h.update("".join(mip.sense).encode())
    h.update("".join(mip.row_family or ()).encode())
    return h.hexdigest()


def test_default_is_bit_identical():
    f = factory([dem("D1", "A", 3, 80)], skus=("A",))
    base, _ = build_bucket_mip(f, H0, 3, CAP, CHG)
    z, _ = build_bucket_mip(f, H0, 3, CAP, CHG, shelf_days=None)
    assert _mip_digest(base) == _mip_digest(z)
    # and the solved plans are identical too
    rb = solve_buckets(f, H0, 3, CAP, CHG)
    rz = solve_buckets(f, H0, 3, CAP, CHG, shelf_days=None)
    assert rb.qty == rz.qty and rb.objective == rz.objective


def _two_day_demand():
    # A needs two line-days (200 units, 100 per day) due end of day
    # index 1 (dem day 2). Meeting it needs production on day 0, held as
    # stock for one day.
    return factory([dem("DA", "A", 2, 200)], skus=("A",))


def test_without_bound_stock_is_held():
    r = solve_buckets(_two_day_demand(), H0, 3, CAP, CHG)
    a0 = sum(q for (s, t, l), q in r.qty.items() if s == "A" and t == 0)
    assert a0 == 100.0 and r.status.startswith("Optimization terminated")


def test_bound_blocks_early_stock():
    # shelf 0 bans stock: day-0 production cannot be held, so half the
    # demand goes late instead (the model stays feasible)
    r = solve_buckets(_two_day_demand(), H0, 3, CAP, CHG,
                      shelf_days={"A": 0})
    a0 = sum(q for (s, t, l), q in r.qty.items() if s == "A" and t == 0)
    assert a0 == 0.0
    assert r.status.startswith("Optimization terminated")
    # the second half is produced one day late, never early
    assert sum(q for (s, t, l), q in r.qty.items() if s == "A") == 200.0
    a2 = sum(q for (s, t, l), q in r.qty.items() if s == "A" and t == 2)
    assert a2 == 100.0


def test_consumption_at_shelf_age_allowed():
    # shelf 1: production on day 0 (age 1 at the due day) is allowed
    r = solve_buckets(_two_day_demand(), H0, 3, CAP, CHG,
                      shelf_days={"A": 1})
    a0 = sum(q for (s, t, l), q in r.qty.items() if s == "A" and t == 0)
    assert a0 == 100.0


def test_never_infeasible_backlog_instead():
    # shelf 0 bans all stock; more demand than one line-day still solves
    f = factory([dem("D1", "A", 2, 250)], skus=("A",))
    r = solve_buckets(f, H0, 3, CAP, CHG, shelf_days={"A": 0})
    assert r.status.startswith("Optimization terminated")


def test_v3_rejects_shelf_days(monkeypatch):
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    f = factory([dem("D1", "A", 2, 50)], skus=("A",))
    with pytest.raises(NotImplementedError):
        build_bucket_mip(f, H0, 2, CAP, CHG, shelf_days={"A": 1})
