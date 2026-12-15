"""Johnson's rule vs brute-force permutation enumeration.

Oracles:
1. Brute force: every order of n <= 7 jobs on seeded random
   instances - Johnson's sequence must attain the minimum makespan.
2. A hand-checked 3-job example (all six makespans computed in the
   test by direct simulation reasoning; optimum 9).
3. The lower bounds must never exceed the Johnson makespan.
"""

import itertools
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.jobshop import (
    FlowShopError,
    flow_shop_makespan,
    johnson_lower_bound,
    johnson_rule,
)


def _brute_min(a, b):
    return min(flow_shop_makespan(a, b, p)
               for p in itertools.permutations(range(len(a))))


def test_hand_example_all_six_orders():
    # jobs: idx0 (3,2), idx1 (1,4), idx2 (4,1). Johnson: idx1's a=1
    # ties with idx2's b=1 -> idx1 (lower index) goes front; then
    # idx2's b=1 fills the last slot; then idx0's b=2 fills the slot
    # before idx2. Sequence [1, 0, 2]; all six makespans below.
    a, b = [3, 1, 4], [2, 4, 1]
    plan = johnson_rule(a, b)
    assert plan.order == [1, 0, 2]
    assert plan.makespan == 9
    # every order enumerated in the test (independent of the module's
    # own simulation):
    def sim(order):
        c1 = c2 = 0
        for k in order:
            c1 += a[k]
            c2 = max(c1, c2) + b[k]
        return c2
    all_c = {p: sim(p) for p in itertools.permutations(range(3))}
    assert all_c == {(0, 1, 2): 10, (0, 2, 1): 12, (1, 0, 2): 9,
                     (1, 2, 0): 10, (2, 0, 1): 13, (2, 1, 0): 11}
    assert all_c[tuple(plan.order)] == min(all_c.values())


def test_johnson_matches_brute_force_random():
    rng = random.Random(1954)  # Johnson's paper year
    checked = 0
    for trial in range(60):
        n = rng.randint(1, 7)
        a = [rng.randint(0, 12) for _ in range(n)]
        b = [rng.randint(0, 12) for _ in range(n)]
        plan = johnson_rule(a, b)
        best = _brute_min(a, b)
        assert plan.makespan == best, (trial, a, b, plan, best)
        assert plan.makespan >= johnson_lower_bound(a, b) - 1e-12
        # the module's own simulation agrees with an independent one
        c1 = c2 = 0.0
        for k in plan.order:
            c1 += a[k]
            c2 = max(c1, c2) + b[k]
        assert plan.makespan == c2
        checked += 1
    assert checked == 60


def test_zero_and_equal_times():
    # all times equal: every order optimal, Johnson must find one
    a, b = [5, 5, 5], [5, 5, 5]
    plan = johnson_rule(a, b)
    assert sorted(plan.order) == [0, 1, 2]
    assert plan.makespan == _brute_min(a, b)

    # zero durations (a job free on M1)
    a, b = [0, 3], [2, 0]
    plan = johnson_rule(a, b)
    assert plan.makespan == _brute_min(a, b)


def test_single_job():
    plan = johnson_rule([4], [6])
    assert plan.order == [0]
    assert plan.makespan == 10
    assert plan.m1_completion == [4.0]
    assert plan.m2_completion == [10.0]


def test_determinism():
    a, b = [7, 2, 5, 3], [4, 9, 1, 6]
    assert johnson_rule(a, b).order == johnson_rule(a, b).order


def test_bad_inputs_raise():
    import pytest
    with pytest.raises(FlowShopError):
        johnson_rule([], [])
    with pytest.raises(FlowShopError):
        johnson_rule([1], [1, 2])
    with pytest.raises(FlowShopError):
        johnson_rule([-1], [2])
    with pytest.raises(FlowShopError):
        flow_shop_makespan([1, 2], [1, 2], [0, 0])   # not a permutation
