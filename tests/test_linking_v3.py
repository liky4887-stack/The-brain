"""Linking-M v3 (facility-location coverage reformulation): exact (same
optimum as v2) with an LP relaxation at least as tight. Fail-before: v3 was
not an accepted BRAIN_LINKING_M value."""
import dataclasses
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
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


def _solve_buckets(p, version, monkeypatch, inv0, back0):
    from brain_core.rolling.two_level import solve_buckets
    monkeypatch.setenv("BRAIN_LINKING_M", version)
    return solve_buckets(p.factory, p.params.horizon_start, 7,
                         p.day_capacity_minutes, 0.1, time_limit_s=60.0,
                         inv0=inv0, extra_due_day0=back0)


def _stock_constant(p, inv0, back0):
    from brain_core.rolling import ObjectiveWeights
    from brain_core.rolling.two_level import due_day
    days = 7
    dem = {}
    for d in p.factory.demands:
        u = due_day(d.due, p.params.horizon_start)
        if 0 <= u < days:
            dem.setdefault(d.item, [0.0] * days)[u] += d.quantity
    for sk, q in back0.items():
        dem.setdefault(sk, [0.0] * days)[0] += q
    tot = 0.0
    for sk, ds in dem.items():
        if sum(ds) <= inv0.get(sk, 0.0) - 1e-9:
            continue                      # inactive: no columns at all
        cum = 0.0
        for t in range(days):
            cum += ds[t]
            tot += max(0.0, inv0.get(sk, 0.0) - cum)
    return ObjectiveWeights().early * tot


def test_v3_with_opening_stock_and_backlog_same_optimum(monkeypatch):
    """Rolling-window inputs (inv0, extra_due_day0): the objective
    recomputed from the assignment is the same at the optimum for v2
    and v3 (the opening-stock holding charge is a constant)."""
    from brain_core.rolling.two_level import _sku_data
    checked = 0
    for p in _plants():
        skus = sorted(_sku_data(p.factory))[:3]
        inv0 = {skus[0]: 40.0, skus[1]: 5000.0}      # partial and total cover
        back0 = {skus[2]: 30.0}
        r2 = _solve_buckets(p, "v2", monkeypatch, inv0, back0)
        r3 = _solve_buckets(p, "v3", monkeypatch, inv0, back0)
        assert "Optimal" in r2.status and "Optimal" in r3.status, (r2.status, r3.status)
        # v3 omits the constant holding charge of the opening stock
        # early * sum_t max(0, inv0 - cumulative demand_t) (v2 prices it)
        assert r3.objective + _stock_constant(p, inv0, back0) == \
            pytest.approx(r2.objective, rel=1e-6, abs=1e-5)
        checked += 1
    assert checked == 4


def test_v3_refuses_flags_it_does_not_model(monkeypatch):
    from brain_core.rolling import ObjectiveWeights
    from brain_core.rolling.two_level import build_bucket_mip
    p = _plants()[0]
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    for w in (ObjectiveWeights(priority_weighting=True),
              ObjectiveWeights(enforce_maxlateness=True),
              ObjectiveWeights(safety_weight=1.0)):
        with pytest.raises(NotImplementedError):
            build_bucket_mip(p.factory, p.params.horizon_start, 7,
                             p.day_capacity_minutes, 0.1, weights=w)


def test_v3_in_rolling_windows_valid_and_complete(monkeypatch):
    """Rolling use: windows after the first carry inv0 and backlog; the
    run must finish with no problems, full coverage and no wild
    overproduction (same acceptance as the v2 rolling test)."""
    from brain_core.rolling.two_level import solve_rolling
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    p = generate_fnb_factory(FnbParams(
        seed=11, n_lines=2, n_skus=12, days=6, active_fraction=0.9,
        utilization=0.5, n_raw_materials=4, families=("DAIRY", "BAKERY")))
    res = solve_rolling(p.factory, p.params.horizon_start, window_days=6,
                        freeze_days=3, n_windows=2,
                        cap_min=p.day_capacity_minutes, chg_allowance=0.3,
                        bucket_time_s=30, seq_time_s=5)
    assert res.problems == []
    assert res.kpis["backlog_units_end"] == pytest.approx(0.0, abs=1e-6)
    tot_dem = sum(d.quantity for d in p.factory.demands)
    tot_prod = sum(a.qty for a in res.assignments)
    assert tot_dem - 1e-6 <= tot_prod <= tot_dem * 1.10


def test_v3_in_column_generation_same_bound(monkeypatch):
    """CG with v3 pricing: the converged master LP bound equals v2's
    (the convexified bound does not depend on the exact reformulation)."""
    from brain_core.rolling.coupled_dw import column_generation
    from tests.test_coupled_dw import _two_plants, _uncoupled
    ps, hs, cap, days = _two_plants()
    solo, mat_tot = _uncoupled(ps, hs, cap, days)
    caps = {k: 0.75 * v for k, v in mat_tot.items()}
    out = {}
    for v in ("v2", "v3"):
        monkeypatch.setenv("BRAIN_LINKING_M", v)
        dw = column_generation([p.factory for p in ps], hs, days, cap,
                               supplier_cap=caps, max_iter=40,
                               time_limit_s=30.0)
        assert dw.converged, (v, dw.status)
        out[v] = dw.lower_bound
    assert out["v3"] == pytest.approx(out["v2"], rel=1e-6, abs=1e-4)
