"""Exact 0/1 knapsack DP: hand cases, edge cases, reconstruction and
attainment probes, exact big-integer probes, and a differential check
against an independent oracle (scipy.optimize.milp / HiGHS) on seeded
random instances. Declared domain: exact Python ints only - the DP
must match the MILP optimum exactly, with no epsilon anywhere."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.knapsack import knapsack_01


def _milp_oracle(values, weights, capacity):
    """Independent oracle: the same instance as a 0/1 MILP via HiGHS."""
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    v = np.asarray(values, float)
    w = np.asarray(weights, float)
    res = milp(-v, constraints=LinearConstraint(w[None, :], -np.inf, capacity),
               integrality=np.ones(len(v)), bounds=Bounds(0, 1))
    assert res.status == 0, f"oracle failed: {res.message}"
    return -float(res.fun)


# ---------- known answers (tiny) ----------

def test_hand_case_classic():
    val, chosen = knapsack_01([60, 100, 120], [10, 20, 30], 50)
    assert val == 220
    assert chosen == [1, 2]


def test_empty_items():
    assert knapsack_01([], [], 10) == (0, [])


def test_zero_capacity():
    assert knapsack_01([5, 6], [1, 2], 0) == (0, [])


def test_nothing_fits():
    assert knapsack_01([10, 20], [5, 6], 4) == (0, [])


def test_zero_weight_item_with_value_is_taken():
    val, chosen = knapsack_01([3, 4], [0, 5], 2)
    assert val == 3
    assert chosen == [0]


def test_exact_fit_preferred_over_two_smaller():
    val, chosen = knapsack_01([6, 5, 5], [10, 6, 6], 10)
    assert val == 6
    assert chosen == [0]


def test_negative_value_item_never_taken():
    val, chosen = knapsack_01([-7, 5], [1, 2], 10)
    assert val == 5
    assert chosen == [1]


def test_tie_returns_an_optimal_set():
    # two disjoint optima with the same value; either is acceptable,
    # but the returned set must attain the reported value
    val, chosen = knapsack_01([4, 4, 4], [2, 2, 4], 4)
    assert val == 8
    values, weights = [4, 4, 4], [2, 2, 4]
    assert sum(values[i] for i in chosen) == val
    assert sum(weights[i] for i in chosen) <= 4


# ---------- known answers (large probes) ----------

def test_known_large_probe_all_fit():
    # 100 items, weights sum exactly to the capacity: the optimum
    # takes everything; answer known without any solver.
    n = 100
    values = [3 * i + 7 for i in range(n)]
    weights = [500] * n
    val, chosen = knapsack_01(values, weights, 50_000)
    assert val == sum(values)
    assert chosen == list(range(n))


def test_known_large_probe_structured():
    # identical items: the optimum is floor(C/w) items, exactly.
    n, w, v, cap = 400, 7, 3, 1_000
    val, chosen = knapsack_01([v] * n, [w] * n, cap)
    assert val == (cap // w) * v
    assert len(chosen) == cap // w


def test_values_beyond_2_pow_53_stay_exact():
    # float conversion would round these; the DP must not.
    big = 2**53 + 2  # not representable as an exact float neighbour sum
    val, chosen = knapsack_01([big, big - 2, 4], [1, 1, 1], 2)
    assert val == big + (big - 2)
    assert chosen == [0, 1]
    assert isinstance(val, int)


# ---------- domain validation (fail loudly, never coerce) ----------

def test_rejects_non_integer_inputs():
    with pytest.raises(ValueError):
        knapsack_01([1.0], [1], 10)            # integral float still rejected
    with pytest.raises(ValueError):
        knapsack_01([1], [1.5], 10)            # non-integer weight
    with pytest.raises(ValueError):
        knapsack_01([1], [1], 10.0)            # float capacity
    with pytest.raises(ValueError):
        knapsack_01([math.inf], [1], 10)       # infinity rejected
    with pytest.raises(ValueError):
        knapsack_01([math.nan], [1], 10)       # NaN rejected
    with pytest.raises(ValueError):
        knapsack_01([True], [1], 10)           # bool rejected
    with pytest.raises(ValueError):
        knapsack_01([1], [-1], 10)             # negative weight
    with pytest.raises(ValueError):
        knapsack_01([1], [1], -5)              # negative capacity
    with pytest.raises(ValueError):
        knapsack_01([1, 2], [1], 10)           # length mismatch
    with pytest.raises(ValueError):
        knapsack_01([1], [1], 60_000_000)      # beyond the DP cell budget


# ---------- differential + attainment on seeded instances ----------

def test_matches_milp_oracle_and_attains_on_seeded_instances():
    """300 seeded random instances: DP value == MILP optimum exactly;
    the returned set is feasible, 0/1, and attains the value exactly
    (reconstruction checked on every case, not just the value)."""
    import numpy as np
    rng = np.random.default_rng(20261216)
    for case in range(300):
        n = int(rng.integers(1, 13))
        values = rng.integers(1, 51, n).tolist()
        weights = rng.integers(1, 21, n).tolist()
        cap = int(rng.integers(1, 61))
        val, chosen = knapsack_01(values, weights, cap)
        assert isinstance(val, int)
        assert all(0 <= i < n for i in chosen)
        assert len(set(chosen)) == len(chosen)
        # reconstruction: the returned set is feasible and attains
        assert sum(weights[i] for i in chosen) <= cap
        assert sum(values[i] for i in chosen) == val
        oracle = _milp_oracle(values, weights, cap)
        assert val == int(round(oracle)), (
            f"case {case}: DP {val} != MILP {oracle} (n={n}, cap={cap})")


def test_deterministic():
    args = ([10, 7, 25, 24], [2, 1, 6, 5], 7)
    assert knapsack_01(*args) == knapsack_01(*args)
