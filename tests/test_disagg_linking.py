"""P1-2 disaggregated per-line setup linking (BRAIN_DISAGG_LINKING=1,
default off): exact (same integer optimum as the aggregate-only model)
with an LP relaxation never weaker. Default path is bit-identical.
Fail-before: BRAIN_DISAGG_LINKING did not exist."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "packages" / "brain-core"))


def _plants():
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    return [generate_fnb_factory(FnbParams(
        seed=seed, n_lines=3, n_skus=8, days=2, active_fraction=0.9,
        utilization=util, n_raw_materials=4,
        families=("DAIRY", "BAKERY")))
        for seed, util in ((11, 0.9), (22, 0.95), (33, 0.9))]


def _build(p, flag, monkeypatch):
    from brain_core.rolling.two_level import build_bucket_mip
    if flag is None:
        monkeypatch.delenv("BRAIN_DISAGG_LINKING", raising=False)
    else:
        monkeypatch.setenv("BRAIN_DISAGG_LINKING", flag)
    monkeypatch.setenv("BRAIN_LINKING_M", "v2")
    return build_bucket_mip(p.factory, p.params.horizon_start, 7,
                            p.day_capacity_minutes, 0.1)[0]


def _solve(p, flag, monkeypatch, relax=False):
    from brain_core.solvers.highs_mip import solve_mip
    mip = _build(p, flag, monkeypatch)
    if relax:
        mip = dataclasses.replace(mip, integrality=mip.integrality * 0)
    r = solve_mip(mip, time_limit_s=60.0, mip_rel_gap=0.0)
    assert r["objective"] is not None, r["status"]
    return r["objective"]


def test_default_off_is_bit_identical(monkeypatch):
    for p in _plants():
        a = _build(p, None, monkeypatch)
        b = _build(p, "0", monkeypatch)
        assert len(a.rhs) == len(b.rhs)
        assert (a.c == b.c).all() and (a.rhs == b.rhs).all()
        on = _build(p, "1", monkeypatch)
        assert len(on.rhs) > len(a.rhs)


def test_same_integer_optimum_and_never_weaker_lp(monkeypatch):
    # Safety properties only. Whether the LP bound is STRICTLY tighter is
    # instance-dependent and is exactly what the gated P1-2 experiment
    # measures after the owner's approval; it is not asserted here.
    for p in _plants():
        i_off = _solve(p, "0", monkeypatch)
        i_on = _solve(p, "1", monkeypatch)
        assert i_on == pytest.approx(i_off, rel=1e-7, abs=1e-6)
        l_off = _solve(p, "0", monkeypatch, relax=True)
        l_on = _solve(p, "1", monkeypatch, relax=True)
        assert l_on >= l_off - 1e-6 * max(1.0, abs(l_off))
        assert l_on <= i_on + 1e-6 * max(1.0, abs(i_on))


def test_refused_with_linking_v3(monkeypatch):
    from brain_core.rolling.two_level import build_bucket_mip
    monkeypatch.setenv("BRAIN_DISAGG_LINKING", "1")
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    p = _plants()[0]
    with pytest.raises(ValueError, match="DISAGG_LINKING"):
        build_bucket_mip(p.factory, p.params.horizon_start, 7,
                         p.day_capacity_minutes, 0.1)
