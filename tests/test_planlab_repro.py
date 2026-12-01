"""Reproducibility: same input, same output hash (measured, SYNTHETIC)."""
import pytest

from brain_core.planlab import plan_hash
from brain_core.planlab.repro import bucket_hash, json_hash
from brain_core.rolling.two_level import solve_window
from brain_core.synthetic import FnbParams, generate_fnb_factory


@pytest.fixture(scope="module")
def plant():
    return generate_fnb_factory(FnbParams(seed=5, n_lines=3, n_skus=40, days=5, active_fraction=0.9,
                                          utilization=0.8, n_raw_materials=4,
                                          families=("DAIRY", "BAKERY")))


def _solve(p, **kw):
    return solve_window(p.factory, p.params.horizon_start, 5, 1440.0, 0.15, 20.0, 5.0, **kw)


def test_generator_is_reproducible(plant):
    again = generate_fnb_factory(FnbParams(seed=5, n_lines=3, n_skus=40, days=5, active_fraction=0.9,
                                           utilization=0.8, n_raw_materials=4,
                                           families=("DAIRY", "BAKERY")))
    assert json_hash(plant.factory.model_dump(mode="json")) == json_hash(again.factory.model_dump(mode="json"))


def test_same_input_same_plan_hash_with_one_sequencing_worker(plant):
    a, b = _solve(plant, seq_num_workers=1), _solve(plant, seq_num_workers=1)
    assert a.bucket.status == b.bucket.status
    assert bucket_hash(a) == bucket_hash(b)
    assert plan_hash(a) == plan_hash(b)


def test_bucket_stage_is_reproducible_with_engine_default_workers(plant):
    # Measured 2026-12-01: the bucket stage repeated; the sequencing stage with
    # the default worker count did NOT always give the same lot order. Only the
    # bucket hash is asserted for the default; see docs/PLANLAB.md.
    assert bucket_hash(_solve(plant)) == bucket_hash(_solve(plant))


def test_hash_changes_when_a_lot_changes(plant):
    from dataclasses import replace
    a = _solve(plant, seq_num_workers=1)
    asg = list(a.assignments)
    asg[0] = replace(asg[0], qty=asg[0].qty + 1.0)
    assert plan_hash(replace(a, assignments=asg)) != plan_hash(a)
