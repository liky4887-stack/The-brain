"""G9 piece 2: execution feedback and replan (docs/G9-REPLAN.md)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from datetime import timedelta

from brain_core.replan import (Actuals, evaluate_execution, opening_state,
                               replan)
from brain_core.rolling import solve_window
from brain_core.rolling.two_level import due_day
from brain_core.synthetic import FnbParams, generate_fnb_factory

DAYS = 6


@pytest.fixture(scope="module")
def plant():
    return generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=DAYS,
                                          active_fraction=0.9, utilization=0.5,
                                          n_raw_materials=4,
                                          families=("DAIRY", "BAKERY")))


@pytest.fixture(scope="module")
def base_plan(plant):
    return solve_window(plant.factory, plant.params.horizon_start, DAYS,
                        plant.day_capacity_minutes, bucket_time_s=20, seq_time_s=5)


def _planned(plan):
    out = {}
    for a in plan.assignments:
        out[(a.sku, a.day)] = out.get((a.sku, a.day), 0.0) + a.qty
    return out


def test_opening_state_matches_netting_rule(plant):
    h0 = plant.params.horizon_start
    dem = {}
    for d in plant.factory.demands:
        dd = due_day(d.due, h0)
        if 0 <= dd < 2:
            dem[d.item] = dem.get(d.item, 0.0) + d.quantity
    sku = next(iter(dem))
    # produced exactly the demand: no stock, no backlog for that SKU
    inv, back = opening_state(plant.factory, h0, 2, Actuals({(sku, 0): dem[sku]}))
    assert sku not in inv and sku not in back
    # half produced: backlog is the other half
    inv, back = opening_state(plant.factory, h0, 2, Actuals({(sku, 1): dem[sku] / 2}))
    assert back[sku] == pytest.approx(dem[sku] / 2) and sku not in inv
    # overproduced: surplus is opening stock
    inv, back = opening_state(plant.factory, h0, 2, Actuals({(sku, 0): dem[sku] + 5.0}))
    assert inv[sku] == pytest.approx(5.0) and sku not in back
    with pytest.raises(ValueError):
        opening_state(plant.factory, h0, 2, Actuals({(sku, 2): 1.0}))   # the future
    with pytest.raises(ValueError):
        Actuals({(sku, 0): -1.0})


def test_replan_is_valid_and_not_worse_than_keeping_the_plan(plant, base_plan):
    if base_plan.problems:
        pytest.skip("base synthetic plan not clean on this machine")
    h0, cap, k = plant.params.horizon_start, plant.day_capacity_minutes, 2
    planned = _planned(base_plan)
    # execution falls short: only 50% of the planned quantity gets made on days < k
    actual = {key: q * 0.5 for key, q in planned.items() if key[1] < k}
    future_as_planned = {key: q for key, q in planned.items() if key[1] >= k}
    res = replan(plant.factory, h0, k, Actuals(actual), DAYS - k, cap,
                 bucket_time_s=20, seq_time_s=5)
    assert res.plan.problems == [] and res.validator_problems == []
    keep = evaluate_execution(plant.factory, h0, DAYS, {**actual, **future_as_planned})
    new_prod = dict(actual)
    for a in res.plan.assignments:
        new_prod[(a.sku, a.day)] = new_prod.get((a.sku, a.day), 0.0) + a.qty
    new = evaluate_execution(plant.factory, h0, DAYS, new_prod)
    # measured on this seed: replanning recovers backlog the old plan leaves
    assert new.backlog_units_end <= keep.backlog_units_end + 1e-6
    assert new.backlog_unit_days <= keep.backlog_unit_days + 1e-6


def test_no_deviation_replan_matches_old_plan_outcome(plant, base_plan):
    if base_plan.problems:
        pytest.skip("base synthetic plan not clean on this machine")
    h0, cap, k = plant.params.horizon_start, plant.day_capacity_minutes, 2
    planned = _planned(base_plan)
    actual = {key: q for key, q in planned.items() if key[1] < k}
    res = replan(plant.factory, h0, k, Actuals(actual), DAYS - k, cap,
                 bucket_time_s=20, seq_time_s=5)
    assert res.validator_problems == []
    keep = evaluate_execution(plant.factory, h0, DAYS, planned)
    new_prod = dict(actual)
    for a in res.plan.assignments:
        new_prod[(a.sku, a.day)] = new_prod.get((a.sku, a.day), 0.0) + a.qty
    new = evaluate_execution(plant.factory, h0, DAYS, new_prod)
    assert new.backlog_units_end <= keep.backlog_units_end + 1e-6


def test_evaluate_execution_walk():
    # one SKU: demand 10 due at end of day 1 (midnight d+2); produce 4 on day 0 and 6 on day 2
    from datetime import datetime
    from brain_core.records.models import Demand, Factory, Item
    f = Factory(items=[Item(name="A")], demands=[
        Demand(name="D", item="A", due=datetime(2026, 11, 30) + timedelta(days=2), quantity=10.0)])
    o = evaluate_execution(f, datetime(2026, 11, 30), 3, {("A", 0): 4.0, ("A", 2): 6.0})
    # day0 stock 4 (early 4); day1 stock -6 (backlog 6); day2 stock 0 (counted early 0)
    assert o.backlog_unit_days == pytest.approx(6.0)
    assert o.early_unit_days == pytest.approx(4.0)
    assert o.backlog_units_end == pytest.approx(0.0)
