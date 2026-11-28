"""Branch-and-price: the tiny-instance gate (B&P must equal the monolith)
and the branching plumbing. Fail-before: branch_price.py and the y_fix
option of build_bucket_mip did not exist."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent
                       / "packages" / "brain-core"))


def _two_plants():
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    ps = [generate_fnb_factory(FnbParams(seed=s, n_lines=3, n_skus=8,
                                         days=2, active_fraction=0.9,
                                         utilization=0.5,
                                         n_raw_materials=4,
                                         families=("DAIRY", "BAKERY")))
          for s in (11, 22)]
    return ps, ps[0].params.horizon_start, ps[0].day_capacity_minutes, 7


def _caps(ps, hs, cap, days, f):
    from brain_core.rolling.two_level import solve_buckets
    from brain_core.rolling.coupled import _plant_usage
    tot = {}
    for p in ps:
        b = solve_buckets(p.factory, hs, days, cap, time_limit_s=30.0)
        m, _ = _plant_usage(p.factory, b.qty)
        for k, v in m.items():
            tot[k] = tot.get(k, 0.0) + v
    return {k: f * v for k, v in tot.items()}


def test_y_fix_zero_and_one_are_respected_by_the_bucket_solve():
    from brain_core.rolling.two_level import solve_buckets
    ps, hs, cap, days = _two_plants()
    f = ps[0].factory
    free = solve_buckets(f, hs, days, cap, time_limit_s=30.0)
    key = sorted({(s, t) for (s, t, _l) in free.qty})[0]
    zero = solve_buckets(f, hs, days, cap, time_limit_s=30.0,
                         y_fix={key: 0})
    if zero.objective is not None:
        assert not any((s, t) == key for (s, t, _l) in zero.qty)
    one = solve_buckets(f, hs, days, cap, time_limit_s=30.0,
                        y_fix={key: 1})
    assert any((s, t) == key and q >= 1.0 - 1e-9
               for (s, t, _l), q in
               [(k, sum(v for kk, v in one.qty.items()
                        if kk[:2] == k[:2])) for k in one.qty])
    # no fixing = the old behaviour, exactly
    again = solve_buckets(f, hs, days, cap, time_limit_s=30.0, y_fix=None)
    assert abs(again.objective - free.objective) < 1e-6


def test_bp_equals_monolith_on_tiny_binding_instance():
    from brain_core.rolling.branch_price import branch_and_price
    from brain_core.rolling.coupled import build_coupled_mip
    from brain_core.solvers.highs_mip import solve_mip
    ps, hs, cap, days = _two_plants()
    caps = _caps(ps, hs, cap, days, 0.75)
    facs = [p.factory for p in ps]
    mip, _meta = build_coupled_mip(facs, hs, days, cap, caps, {})
    mono = solve_mip(mip, time_limit_s=120.0, mip_rel_gap=0.0)
    assert "ptimal" in str(mono["status"]), mono["status"]
    r = branch_and_price(facs, hs, days, cap, caps, {}, wall_s=300.0,
                         rel_gap=0.0, time_limit_s=30.0,
                         root_kwargs={"max_iter": 60})
    assert r.upper_bound is not None, (r.status, r.problems)
    assert r.uncertified_nodes == 0, r.problems
    assert abs(r.upper_bound - mono["objective"]) <= \
        1e-6 * abs(mono["objective"]) + 1e-6, (r.upper_bound,
                                               mono["objective"], r.status)
    assert r.lower_bound <= r.upper_bound + 1e-6


def test_time_limit_without_incumbent_is_never_called_infeasible():
    from brain_core.rolling.branch_price import branch_and_price
    ps, hs, cap, days = _two_plants()
    caps = _caps(ps, hs, cap, days, 0.75)
    r = branch_and_price([p.factory for p in ps], hs, days, cap, caps, {},
                         wall_s=0.0, rel_gap=0.0, time_limit_s=30.0,
                         root_kwargs={"max_iter": 60})
    assert r.upper_bound is None
    assert r.status.startswith("no solution found within limit"), r.status
    assert "infeasible" not in r.status
