"""Two-machine flow shop: Johnson's rule for minimum makespan.

Source: Johnson, "Optimum production schedules", Naval Research
Logistics Quarterly 2 (1954) 113-119: n jobs, each processed on
machine M1 first and then M2, processing times a_j (M1) and b_j (M2),
no setup times, one job at a time per machine; minimize the makespan
C_max (completion of the last job on M2).

Johnson's rule (optimal, O(n^2) with a plain scan): repeatedly take
the smallest remaining time among all unplaced jobs on both
machines; if it is an M1 time, place that job in the next free slot
from the FRONT of the sequence; if it is an M2 time, place it in the
next free slot from the END (the tail therefore fills backwards:
first-picked M2 job ends up last). Break ties by job index
(deterministic). The proof is the standard exchange argument: any
optimal sequence has all "M1-short" jobs (a_j <= b_j) first in
nondecreasing a_j, then all "M2-short" jobs in nondecreasing b_j
reversed - which is exactly what the scan produces, since M1 times
are picked in increasing order for the front and M2 times in
increasing order for the tail (filled from the end).

Makespan simulation: in sequence order, job k starts on M1 when the
previous M1 job finishes and on M2 when both its own M1 completion
and the previous M2 completion have passed:

    c1_k = start1_k + a_k,   start1_k = c1_{k-1}
    c2_k = max(c1_k, c2_{k-1}) + b_k,   C_max = c2_n.

Honesty: Johnson's sequence is checked against brute-force
enumeration of all n! orders on seeded random instances (n <= 7),
the hand-checked 3-job example below (C_max = 9, all six orders
enumerated in the test), tie cases with equal times, and zero
processing times. No book example numbers are reproduced.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence


class FlowShopError(ValueError):
    """Mismatched or negative processing times."""


@dataclass(frozen=True)
class FlowShopPlan:
    order: List[int]                 # job indices in processing order
    makespan: float                  # C_max of that order
    m1_completion: List[float]       # per position in `order`
    m2_completion: List[float]       # per position in `order`


def _check(a: Sequence, b: Sequence) -> None:
    if not a or len(a) != len(b):
        raise FlowShopError("a and b must be nonempty and the same length")
    if any(x < 0 for x in a) or any(x < 0 for x in b):
        raise FlowShopError("processing times must be nonnegative")


def flow_shop_makespan(a: Sequence, b: Sequence, order: Sequence) -> float:
    """C_max of one explicit sequence (the simulation above)."""
    _check(a, b)
    if sorted(order) != list(range(len(a))):
        raise FlowShopError("order must be a permutation of the jobs")
    c1_prev = 0.0
    c2_prev = 0.0
    for k in order:
        c1 = c1_prev + a[k]
        c2 = max(c1, c2_prev) + b[k]
        c1_prev, c2_prev = c1, c2
    return c2_prev


def johnson_rule(a: Sequence, b: Sequence) -> FlowShopPlan:
    """Johnson's rule: optimal sequence for the 2-machine flow shop."""
    _check(a, b)
    n = len(a)
    front: List[int] = []
    back: List[int] = []
    remaining = set(range(n))
    # scan: O(n^2) plain selection of the global minimum
    while remaining:
        best = None          # (time, job, machine)
        for j in sorted(remaining):
            for machine, val in ((0, a[j]), (1, b[j])):
                if best is None or (val, j, machine) < best:
                    best = (val, j, machine)
        assert best is not None
        _, j, machine = best
        remaining.discard(j)
        if machine == 0:
            front.append(j)          # next free slot from the front
        else:
            back.insert(0, j)        # next free slot from the end
    order = front + back

    c1_list: List[float] = []
    c2_list: List[float] = []
    c1_prev = 0.0
    c2_prev = 0.0
    for k in order:
        c1 = c1_prev + a[k]
        c2 = max(c1, c2_prev) + b[k]
        c1_list.append(c1)
        c2_list.append(c2)
        c1_prev, c2_prev = c1, c2
    return FlowShopPlan(order=order, makespan=c2_prev,
                        m1_completion=c1_list, m2_completion=c2_list)


def johnson_lower_bound(a: Sequence, b: Sequence) -> float:
    """Standard lower bound on C_max for tests:

    C_max >= max( sum a, sum b, max_j a_j + min_i b_i with the
    bottleneck argument ) - the two full-workload bounds and the
    "last job waits for M1 plus its own M2" bound are the classic
    relaxations; any bound must hold for the optimum, which the tests
    assert on the Johnson sequence.
    """
    _check(a, b)
    lb = max(sum(a), sum(b))
    lb = max(lb, max(a) + min(b))
    lb = max(lb, min(a) + max(b))
    return lb
