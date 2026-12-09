"""P1-1 inventory-state reformulation + (l,S) cover rows
(BRAIN_INV_STATE=1, default off): same integer optimum, LP relaxation
never weaker, default path bit-identical. Fail-before: BRAIN_INV_STATE
did not exist."""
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
        for seed, util in ((11, 0.9), (22, 0.95), (33, 0.6))]


def _build(p, flag, monkeypatch, inv0=None, back0=None):
    from brain_core.rolling.two_level import build_bucket_mip
    if flag is None:
        monkeypatch.delenv("BRAIN_INV_STATE", raising=False)
    else:
        monkeypatch.setenv("BRAIN_INV_STATE", flag)
    monkeypatch.setenv("BRAIN_LINKING_M", "v2")
    return build_bucket_mip(p.factory, p.params.horizon_start, 7,
                            p.day_capacity_minutes, 0.1,
                            inv0=inv0, extra_due_day0=back0)[0]


def _solve(p, flag, monkeypatch, relax=False, inv0=None, back0=None):
    from brain_core.solvers.highs_mip import solve_mip
    mip = _build(p, flag, monkeypatch, inv0=inv0, back0=back0)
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
    # what the gated P1-1 experiment measures after the owner's approval;
    # it is not asserted here.
    for p in _plants():
        i_off = _solve(p, "0", monkeypatch)
        i_on = _solve(p, "1", monkeypatch)
        assert i_on == pytest.approx(i_off, rel=1e-7, abs=1e-6)
        l_off = _solve(p, "0", monkeypatch, relax=True)
        l_on = _solve(p, "1", monkeypatch, relax=True)
        assert l_on >= l_off - 1e-6 * max(1.0, abs(l_off))
        assert l_on <= i_on + 1e-6 * max(1.0, abs(i_on))


def test_exact_with_opening_stock_and_backlog(monkeypatch):
    # inv0 / extra_due_day0 exercise the t=0 balance row.
    p = _plants()[0]
    dem_total = {}
    for d in p.factory.demands:
        dem_total[d.item] = dem_total.get(d.item, 0.0) + d.quantity
    inv0 = {s: q * 0.3 for s, q in dem_total.items()}
    back0 = {s: q * 0.05 for s, q in list(dem_total.items())[:3]}
    i_off = _solve(p, "0", monkeypatch, inv0=inv0, back0=back0)
    i_on = _solve(p, "1", monkeypatch, inv0=inv0, back0=back0)
    assert i_on == pytest.approx(i_off, rel=1e-7, abs=1e-6)


def test_refused_with_linking_v3(monkeypatch):
    from brain_core.rolling.two_level import build_bucket_mip
    monkeypatch.setenv("BRAIN_INV_STATE", "1")
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    p = _plants()[0]
    with pytest.raises(ValueError, match="INV_STATE"):
        build_bucket_mip(p.factory, p.params.horizon_start, 7,
                         p.day_capacity_minutes, 0.1)
