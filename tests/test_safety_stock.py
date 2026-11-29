"""G2 (docs/COMPETITOR-COMPARISON.md): soft safety-stock term in the bucket
MILP. Opt-in; default weight 0 must leave the model bit-identical."""
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.guards.weights_guard import compare_weights, row_weights
from brain_core.records.models import Buffer
from brain_core.rolling import ObjectiveWeights, build_bucket_mip, solve_buckets
from tests.test_priority_maxlateness import CAP, CHG, H0, dem, factory


def with_buffer(minimum):
    f = factory([dem("D1", "A", 1, 50)], skus=("A",))
    f.buffers = [Buffer(item="A", location="P", minimum=minimum)]
    return f


def produced(r):
    return sum(r.qty.values())


def test_default_weight_zero_is_bit_identical():
    f = with_buffer(30)
    base, _ = build_bucket_mip(f, H0, 3, CAP, CHG)
    z, _ = build_bucket_mip(f, H0, 3, CAP, CHG,
                            weights=ObjectiveWeights(safety_weight=0.0))
    assert base.A.shape == z.A.shape and np.array_equal(base.c, z.c)
    assert np.array_equal(base.ub, z.ub)


def test_without_term_no_stock_is_built():
    r = solve_buckets(with_buffer(30), H0, 3, CAP, CHG)
    assert abs(produced(r) - 50) < 1e-6


def test_term_builds_the_safety_stock():
    r = solve_buckets(with_buffer(30), H0, 3, CAP, CHG,
                      weights=ObjectiveWeights(safety_weight=1.0))
    assert abs(produced(r) - 80) < 1e-6


def test_term_is_soft_never_infeasible():
    # minimum far above capacity: still solves, shortfall priced
    r = solve_buckets(with_buffer(10_000), H0, 3, CAP, CHG,
                      weights=ObjectiveWeights(safety_weight=1.0))
    assert produced(r) >= 50 - 1e-6


def test_zero_minimum_adds_nothing():
    f = with_buffer(0)
    base, _ = build_bucket_mip(f, H0, 3, CAP, CHG)
    on, _ = build_bucket_mip(f, H0, 3, CAP, CHG,
                             weights=ObjectiveWeights(safety_weight=1.0))
    assert base.A.shape == on.A.shape


def test_guard_refuses_different_safety_weight():
    a = {"weights": {"setup": 50, "late": 1000, "early": 0.001}}
    b = {"weights": {"setup": 50, "late": 1000, "early": 0.001,
                     "safety_weight": 1.0}}
    assert compare_weights(a, a) == []
    assert compare_weights(a, b)
    assert row_weights(a) == {"setup": 50.0, "late": 1000.0, "early": 0.001}
