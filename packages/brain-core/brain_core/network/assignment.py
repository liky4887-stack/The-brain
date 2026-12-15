"""Assignment problem: the Hungarian method (Kuhn's potentials).

Source: Kuhn, "The Hungarian method for the assignment problem",
Naval Research Logistics Quarterly 2 (1955) 83-97 (with Tucker 1955,
same volume, 157-163); the O(n^3 m) potentials implementation below is
the standard "shortest augmenting path with reduced-cost bookkeeping"
formulation (the same structure as the classic e-maxx/cp-algorithms
Hungarian, which is a direct descendant of Kuhn's method). Hillier &
Lieberman, Introduction to Operations Research, 7th ed., ch. 8 covers
the assignment problem (structure read; details not cited here).

Problem: minimize sum_i c[i][assign_i] over injective assignments -
each row (worker) to one column (job), every row matched. The dual

    max sum_i u_i + sum_j v_j   s.t.  u_i + v_j <= c[i][j]

has integral optimal solutions (the assignment polytope is integral),
so the potentials u, v maintained below always certify optimality:
when every matched edge has u_i + v_j = c[i][j], matching cost ==
dual value, and weak duality closes the proof.

Algorithm (exact for any ordered cost type: int, float, Fraction):
potentials start at 0. For each row, grow an alternating tree: relax
every not-yet-used column with the reduced cost c - u - v, take the
minimum slack delta, then u += delta on tree rows, v -= delta on tree
columns and minv -= delta elsewhere - which keeps all reduced costs
nonnegative, preserves equality on tree edges, and zeroes at least
one new column. Stop when a free column is reached and flip the
alternating path. After n rows are matched the total equals the dual
value.

Rectangular: rows <= cols matches every row directly (some columns
idle). rows > cols solves the transpose (every column matched) and
maps the pairs back, so the smaller side is always fully matched.

Honesty: validated against scipy.optimize.linear_sum_assignment
(pinned dependency, independent implementation) on seeded random
square and rectangular matrices, against brute-force permutation
enumeration for small n, and by the certificate total == dual_value
on every instance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Sequence, Tuple


class AssignmentError(ValueError):
    """Empty matrix, ragged rows, or no columns."""


@dataclass(frozen=True)
class AssignmentResult:
    pairs: List[Tuple[int, int]]   # (row, col) matched, ascending row
    row_to_col: List[int]          # row_to_col[i] = j, or -1 if idle
    total: object                  # sum of matched costs (input type)
    dual_value: object             # sum u + sum v; == total at optimum


def _hungarian_tall(cost: Sequence[Sequence]
                    ) -> Tuple[List[int], object, object]:
    """n x m matrix, n <= m: match every row to a distinct column.

    Returns (col_of_row, total, dual_value).
    """
    n = len(cost)
    m = len(cost[0])
    inf = float("inf")
    u: List[Any] = [0] * (n + 1)   # potentials, 1-indexed rows (u[0] unused)
    v: List[Any] = [0] * (m + 1)   # potentials, 1-indexed columns
    p = [0] * (m + 1)          # p[j] = row matched to column j (0 = free)
    way = [0] * (m + 1)        # predecessor column on the augmenting path

    for i in range(1, n + 1):
        p[0] = i               # virtual column anchored at the new row
        j0 = 0
        minv = [inf] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[j0] = True
            i0 = p[j0]                      # row sitting at column j0
            delta = inf
            j1 = -1
            row = cost[i0 - 1]
            ui = u[i0]
            for j in range(1, m + 1):
                if not used[j]:
                    cur = row[j - 1] - ui - v[j]
                    if cur < minv[j]:
                        minv[j] = cur
                        way[j] = j0
                    if minv[j] < delta:
                        delta = minv[j]
                        j1 = j
            assert j1 != -1 and delta != inf, "no column to advance to"
            for j in range(0, m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break                       # free column reached
        # flip the alternating path back to the virtual column
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break

    col_of_row = [-1] * n
    for j in range(1, m + 1):
        if p[j] != 0:
            col_of_row[p[j] - 1] = j - 1
    if any(c < 0 for c in col_of_row):
        raise AssertionError("some row left unmatched")

    zero = cost[0][0] - cost[0][0]
    total = zero
    for i in range(n):
        total = total + cost[i][col_of_row[i]]
    dual = zero
    for i in range(1, n + 1):
        dual = dual + u[i]
    for j in range(1, m + 1):
        dual = dual + v[j]
    return col_of_row, total, dual


def solve_assignment(cost: Sequence[Sequence]) -> AssignmentResult:
    """Solve the assignment problem for a rectangular cost matrix.

    Every row is matched to a distinct column when rows <= cols; when
    there are more rows than columns the matrix is transposed so that
    every column is matched instead and the unmatched rows come back
    as -1 in ``row_to_col``.
    """
    if not cost or not cost[0]:
        raise AssignmentError("empty cost matrix")
    width = len(cost[0])
    if width == 0:
        raise AssignmentError("empty cost matrix")
    for row in cost:
        if len(row) != width:
            raise AssignmentError("ragged cost matrix")
    n_rows, n_cols = len(cost), width
    if n_rows <= n_cols:
        col_of_row, total, dual = _hungarian_tall(cost)
        row_to_col = list(col_of_row)
    else:
        tr = [[cost[i][j] for i in range(n_rows)] for j in range(n_cols)]
        col_of_tr, total, dual = _hungarian_tall(tr)
        row_to_col = [-1] * n_rows
        for j_t, i_t in enumerate(col_of_tr):
            row_to_col[i_t] = j_t
    pairs = [(i, j) for i, j in enumerate(row_to_col) if j != -1]
    return AssignmentResult(pairs=pairs, row_to_col=row_to_col,
                            total=total, dual_value=dual)
