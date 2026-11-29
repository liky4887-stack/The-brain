"""Linking-M v3 (facility-location coverage reformulation): exact (same
optimum as v2) with an LP relaxation at least as tight. Fail-before: v3 was
not an accepted BRAIN_LINKING_M value."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "packages" / "brain-core"))


def _plants():
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    out = []
    for seed, util in ((11, 0.5), (22, 0.5), (33, 0.6), (44, 0.4)):
        p = generate_fnb_factory(FnbParams(
            seed=seed, n_lines=3, n_skus=8, days=2, active_fraction=0.9,
            utilization=util, n_raw_materials=4,
            families=("DAIRY", "BAKERY")))
        out.append(p)
    return out


def _solve(p, version, monkeypatch, relax=False):
    from brain_core.rolling.two_level import build_bucket_mip
    from brain_core.solvers.highs_mip import solve_mip
    monkeypatch.setenv("BRAIN_LINKING_M", version)
    mip, _ = build_bucket_mip(p.factory, p.params.horizon_start, 7,
                              p.day_capacity_minutes, 0.1)
    if relax:
        mip = dataclasses.replace(mip, integrality=mip.integrality * 0)
    r = solve_mip(mip, time_limit_s=60.0, mip_rel_gap=0.0)
    assert r["objective"] is not None, r["status"]
    return r["objective"]


def test_v3_same_integer_optimum_and_tighter_lp(monkeypatch):
    strict = 0
    for p in _plants():
        i2 = _solve(p, "v2", monkeypatch)
        i3 = _solve(p, "v3", monkeypatch)
        assert i3 == pytest.approx(i2, rel=1e-7, abs=1e-6)
        l2 = _solve(p, "v2", monkeypatch, relax=True)
        l3 = _solve(p, "v3", monkeypatch, relax=True)
        assert l3 >= l2 - 1e-6 * max(1.0, abs(l2))
        assert l3 <= i3 + 1e-6 * max(1.0, abs(i3))
        if l3 > l2 + 1e-6 * max(1.0, abs(l2)):
            strict += 1
    assert strict >= 1


def test_v3_refuses_inventory(monkeypatch):
    from brain_core.rolling.two_level import build_bucket_mip
    p = _plants()[0]
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    with pytest.raises(NotImplementedError):
        build_bucket_mip(p.factory, p.params.horizon_start, 7,
                         p.day_capacity_minutes, 0.1,
                         inv0={"SKU-0000": 5.0})
