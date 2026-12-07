"""Unit tests for the B1 independent validator (spec 4.2 / task 5.g).

Committed BEFORE any B1 run. Known-optimal fixtures:
- ft06 (OR-Library jobshop1, MIT): optimum 55; the starts below achieve 55.
- ATSP: synthetic 5-node instance, optimal tour 0-1-2-3-4-0 cost 5 by
  construction (forward arcs 1, all others 10). Substitution disclosure:
  the spec names "one ATSP instance"; a TSPLIB file is not committed
  (license rule), so the circuit check is tested on a synthetic instance.
  Family A is NOT-APPLICABLE in this B1 run (no closed-tour engine path),
  so the ATSP validator is tested but unused.
- WT: hand-computed 3-job instance, optimum 4 with order (3,2,1).
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bench"))
from b1.validate import validate_atsp, validate_jsp, validate_wt  # noqa: E402

FT06_ROUTES = [[['M2', 1], ['M0', 3], ['M1', 6], ['M3', 7], ['M5', 3], ['M4', 6]], [['M1', 8], ['M2', 5], ['M4', 10], ['M5', 10], ['M0', 10], ['M3', 4]], [['M2', 5], ['M3', 4], ['M5', 8], ['M0', 9], ['M1', 1], ['M4', 7]], [['M1', 5], ['M0', 5], ['M2', 5], ['M3', 3], ['M4', 8], ['M5', 9]], [['M2', 9], ['M1', 3], ['M4', 5], ['M5', 4], ['M0', 3], ['M3', 1]], [['M1', 3], ['M3', 3], ['M5', 9], ['M0', 10], ['M4', 4], ['M2', 1]]]
FT06_STARTS_OPTIMAL = [5, 6, 16, 22, 42, 49, 0, 8, 13, 28, 38, 48, 0, 5, 9, 18, 27, 30, 8, 13, 22, 29, 37, 45, 13, 22, 25, 38, 48, 52, 13, 16, 19, 28, 45, 49]


def test_ft06_known_optimal_validates_to_55():
    valid, ms, err = validate_jsp(FT06_ROUTES, FT06_STARTS_OPTIMAL)
    assert valid, err
    assert ms == 55


def test_ft06_overlap_rejected():
    bad = list(FT06_STARTS_OPTIMAL)
    # force op 1 of job 0 to start at the same time as op 0 (machine overlap)
    bad[1] = bad[0]
    valid, ms, err = validate_jsp(FT06_ROUTES, bad)
    assert not valid
    assert err is not None


def test_ft06_precedence_violation_rejected():
    bad = list(FT06_STARTS_OPTIMAL)
    # job 0 op 1 must start after op 0 ends (start0 + 1); move it earlier
    bad[1] = 0
    bad[0] = 5
    valid, ms, err = validate_jsp(FT06_ROUTES, bad)
    assert not valid


def test_wt_hand_computed_optimum():
    proc = [1, 1, 1]
    weight = [1, 2, 3]
    due = [1, 1, 1]
    # order job3, job2, job1 -> starts 0, 1, 2 -> objective 0*3 + 1*2 + 2*1 = 4
    valid, obj, err = validate_wt([(2, 0), (1, 1), (0, 2)], proc, weight, due)
    assert valid, err
    assert obj == 4


def test_wt_overlap_rejected():
    valid, obj, err = validate_wt([(0, 0), (1, 0), (2, 2)], [1, 1, 1], [1, 1, 1], [5, 5, 5])
    assert not valid


def test_wt_missing_job_rejected():
    valid, obj, err = validate_wt([(0, 0), (1, 1)], [1, 1, 1], [1, 1, 1], [5, 5, 5])
    assert not valid


def test_atsp_known_optimal_tour():
    n = 5
    dist = [[10] * n for _ in range(n)]
    for i in range(n):
        dist[i][(i + 1) % n] = 1
        dist[i][i] = 0
    valid, cost, err = validate_atsp(n, dist, [0, 1, 2, 3, 4])
    assert valid, err
    assert cost == 5


def test_atsp_non_permutation_rejected():
    n = 4
    dist = [[0] * n for _ in range(n)]
    valid, cost, err = validate_atsp(n, dist, [0, 1, 0, 1])
    assert not valid
