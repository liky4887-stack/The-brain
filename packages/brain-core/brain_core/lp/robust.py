"""Bertsimas-Sim budget-of-uncertainty robust LP (exact arithmetic).

Source: D. Bertsimas & M. Sim, "The price of robustness",
Operations Research 52(1), 2004 - the budget-of-uncertainty model:
row i's coefficients deviate within +/- A_hat[i][j] and at most
Gamma_i of them deviate at once. For x >= 0 the robust counterpart
is the LP (their sec. 2):

    A_bar_i' x + Gamma_i z_i + sum_j p_ij <= b_i
    z_i + p_ij >= A_hat[i][j] x_j        z, p >= 0

solved here with the repo's exact-Fraction two-phase simplex, so the
returned objective carries the simplex' duality certificate. Gamma = 0
recovers the nominal problem and Gamma >= n recovers the Soyster
worst case (A_bar + A_hat); the price of robustness (robust minus
nominal objective) is reported, not assumed. Non-integer Gamma is
allowed by the formulation (the paper permits real budgets); the
subset-enumeration oracle in the tests applies to integer Gamma.

Optional ub adds the rows x_j <= ub_j (the module's rows are "<=";
an ">=" row can be written by negating it, as elsewhere in lp/).

Oracles (tests/test_robust.py):
- scenario enumeration: for tiny instances every per-row deviation
  set (|S| <= Gamma, integer Gamma) is written as a row of one big
  nominal LP; its exact optimum must equal the counterpart's.
- direct worst-case check on the returned x via worst_case_lhs
  (top-Gamma of A_hat[j]*x[j], independent of the LP machinery).
- Gamma = 0 == nominal exactly; Gamma >= n == Soyster exactly;
  objective nondecreasing in Gamma; a hand-locked example
  (x = (8/5, 8/5), obj = -16/5) and a lock where the robust problem
  is infeasible while the nominal one is feasible.
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import List, Optional, Sequence, Tuple, Union

from .simplex import LPStatus, solve_lp

Number = Union[int, Fraction]


class RobustError(ValueError):
    """Invalid inputs or a non-optimal solve in the robust LP."""


@dataclass(frozen=True)
class RobustResult:
    """Robust optimum plus the nominal comparison (price of robustness)."""

    x: List[Fraction]
    objective: Fraction
    nominal_objective: Fraction

    @property
    def price_of_robustness(self) -> Fraction:
        """robust objective - nominal objective (>= 0 for a min problem)."""
        return self.objective - self.nominal_objective


def _frac(value, what: str) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value)
    raise RobustError(f"{what} must be int or Fraction, got {value!r}")


def _matrix(A, rows: int, cols: int, what: str) -> List[List[Fraction]]:
    out = [[_frac(v, what) for v in row] for row in A]
    if len(out) != rows:
        raise RobustError(f"{what} must have {rows} rows")
    for row in out:
        if len(row) != cols:
            raise RobustError(f"{what} must have {cols} columns")
    return out


def worst_case_lhs(a_bar: Sequence[Number], a_hat: Sequence[Number],
                   x: Sequence[Number], gamma: Number) -> Fraction:
    """Row's worst-case left-hand side at x: A_bar'x plus the largest
    Gamma-weighted deviation sum over A_hat[j]*x[j] (x must be
    non-negative, as in the model class). Integer Gamma takes the top
    Gamma terms; fractional Gamma adds the next term scaled by the
    remainder (the paper's real-budget extension).

    Independent of the LP - this is the direct check the tests use to
    re-verify a returned solution.
    """
    g = _frac(gamma, "gamma")
    if g < 0:
        raise RobustError("gamma must be non-negative")
    base = sum((_frac(a, "a_bar") * _frac(v, "x")
                for a, v in zip(a_bar, x)), Fraction(0))
    terms = sorted((_frac(h, "a_hat") * _frac(v, "x")
                    for h, v in zip(a_hat, x)), reverse=True)
    whole = int(g)
    dev = sum(terms[:whole], Fraction(0))
    rest = g - whole
    if rest > 0 and whole < len(terms):
        dev += rest * terms[whole]
    return base + dev


def _counterpart(c_f: List[Fraction],
                 A_bar: List[List[Fraction]],
                 A_hat: List[List[Fraction]],
                 b_f: List[Fraction],
                 gammas: List[Fraction],
                 ub_list: Optional[List[Fraction]],
                 ) -> Tuple[List[Fraction], Fraction]:
    """Build and solve the robust counterpart; returns (x, objective)."""
    m, n = len(A_bar), len(c_f)
    nv = n + m + m * n
    off_z, off_p = n, n + m
    c_ext = c_f + [Fraction(0)] * (m + m * n)
    A: List[List[Fraction]] = []
    bb: List[Fraction] = []
    senses: List[str] = []

    for i in range(m):
        row = [Fraction(0)] * nv
        for j in range(n):
            row[j] = A_bar[i][j]
        row[off_z + i] = gammas[i]
        for j in range(n):
            row[off_p + i * n + j] = Fraction(1)
        A.append(row)
        bb.append(b_f[i])
        senses.append("<=")

    for i in range(m):
        for j in range(n):
            row = [Fraction(0)] * nv
            row[j] = A_hat[i][j]
            row[off_z + i] = Fraction(-1)
            row[off_p + i * n + j] = Fraction(-1)
            A.append(row)
            bb.append(Fraction(0))
            senses.append("<=")

    if ub_list is not None:
        for j in range(n):
            row = [Fraction(0)] * nv
            row[j] = Fraction(1)
            A.append(row)
            bb.append(ub_list[j])
            senses.append("<=")

    res = solve_lp(c_ext, A, bb, senses)
    if res.status is not LPStatus.OPTIMAL:
        raise RobustError(f"robust LP not optimal: {res.status.value}")
    assert res.x is not None and res.objective is not None
    return list(res.x[:n]), res.objective


def solve_robust_lp(c: Sequence[Number],
                    A_bar: Sequence[Sequence[Number]],
                    A_hat: Sequence[Sequence[Number]],
                    b: Sequence[Number],
                    gamma: Union[Number, Sequence[Number]],
                    ub: Union[None, Number, Sequence[Number]] = None,
                    ) -> RobustResult:
    """Minimize c'x subject to the robust A_bar/A_hat x <= b rows.

    gamma: one budget for every row, or a per-row sequence.
    ub: optional scalar or per-variable upper bound (x >= 0 always).
    Raises RobustError on bad shapes or a non-optimal solve.
    """
    c_f = [_frac(v, "c") for v in c]
    n = len(c_f)
    if n == 0:
        raise RobustError("need at least one variable")
    m = len(A_bar)
    if m == 0:
        raise RobustError("need at least one row")
    A_bar_f = _matrix(A_bar, m, n, "A_bar")
    A_hat_f = _matrix(A_hat, m, n, "A_hat")
    if len(b) != m:
        raise RobustError("b must have one entry per row")
    b_f = [_frac(v, "b") for v in b]
    for i in range(m):
        if any(v < 0 for v in A_hat_f[i]):
            raise RobustError("A_hat deviations must be non-negative")

    if isinstance(gamma, bool):
        raise RobustError(f"gamma must be a number or sequence, got {gamma!r}")
    if isinstance(gamma, (int, Fraction)):
        gammas = [_frac(gamma, "gamma")] * m
    else:
        if not hasattr(gamma, "__iter__"):
            raise RobustError(f"gamma must be a number or sequence, got {gamma!r}")
        gammas = [_frac(g, "gamma") for g in gamma]
        if len(gammas) != m:
            raise RobustError("gamma must be scalar or have m entries")
    if any(g < 0 for g in gammas):
        raise RobustError("gamma must be non-negative")

    ub_list: Optional[List[Fraction]] = None
    if ub is not None:
        if isinstance(ub, bool):
            raise RobustError(f"ub must be a number or sequence, got {ub!r}")
        if isinstance(ub, (int, Fraction)):
            ub_list = [_frac(ub, "ub")] * n
        else:
            if not hasattr(ub, "__iter__"):
                raise RobustError(f"ub must be a number or sequence, got {ub!r}")
            ub_list = [_frac(u, "ub") for u in ub]
            if len(ub_list) != n:
                raise RobustError("ub must be scalar or have n entries")
        if any(u < 0 for u in ub_list):
            raise RobustError("ub must be non-negative")

    x, obj = _counterpart(c_f, A_bar_f, A_hat_f, b_f, gammas, ub_list)
    # nominal: the same builder at Gamma = 0 collapses to the nominal
    # rows exactly (z carries no cost, p absorbs the full deviation)
    _nx, nom = _counterpart(c_f, A_bar_f, A_hat_f, b_f,
                            [Fraction(0)] * m, ub_list)
    return RobustResult(x=x, objective=obj, nominal_objective=nom)
