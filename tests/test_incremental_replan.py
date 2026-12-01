"""Opt-in incremental replan harness (SYNTHETIC data)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.replan import Actuals, compare_incremental
from brain_core.rolling import solve_window
from brain_core.synthetic import FnbParams, generate_fnb_factory

DAYS = 6


@pytest.fixture(scope="module")
def case():
    p = generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=DAYS,
                                       active_fraction=0.9, utilization=0.5,
                                       n_raw_materials=4, families=("DAIRY", "BAKERY")))
    old = solve_window(p.factory, p.params.horizon_start, DAYS, p.day_capacity_minutes,
                       bucket_time_s=20, seq_time_s=5)
    short: dict = {}
    for a in old.assignments:
        if a.day < 2:   # synthetic disruption: half of the planned output happened
            short[(a.sku, a.day)] = short.get((a.sku, a.day), 0.0) + a.qty * 0.5
    return p, old, Actuals(short)


def test_comparison_is_measured_on_both_sides_and_gap_is_difference(case):
    p, old, act = case
    r = compare_incremental(p.factory, p.params.horizon_start, DAYS, p.day_capacity_minutes,
                            old, act, as_of_day=2, freeze_days=1,
                            bucket_time_s=10, seq_time_s=3)
    assert r.label == "SYNTHETIC" and "not proven optimal" in r.note
    for k in ("backlog_unit_days", "early_unit_days", "backlog_units_end"):
        assert r.gap[k] == pytest.approx(r.incremental[k] - r.full[k])
    assert r.full["solver_statuses"][0]["bucket"] and r.incremental["solver_statuses"]


def test_bad_freeze_is_rejected(case):
    p, old, act = case
    for fz in (0, DAYS - 2):
        with pytest.raises(ValueError):
            compare_incremental(p.factory, p.params.horizon_start, DAYS,
                                p.day_capacity_minutes, old, act, 2, fz)


def test_default_replan_path_untouched(case):
    """Default replan() is called by the harness unchanged; module adds no solver hook."""
    import inspect

    from brain_core.replan import incremental, loop
    src = inspect.getsource(incremental)
    assert "def replan" not in src
    assert inspect.signature(loop.replan).parameters["bucket_time_s"].default == 60.0
