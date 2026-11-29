"""G1 (docs/COMPETITOR-COMPARISON.md): demand priority weighting and hard
max-lateness in the bucket MILP. Both are opt-in; defaults must leave the
model bit-identical."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.guards.weights_guard import compare_weights
from brain_core.records.models import (Demand, Factory, Item, Location,
                                       Operation, OperationMaterial,
                                       OperationResource, Resource,
                                       SetupMatrix, SetupRule)
from brain_core.rolling import ObjectiveWeights, build_bucket_mip, solve_buckets

H0 = datetime(2026, 11, 30)


def factory(demands, skus=("A", "B")):
    ops = [Operation(name=f"MAKE-{s}", item=s, location="P",
                     duration_per=timedelta(minutes=1),
                     materials=[OperationMaterial(item=s, quantity=1)],
                     loads=[OperationResource(resource="L1", setup=f"S{s}")])
           for s in skus]
    return Factory(
        locations=[Location(name="P")],
        items=[Item(name=s) for s in skus],
        setup_matrices=[SetupMatrix(name="CHG", rules=[
            SetupRule(from_setup=f"S{a}", to_setup=f"S{b}",
                      duration=timedelta(0)) for a in skus for b in skus])],
        resources=[Resource(name="L1", location="P", setup_matrix="CHG")],
        operations=ops, demands=demands)


def dem(name, item, day, qty, prio=1, maxlate=None):
    return Demand(name=name, item=item, location="P",
                  due=H0 + timedelta(days=day), quantity=qty,
                  priority=prio, maxlateness=maxlate)


CAP = 100.0   # minutes per line-day; 1 min per unit => 100 units per day
CHG = 0.0


def late_units(res_qty, sku, day_limit):
    return sum(q for (s, t, l), q in res_qty.items() if s == sku and t < day_limit)


def test_defaults_do_not_change_the_model():
    f = factory([dem("D1", "A", 1, 80, 1), dem("D2", "B", 1, 80, 3)])
    base, _ = build_bucket_mip(f, H0, 2, CAP, CHG)
    flagged, _ = build_bucket_mip(
        f, H0, 2, CAP, CHG,
        weights=ObjectiveWeights(priority_weighting=False,
                                 enforce_maxlateness=False))
    assert np.array_equal(base.c, flagged.c)
    assert np.array_equal(base.ub, flagged.ub)


def test_equal_priorities_give_the_unchanged_objective():
    f = factory([dem("D1", "A", 1, 80, 2), dem("D2", "B", 1, 80, 2)])
    base, _ = build_bucket_mip(f, H0, 2, CAP, CHG)
    pw, _ = build_bucket_mip(f, H0, 2, CAP, CHG,
                             weights=ObjectiveWeights(priority_weighting=True))
    assert np.array_equal(base.c, pw.c)


def test_priority_resolves_a_capacity_conflict():
    # day 1 capacity (100) serves only one of the two 80-unit demands on time
    f1 = factory([dem("D1", "A", 1, 80, 1), dem("D2", "B", 1, 80, 3)])
    r = solve_buckets(f1, H0, 2, CAP, CHG,
                      weights=ObjectiveWeights(priority_weighting=True))
    assert late_units(r.qty, "A", 1) > late_units(r.qty, "B", 1)
    f2 = factory([dem("D1", "A", 1, 80, 3), dem("D2", "B", 1, 80, 1)])
    r2 = solve_buckets(f2, H0, 2, CAP, CHG,
                       weights=ObjectiveWeights(priority_weighting=True))
    assert late_units(r2.qty, "B", 1) > late_units(r2.qty, "A", 1)


def test_priority_factor_is_between_zero_and_one():
    f = factory([dem("D1", "A", 1, 80, 1), dem("D2", "B", 1, 80, 3)])
    mip, maps = build_bucket_mip(f, H0, 2, CAP, CHG,
                                 weights=ObjectiveWeights(priority_weighting=True))
    late = ObjectiveWeights().late
    # lateness columns are the 2nd of each (y, lo, e) triple after the x block
    n_x = len([1 for _ in maps["x"]])
    lo = mip.c[n_x + 1::3]
    assert lo.max() <= late + 1e-9 and lo.min() > 0
    assert abs(lo.max() - late) < 1e-9          # most important keeps `late`
    assert abs(lo.min() - late * 0.5) < 1e-9    # (1+1)/(1+3)


def test_maxlateness_bounds_the_lateness_variable():
    f = factory([dem("D1", "A", 1, 80, 1, timedelta(0)),
                 dem("D2", "A", 2, 10, 1)], skus=("A",))
    soft, m1 = build_bucket_mip(f, H0, 3, CAP, CHG)
    hard, m2 = build_bucket_mip(f, H0, 3, CAP, CHG,
                                weights=ObjectiveWeights(enforce_maxlateness=True))
    assert np.isinf(soft.ub).sum() > np.isinf(hard.ub).sum()
    n_x = len(m2["x"])
    ub_lo = hard.ub[n_x + 1::3]
    # a due of H0+1 day closes day 0 (due_day), L=0: no lateness at day 0
    assert ub_lo[0] == 0.0
    # later days: only the soft 10-unit demand may be late
    assert ub_lo[1] == 10.0 and ub_lo[2] == 10.0


def test_maxlateness_makes_an_unservable_window_infeasible_not_late():
    # 150 units due day 1 with maxlateness 0 but only 100 units of capacity
    f = factory([dem("D1", "A", 1, 150, 1, timedelta(0))], skus=("A",))
    soft = solve_buckets(f, H0, 2, CAP, CHG)
    assert soft.objective is not None             # soft: late units, still solves
    hard = solve_buckets(f, H0, 2, CAP, CHG,
                         weights=ObjectiveWeights(enforce_maxlateness=True))
    assert hard.objective is None                 # hard: reported, not hidden
    assert "nfeasible" in hard.status


def test_maxlateness_allows_a_feasible_plan_on_time():
    f = factory([dem("D1", "A", 1, 80, 1, timedelta(0))], skus=("A",))
    r = solve_buckets(f, H0, 2, CAP, CHG,
                      weights=ObjectiveWeights(enforce_maxlateness=True))
    assert r.objective is not None
    assert late_units(r.qty, "A", 1) >= 80 - 1e-6


def test_weights_guard_refuses_rows_with_different_switches():
    base = {"weights": {"setup": 50.0, "late": 1000.0, "early": 0.001,
                        "energy": 0.0}}
    pri = {"weights": {**base["weights"], "priority_weighting": True}}
    assert compare_weights(base, dict(base)) == []
    rules = [f.rule for f in compare_weights(base, pri)]
    assert rules == ["weights_differ_not_comparable"]
    mx = {"weights": {**base["weights"], "enforce_maxlateness": True}}
    assert [f.rule for f in compare_weights(base, mx)] == [
        "weights_differ_not_comparable"]
