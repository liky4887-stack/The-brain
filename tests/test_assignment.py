"""Hungarian assignment vs scipy, brute force, and its own dual.

Oracles:
1. scipy.optimize.linear_sum_assignment (pinned dependency, an
   independent implementation) on seeded random square and
   rectangular integer matrices, both orientations.
2. Brute-force permutation enumeration for small square matrices.
3. The method's own certificate: total == dual_value (exact ints -
   weak duality can only close when the matching is optimal).
4. Locked hand example with all six permutations computed by hand.
"""

import itertools
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest
from scipy.optimize import linear_sum_assignment

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.network.assignment import (
    AssignmentError,
    AssignmentResult,
    solve_assignment,
)


def _valid(result: AssignmentResult, n_rows: int, n_cols: int) -> None:
    matched_cols = [j for _, j in result.pairs]
    assert len(matched_cols) == len(set(matched_cols)), "column reused"
    assert all(0 <= i < n_rows and 0 <= j < n_cols for i, j in result.pairs)
    for i, j in result.pairs:
        assert result.row_to_col[i] == j
    idle = sum(1 for j in result.row_to_col if j == -1)
    assert idle == max(0, n_rows - n_cols)


def test_hand_example_locked():
    # All six 3x3 assignments computed by hand; the minimum is 5 at
    # (0,1), (1,0), (2,2).
    cost = [[4, 1, 3],
            [2, 0, 5],
            [3, 2, 2]]
    r = solve_assignment(cost)
    assert r.total == 5
    assert sorted(r.pairs) == [(0, 1), (1, 0), (2, 2)]
    assert r.dual_value == 5
    _valid(r, 3, 3)


def test_negative_and_fraction_costs():
    r = solve_assignment([[-3, 1], [2, -5]])
    assert r.total == -8
    assert r.dual_value == -8
    assert sorted(r.pairs) == [(0, 0), (1, 1)]

    r2 = solve_assignment([[Fraction(1, 3), Fraction(1, 2)],
                           [Fraction(2, 3), Fraction(1, 4)]])
    assert r2.total == Fraction(7, 12)     # diagonal beats anti-diagonal
    assert r2.dual_value == Fraction(7, 12)


def test_all_equal_matrix_is_a_perfect_matching():
    r = solve_assignment([[7] * 5 for _ in range(5)])
    assert r.total == 35
    assert r.dual_value == 35
    _valid(r, 5, 5)


def test_rectangular_rows_fewer_than_columns():
    cost = [[5, 9, 1],
            [10, 3, 2]]
    r = solve_assignment(cost)
    assert r.total == 4          # (0,2)=1 + (1,1)=3
    _valid(r, 2, 3)
    assert r.dual_value == r.total


def test_rectangular_rows_more_than_columns():
    cost = [[1, 2],
            [3, 4],
            [5, 6]]
    r = solve_assignment(cost)
    assert r.total == 5          # best way to cover both columns
    _valid(r, 3, 2)
    assert r.dual_value == r.total
    assert r.row_to_col[2] == -1 or r.row_to_col[0] == -1 or r.row_to_col[1] == -1


def test_bad_shapes_raise():
    with pytest.raises(AssignmentError):
        solve_assignment([])
    with pytest.raises(AssignmentError):
        solve_assignment([[]])
    with pytest.raises(AssignmentError):
        solve_assignment([[1, 2], [3]])


def test_brute_force_permutations_small_square():
    rng = random.Random(11)
    for trial in range(30):
        n = rng.randint(2, 6)
        cost = [[rng.randint(-10, 40) for _ in range(n)] for _ in range(n)]
        r = solve_assignment(cost)
        best = min(sum(cost[i][p[i]] for i in range(n))
                   for p in itertools.permutations(range(n)))
        assert r.total == best, (trial, cost, r.total, best)
        assert r.dual_value == r.total


def test_scipy_agreement_random_square():
    rng = random.Random(20261215)
    for trial in range(50):
        n = rng.randint(1, 8)
        cost = [[rng.randint(-20, 60) for _ in range(n)] for _ in range(n)]
        r = solve_assignment(cost)
        rows, cols = linear_sum_assignment(cost)
        scipy_total = sum(cost[i][j] for i, j in zip(rows, cols))
        assert r.total == scipy_total, (trial, cost, r.total, scipy_total)
        assert r.dual_value == r.total


def test_scipy_agreement_random_rectangular():
    rng = random.Random(99)
    for trial in range(40):
        n_rows = rng.randint(1, 7)
        n_cols = rng.randint(1, 7)
        cost = [[rng.randint(0, 50) for _ in range(n_cols)]
                for _ in range(n_rows)]
        r = solve_assignment(cost)
        rows, cols = linear_sum_assignment(cost)
        scipy_total = sum(cost[i][j] for i, j in zip(rows, cols))
        assert r.total == scipy_total, (trial, cost, r.total, scipy_total)
        _valid(r, n_rows, n_cols)
        assert r.dual_value == r.total
