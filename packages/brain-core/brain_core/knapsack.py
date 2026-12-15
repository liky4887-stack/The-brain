"""0/1 knapsack: exact dynamic programming (OR utilities).

Source: the classical DP (Bellman; e.g. Cormen et al., Introduction to
Algorithms; Hillier & Lieberman ch. 10): f_i(c) is the best value using
items 1..i with capacity c,

    f_i(c) = max(f_{i-1}(c), v_i + f_{i-1}(c - w_i))

evaluated over integer capacities 0..C.

DECLARED NUMERIC DOMAIN (exact by construction): values, weights and
capacity must be Python integers (bool rejected). All arithmetic stays
in int, so the result is exact for inputs of any size - no float
conversion anywhere, no epsilon comparisons, no coercion of floats
(including integral-valued floats, infinities or NaN). Inputs outside
this domain raise ValueError. NumPy integer arrays are out of scope
(np.int64 is not a Python int): convert losslessly with .tolist().
Floats are never silently rounded into the domain; callers wanting
scaled reals must scale to integers themselves and say so.

Cost: O(n*C) time. Memory: the value row is O(C); reconstruction keeps
an n x (C+1) decision table, so peak allocation is Theta(n*C) entries -
MAX_CELLS bounds that total budget and raises ValueError beyond it
instead of silently allocating gigabytes.

Independent oracle in tests: scipy.optimize.milp (HiGHS) solves the
same instances as a 0/1 MILP; the DP value must match it exactly.
"""
from __future__ import annotations

from typing import List, Sequence, Tuple

# Beyond this many DP cells (decision-table entries) the table is the
# wrong tool; fail loudly instead of silently allocating gigabytes.
MAX_CELLS = 50_000_000


def _as_exact_int(x, what: str) -> int:
    """Accept only a genuine Python int (bool excluded); never coerce."""
    if isinstance(x, bool) or not isinstance(x, int):
        raise ValueError(f"{what} must be exact integers, got {x!r}")
    return x


def knapsack_01(values: Sequence[int], weights: Sequence[int],
                capacity: int) -> Tuple[int, List[int]]:
    """Return (best total value, chosen item indices) for the 0/1 knapsack.

    Every item is taken at most once; chosen indices are sorted.
    Exact: the returned value is the optimum over all subsets, computed
    entirely in integer arithmetic. Raises ValueError outside the
    declared domain (non-integer values/weights/capacity, negative
    weights or capacity, length mismatch) or beyond MAX_CELLS.
    """
    if len(values) != len(weights):
        raise ValueError("values and weights must have the same length")
    cap = _as_exact_int(capacity, "capacity")
    if cap < 0:
        raise ValueError("capacity must be non-negative")
    w = [_as_exact_int(x, "weights") for x in weights]
    v = [_as_exact_int(x, "values") for x in values]
    if any(x < 0 for x in w):
        raise ValueError(f"weights must be non-negative, got {w}")
    n = len(v)
    if n * (cap + 1) > MAX_CELLS:
        raise ValueError(
            f"instance needs {n * (cap + 1)} DP cells "
            f"(limit {MAX_CELLS}); use a MILP for this size")

    # f[c] = best value so far (int); take[i][c] records whether item i
    # strictly improved the optimum for capacity c (reconstruction).
    f = [0] * (cap + 1)
    take = [[False] * (cap + 1) for _ in range(n)]
    for i in range(n):
        wi, vi = w[i], v[i]
        if wi > cap:
            continue
        for c in range(cap, wi - 1, -1):
            cand = f[c - wi] + vi
            if cand > f[c]:
                f[c] = cand
                take[i][c] = True

    chosen: List[int] = []
    c = cap
    for i in range(n - 1, -1, -1):
        if take[i][c]:
            chosen.append(i)
            c -= w[i]
    chosen.reverse()
    return f[cap], chosen
