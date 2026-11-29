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


def test_open_node_with_inherited_bound_above_incumbent_is_not_solved(
        monkeypatch):
    """Fail-before: nodes were pruned only AFTER their LP was solved, so
    open nodes whose inherited bound already exceeded the incumbent were
    still solved (measured: 162 such nodes on the 0.9 gate row)."""
    from types import SimpleNamespace
    from brain_core.rolling import branch_price as bp
    calls = []

    def fake_node_lp(*a, **k):
        fixes = a[8]
        calls.append(fixes)
        n = len(calls)
        if n == 1:    # root: fractional, bound 20
            return {"status": "converged", "lp": 20.0, "lb": 20.0,
                    "certified": True, "art": 0.0, "lam": [0.5, 0.5],
                    "sets": "root", "iters": 1, "new_cols": 0}
        return {"status": "converged", "lp": 20.0, "lb": 20.0,
                "certified": True, "art": 0.0, "lam": [1.0],
                "sets": "leaf", "iters": 1, "new_cols": 0}
    monkeypatch.setattr(bp, "node_lp", fake_node_lp)
    monkeypatch.setattr(bp, "_zbar", lambda sets, lam: (
        [{("S", 0): 0.5}] if sets == "root" else [{}]))
    monkeypatch.setattr(bp, "_aggregate", lambda sets, lam: [{}, {}])
    monkeypatch.setattr(bp, "_base_objective", lambda *a, **k: 5.0)
    monkeypatch.setattr(bp, "_ub_plan_valid", lambda *a, **k: True)
    dw = SimpleNamespace(_pools=[], _caps=[], _colsets=[[], []],
                         bound_certified=True, lower_bound=20.0)
    r = bp.branch_and_price([object(), object()], None, 7, 1.0, {}, {},
                            wall_s=60.0, rel_gap=0.0, root_dw=dw)
    # root + first child (leaf, cost 10) solved; the sibling inherits bound
    # 20 >= incumbent 10 and must be closed WITHOUT a node LP solve
    assert len(calls) == 2, len(calls)
    assert r.upper_bound == 10.0
    assert any(n.get("closed") == "pruned at pop by inherited bound"
               for n in r.node_log)
    assert r.status.startswith("tree exhausted"), r.status
