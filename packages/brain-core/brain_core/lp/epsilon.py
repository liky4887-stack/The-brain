"""epsilon-constraint multi-objective sweeps over an LP feasible set.

Source: Y.Y. Haimes, L.S. Lasdon & D.A. Wismer, "On a bicriterion
formulation of the problems of integrated system identification and
system optimization", IEEE Trans. Systems, Man, and Cybernetics 1(3),
1971 - the epsilon-constraint method: minimize objective 1 subject to
a bound f2(x) <= epsilon on objective 2; sweeping epsilon traces the
Pareto front. For pure LPs the image is convex, so weighted sums also
reach every efficient point in theory - the sweep is still the
formulation users extend to integer variants, and it is the method
that does not require normalizing or weighting the two objectives.

Every solve is the exact-Fraction simplex, so each front point carries
its duality certificate.

Oracles (tests/test_epsilon.py):
- a hand-locked front: min x1 s.t. x1 + x2 = 2, x2 <= eps, x >= 0
  gives f1 = 2 - eps on [0, 2] (exact at several eps).
- independent vertex enumeration (tests.test_simplex.brute_force_min)
  must return the same f1 for every swept eps on tiny random LPs -
  an oracle with no shared code with the sweep.
- properties: f1 nonincreasing in eps; returned pairs are pairwise
  non-dominated after nondominated(); infeasible eps are omitted
  (locked).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Iterable, List, Sequence, Union

from .simplex import LPStatus, solve_lp

Number = Union[int, Fraction]


class EpsilonError(ValueError):
    """Invalid inputs to the epsilon-constraint sweep."""


@dataclass(frozen=True)
class ParetoPoint:
    """One front point: the decision vector, both objectives, and the
    epsilon bound that produced it."""

    x: List[Fraction]
    f1: Fraction
    f2: Fraction
    epsilon: Fraction


def _frac(value, what: str) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value)
    raise EpsilonError(f"{what} must be int or Fraction, got {value!r}")


def epsilon_sweep(c1: Sequence[Number], c2: Sequence[Number],
                  A: Sequence[Sequence[Number]], b: Sequence[Number],
                  senses: Sequence[str],
                  eps_values: Iterable[Number],
                  ) -> List[ParetoPoint]:
    """Solve min c1'x for each eps in eps_values with c2'x <= eps.

    Points are returned in the order swept. Eps values whose augmented
    problem is infeasible are omitted (a bound below the attainable
    range of f2 has no front point); other solver statuses raise.
    """
    c1_f = [_frac(v, "c1") for v in c1]
    c2_f = [_frac(v, "c2") for v in c2]
    n = len(c1_f)
    if n == 0 or len(c2_f) != n:
        raise EpsilonError("c1 and c2 must be non-empty and the same length")
    A_f = [[_frac(v, "A") for v in row] for row in A]
    if len(A_f) != len(b) or len(A_f) != len(senses):
        raise EpsilonError("A, b, senses must have matching row counts")
    for row in A_f:
        if len(row) != n:
            raise EpsilonError("every row of A must have n entries")
    for s in senses:
        if s not in ("<=", ">=", "=="):
            raise EpsilonError(f"unknown sense {s!r}")

    out: List[ParetoPoint] = []
    for raw in eps_values:
        eps = _frac(raw, "eps")
        row2 = [list(row) for row in A_f] + [list(c2_f)]
        b2 = [_frac(v, "b") for v in b] + [eps]
        s2 = list(senses) + ["<="]
        res = solve_lp(c1_f, row2, b2, s2)
        if res.status is LPStatus.INFEASIBLE:
            continue
        if res.status is not LPStatus.OPTIMAL:
            raise EpsilonError(f"LP not optimal for eps={eps}: "
                               f"{res.status.value}")
        assert res.x is not None and res.objective is not None
        f2 = sum((c2_f[j] * res.x[j] for j in range(n)), Fraction(0))
        out.append(ParetoPoint(x=list(res.x), f1=res.objective,
                               f2=f2, epsilon=eps))
    return out


def nondominated(points: Sequence[ParetoPoint]) -> List[ParetoPoint]:
    """Drop every point weakly dominated by another (strict in at
    least one objective); exact duplicates collapse to one."""
    keep: List[ParetoPoint] = []
    for p in points:
        dominated = False
        for q in points:
            if q is p:
                continue
            if (q.f1 <= p.f1 and q.f2 <= p.f2
                    and (q.f1 < p.f1 or q.f2 < p.f2)):
                dominated = True
                break
        if not dominated and not any(
                r.f1 == p.f1 and r.f2 == p.f2 for r in keep):
            keep.append(p)
    return keep
