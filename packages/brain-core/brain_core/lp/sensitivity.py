"""Duality and sensitivity analysis on the exact simplex tableau.

Source: Hillier & Lieberman, Introduction to Operations Research, 7th
ed., ch. 6 (Duality Theory and Sensitivity Analysis): economic
interpretation of the dual (6.2), the role of duality in sensitivity
analysis (6.5), and applying sensitivity analysis (6.6-6.7) - what
changes in the right-hand side b and the cost vector c do to the
optimal solution while the optimal basis holds.

Math (all exact rational arithmetic, no tolerances anywhere):

Primal (the form ``solve_lp`` minimizes):

    min c'x   s.t.   A x <sense> b,   x >= 0,   sense in {<=, >=, ==}

Standard form the tableau actually carries. Rows with b_i < 0 are
multiplied by -1 first (simplex sec. 4.6); write kappa_i = -1 for a
flipped row and +1 otherwise, so the solver's right-hand side is
w_i = kappa_i b_i. Slack/surplus columns give equalities

    min c'x_std   s.t.   A_std x_std = w,   x_std >= 0.

Dual of the standard form (y free):  max w'y  s.t.  A_std' y <= c.
For the optimal basis B (the basic columns of A_std):

    y = c_B' B^{-1}              (unique; solved exactly as B' y = c_B)
    cbar = c - A_std' y >= 0     (optimality of the basis)
    c'x = w'y                    (strong duality, exact here)

Shadow price of original constraint i (the rate of change of the
optimal value per unit change of b_i, sec. 6.2/6.6):

    sp_i = dz*/db_i = kappa_i y_i,

so the report always satisfies the accounting identity
``objective == sum_i b_i * sp_i`` (checked in tests, exact).

Right-hand side ranges (sec. 6.6): with x_B = B^{-1} w, a change
delta in original b_i moves the basic values by
``Delta x_B = delta * v`` with ``v = kappa_i (B^{-1})_{*i}``. The
basis - and with it every shadow price - stays valid while
x_B + delta*v >= 0:

    allowable increase = min { x_B,r / (-v_r) : v_r < 0 }   (None = unbounded)
    allowable decrease = min { x_B,r /  v_r    : v_r > 0 }   (None = unbounded)

A zero basic value on a row with v_r != 0 pins that side at 0:
primal degeneracy makes the shadow price one-sided there.

Objective coefficient ranges: changing c_k for k basic in tableau
row r reprices row 0 as ``cbar_j(new) = cbar_j - delta * T[r, j]``,
so the basis stays optimal while

    cbar_j - delta * T[r, j] >= 0   for every nonbasic structural j

which bounds delta from above where T[r, j] > 0 and from below where
T[r, j] < 0. A nonbasic k only needs cbar_k >= 0: it may drop by
cbar_k and rise without bound. Artificial columns are excluded - they
are not variables of the original problem (their reduced cost is
legitimately negative whenever phase 1 drove them out of the basis).

Validity (tests/test_sensitivity.py): duality makes z convex in b
(z = max over dual-feasible y of b'y, with the sign flip folded in)
and concave in c (z = min over feasible x of c'x). The reported
shadow prices are therefore exact subgradients,

    z(b') >= z(b) + sp'(b' - b)   for every b',

with equality for any SINGLE-constraint perturbation that stays
inside that constraint's reported range (the ranges are computed one
constraint at a time with the others held fixed; they are not a joint
polytope, so simultaneous multi-constraint moves inside the
individual ranges are only covered by the inequality). The reported x
is an exact supergradient of z in c,

    z(c') <= z(c) + x'(c' - c)    for every c',

with equality for any single-cost-component perturbation inside its
reported objective range (same one-at-a-time qualification). Both are
asserted with Fractions on random LPs covering all three senses and
negative right-hand sides (inside the ranges: re-solve equality;
outside: the inequality). Wyndor's shadow prices and ranges are
hand-locked, as are the row-flip cases (a flipped <=, a flipped ==
and a flipped >= with zero shadow price).

Honesty: shadow prices from a degenerate basis are one of several
valid dual solutions; ranges collapse to 0 on the pinned side rather
than over-claiming. Infeasible and unbounded problems return a
report with ``status`` set and no numbers.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple

from .simplex import LPResult, LPStatus, solve_lp


@dataclass(frozen=True)
class SensitivityReport:
    """Sensitivity/duality read-out of one LP (see module docstring).

    All vector fields are None unless ``status == "optimal"``; scalar
    range entries are None where the range is unbounded.
    """

    status: str                                # "optimal" | "infeasible" | "unbounded"
    objective: Optional[Fraction] = None       # primal z*
    x: Optional[List[Fraction]] = None         # optimal primal, original variables
    shadow_prices: Optional[List[Fraction]] = None   # dz*/db_i, per original constraint
    reduced_costs: Optional[List[Fraction]] = None   # cbar_j >= 0, per original variable
    rhs_increase: Optional[List[Optional[Fraction]]] = None   # per constraint; None = unbounded
    rhs_decrease: Optional[List[Optional[Fraction]]] = None   # per constraint; None = unbounded
    obj_increase: Optional[List[Optional[Fraction]]] = None   # per variable; None = unbounded
    obj_decrease: Optional[List[Optional[Fraction]]] = None   # per variable; None = unbounded
    dual_objective: Optional[Fraction] = None  # sum_i b_i * sp_i (== objective)
    duality_gap: Optional[Fraction] = None     # dual - primal; exactly 0 at optimum
    degenerate: bool = False                   # some basic value is 0
    basis: Optional[List[int]] = None          # standard-form indices of basic columns
    basic_values: Optional[List[Fraction]] = None   # x_B = B^{-1} w


# ---------------------------------------------------------------------------
# exact linear algebra on Fractions
# ---------------------------------------------------------------------------

def _invert(M: Sequence[Sequence[Fraction]]) -> List[List[Fraction]]:
    """Exact inverse of a square matrix by Gauss-Jordan (Fractions)."""
    n = len(M)
    A = [list(row) + [Fraction(1) if i == j else Fraction(0)
                      for j in range(n)]
         for i, row in enumerate(M)]
    for col in range(n):
        piv = None
        for r in range(col, n):
            if A[r][col] != 0:
                piv = r
                break
        if piv is None:
            raise AssertionError("basis matrix is singular")
        A[col], A[piv] = A[piv], A[col]
        pv = A[col][col]
        A[col] = [v / pv for v in A[col]]
        for r in range(n):
            if r != col and A[r][col] != 0:
                f = A[r][col]
                A[r] = [a - f * b for a, b in zip(A[r], A[col])]
    return [row[n:] for row in A]


def _standard_form(A, b, senses
                   ) -> Tuple[List[List[Fraction]], List[Fraction],
                              List[bool], List[int], dict]:
    """Rebuild the exact system solve_lp solves internally.

    Returns (rows over total_vars, w, flipped, artificial_rows, art_col
    mapping row -> column index). Rows with b_i < 0 are negated and
    their sense flipped <= <-> >= (== stays ==), matching simplex.py.
    """
    m, n = len(A), len(A[0]) if A else 0
    rows: List[List[Fraction]] = []
    w: List[Fraction] = []
    flipped: List[bool] = []
    for i in range(m):
        row = [Fraction(v) for v in A[i]]
        rhs = Fraction(b[i])
        sense = senses[i]
        flip = rhs < 0
        if flip:
            row = [-v for v in row]
            rhs = -rhs
            if sense == "<=":
                sense = ">="
            elif sense == ">=":
                sense = "<="
        flip_flag = flip
        if sense == "<=":
            row += [Fraction(1) if k == i else Fraction(0) for k in range(m)]
        elif sense == ">=":
            row += [Fraction(-1) if k == i else Fraction(0) for k in range(m)]
        else:
            row += [Fraction(0)] * m
        rows.append(row)
        w.append(rhs)
        flipped.append(flip_flag)
    n_slack = m
    # Post-flip sense of row i: >= for a flipped <=, <= for a flipped
    # >=, == otherwise; artificials exist for post-flip >= and == rows
    # (exactly the rule in simplex.py).
    art_rows = []
    for i in range(m):
        if senses[i] == "==":
            art_rows.append(i)
        elif flipped[i] == (senses[i] == "<="):
            art_rows.append(i)
    n_art = len(art_rows)
    art_col: dict = {}
    for k, i in enumerate(art_rows):
        col = n + n_slack + k
        art_col[i] = col
        rows[i] = rows[i] + [Fraction(1) if kk == k else Fraction(0)
                             for kk in range(n_art)]
    for i in range(m):
        if i not in art_col:
            rows[i] = rows[i] + [Fraction(0)] * n_art
    return rows, w, flipped, art_rows, art_col


def _column(rows, j, row_of_art, m) -> List[Fraction]:
    """Column j of A_std as a length-m vector."""
    if j in row_of_art:
        col = [Fraction(0)] * m
        col[row_of_art[j]] = Fraction(1)
        return col
    return [row[j] for row in rows]


def analyze_sensitivity(c: Sequence, A: Sequence[Sequence], b: Sequence,
                        senses: Sequence[str]) -> SensitivityReport:
    """Solve the LP and return its duality/sensitivity report.

    Same inputs as ``solve_lp`` (minimize c.x s.t. A x <sense> b,
    x >= 0). Non-optimal problems return status only.
    """
    res: LPResult = solve_lp(c, A, b, senses)
    if res.status is not LPStatus.OPTIMAL:
        return SensitivityReport(status=res.status.value)
    assert res.tableau is not None and res.basis is not None

    n = len(c)
    m = len(A)
    T = res.tableau
    rhs_col = len(T[0]) - 1
    basis = list(res.basis)

    rows, w, flipped, art_rows, art_col = _standard_form(A, b, senses)
    row_of_art = {col: i for i, col in art_col.items()}

    # B: basic columns of A_std; c_B: their phase-2 costs (0 off-original).
    B = [_column(rows, j, row_of_art, m) for j in basis]
    B = [[B[col][row] for col in range(len(basis))] for row in range(m)]
    c_B = [Fraction(c[j]) if j < n else Fraction(0) for j in basis]

    B_inv = _invert(B)
    # y = c_B' B^{-1}  (row vector), i.e. y_k = sum_r c_B[r] B_inv[r][k]
    y = [sum((c_B[r] * B_inv[r][k] for r in range(m)), Fraction(0))
         for k in range(m)]
    # Shadow price of original constraint i: dz/db_i = kappa_i y_i.
    shadow = [(-y[i] if flipped[i] else y[i]) for i in range(m)]

    # Reduced costs of the original variables from row 0 (cbar = c - A'y).
    reduced = [T[0][j] for j in range(n)]

    # Basic values x_B = B^{-1} w (== tableau RHS).
    x_B = [T[r + 1][rhs_col] for r in range(m)]

    # RHS ranges: Delta x_B = delta * v, v = kappa_i * (B^{-1})_{*i}.
    rhs_inc: List[Optional[Fraction]] = []
    rhs_dec: List[Optional[Fraction]] = []
    for i in range(m):
        kappa = Fraction(-1) if flipped[i] else Fraction(1)
        v = [kappa * B_inv[r][i] for r in range(m)]
        inc: Optional[Fraction] = None
        dec: Optional[Fraction] = None
        for r in range(m):
            if v[r] < 0:
                bound = x_B[r] / (-v[r])
                if bound < 0:
                    raise AssertionError("infeasible basis at optimum")
                if inc is None or bound < inc:
                    inc = bound
            elif v[r] > 0:
                bound = x_B[r] / v[r]
                if bound < 0:
                    raise AssertionError("infeasible basis at optimum")
                if dec is None or bound < dec:
                    dec = bound
        rhs_inc.append(inc)
        rhs_dec.append(dec)

    # Objective coefficient ranges (reprice row 0 by delta on c_k).
    in_basis = {var: r for r, var in enumerate(basis)}
    obj_inc: List[Optional[Fraction]] = []
    obj_dec: List[Optional[Fraction]] = []
    for k in range(n):
        if k in in_basis:
            r = in_basis[k]
            row_t = T[r + 1]
            inc_o: Optional[Fraction] = None
            dec_o: Optional[Fraction] = None
            for j in range(n + res.n_slack):   # structural columns only
                if j in in_basis:
                    continue                   # cbar_j is structurally 0
                if T[0][j] < 0:
                    raise AssertionError("basis not optimal at optimum")
                if row_t[j] > 0:
                    bound = T[0][j] / row_t[j]
                    if inc_o is None or bound < inc_o:
                        inc_o = bound
                elif row_t[j] < 0:
                    bound = T[0][j] / (-row_t[j])
                    if dec_o is None or bound < dec_o:
                        dec_o = bound
            obj_inc.append(inc_o)
            obj_dec.append(dec_o)
        else:
            # nonbasic: cbar_k >= 0; may drop by cbar_k, rise unbounded
            obj_inc.append(None)
            obj_dec.append(reduced[k])

    dual_obj = sum((Fraction(bb) * sp for bb, sp in zip(b, shadow)),
                   Fraction(0))
    primal = res.objective
    assert primal is not None

    return SensitivityReport(
        status="optimal",
        objective=primal,
        x=list(res.x) if res.x is not None else None,
        shadow_prices=shadow,
        reduced_costs=reduced,
        rhs_increase=rhs_inc,
        rhs_decrease=rhs_dec,
        obj_increase=obj_inc,
        obj_decrease=obj_dec,
        dual_objective=dual_obj,
        duality_gap=dual_obj - primal,
        degenerate=any(v == 0 for v in x_B),
        basis=basis,
        basic_values=x_B,
    )
