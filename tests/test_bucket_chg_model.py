"""Opt-in bucket changeover model (BUCKET_CHG_MODEL), spec docs/BUCKET-MODEL-SPEC.md.

Default 'flat' must be bit-identical to main (digest recorded on main
c3dda1e before the change); 'state' is opt-in and must charge a valid
lower bound on changeover time.
"""

import hashlib
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.rolling import two_level as tl
from brain_core.rolling.two_level import (_min_incoming_changeover,
                                          _sku_data, build_bucket_mip,
                                          solve_buckets)
from brain_core.synthetic import FnbParams, generate_fnb_factory

H0 = datetime(2026, 11, 30)
# sha256 of the default-model MIP arrays for seeds 3 and 11, measured on main c3dda1e
MAIN_DIGEST = "19d42394ef30431c192613d740b80f7ee9541b5ed6c71a8c1c8a98c5abe93219"


def _plant(seed):
    return generate_fnb_factory(FnbParams(
        seed=seed, n_lines=2, n_skus=12, days=6, active_fraction=0.9,
        utilization=0.5, n_raw_materials=4, families=("DAIRY", "BAKERY")))


def _digest():
    h = hashlib.sha256()
    for seed in (3, 11):
        p = _plant(seed)
        mip, _ = build_bucket_mip(p.factory, H0, 6, 1440.0, 0.15)
        for a in (mip.c, mip.A.data, mip.A.indices, mip.A.indptr, mip.rhs,
                  mip.lb, mip.ub, mip.integrality):
            h.update(a.tobytes())
        h.update(repr(mip.sense).encode())
    return h.hexdigest()


def test_default_is_flat_and_bit_identical_to_main():
    assert tl.BUCKET_CHG_MODEL == "flat"
    assert _digest() == MAIN_DIGEST


def test_state_model_is_different_and_adds_binaries(monkeypatch):
    p = _plant(3)
    base, _ = build_bucket_mip(p.factory, H0, 6, 1440.0, 0.15)
    monkeypatch.setattr(tl, "BUCKET_CHG_MODEL", "state")
    st, _ = build_bucket_mip(p.factory, H0, 6, 1440.0, 0.15)
    assert len(st.c) > len(base.c)
    assert int(st.integrality.sum()) > int(base.integrality.sum())
    assert _digest() != MAIN_DIGEST


def test_unknown_model_rejected(monkeypatch):
    monkeypatch.setattr(tl, "BUCKET_CHG_MODEL", "bogus")
    p = _plant(3)
    with pytest.raises(ValueError):
        build_bucket_mip(p.factory, H0, 6, 1440.0, 0.15)


def test_state_plan_respects_changeover_lower_bound(monkeypatch):
    monkeypatch.setattr(tl, "BUCKET_CHG_MODEL", "state")
    p = _plant(3)
    res = solve_buckets(p.factory, H0, 6, 1440.0, 0.15, time_limit_s=30.0)
    assert res.qty
    sku = _sku_data(p.factory)
    chg = _min_incoming_changeover(p.factory)
    by_ld = {}
    for (s, t, l), q in res.qty.items():
        by_ld.setdefault((l, t), []).append((s, q))
    for (l, t), lots in by_ld.items():
        prod = sum(q / sku[s][0] for s, q in lots)
        states = {sku[s][2] for s, _ in lots if sku[s][2]}
        lb = sum(chg.get(x, 0.0) for x in states) - max(
            (chg.get(x, 0.0) for x in states), default=0.0)
        assert prod + lb <= 1440.0 + 1e-6, (l, t, prod, lb)
