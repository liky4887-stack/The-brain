"""Two-stage stochastic linear programming by sample average
approximation (SAA).

Source: A.J. Kleywegt, V.A. Shapiro & H. Homem-de-Mello, "The sample
average approximation method for stochastic discrete optimization",
SIAM J. Optimization 12(2), 2002 - the SAA principle: replace the
expectation in a stochastic program with the average over S sampled
scenarios. Here the two-stage linear case:

    min c'x + (1/S) sum_s q' y_s
    s.t. stage-1 rows on x alone (A x <sense> a)
         T x + W_s y_s = h_s     for every scenario s
         x, y_s >= 0

The SAA problem is one deterministic LP, solved with the repo's exact
Fraction simplex so the objective is exact and duality-certified. The
reported confidence interval uses the scenario total costs with a
normal approximation (documented as approximate; it is a readout, not
a claim of coverage).

Oracles (tests/test_saa.py):
- T = 0 (no first-stage coupling): the problem splits - stage 1 and
  each scenario's recourse minimize independently, and the reported
  objective must equal the sum exactly (hand-locked example:
  stage 1 = 2, recourse scenario costs 1, 2, 3 -> objective 4).
- the reported objective recomputes exactly as c'x + mean(q'y_s)
  from the returned vectors (independent recomputation).
- coupling instances (T != 0) cross-checked against scipy.linprog
  (float oracle) to 1e-6.
- the CI endpoints recompute from the scenario costs with the
  normal-approximation formula (stdlib NormalDist for z_0.975).
"""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import sqrt
from statistics import NormalDist
from typing import List, Sequence, Union

from ..lp.simplex import LPStatus, solve_lp

Number = Union[int, Fraction]


class SaaError(ValueError):
    """Invalid inputs to the SAA solve."""


@dataclass(frozen=True)
class SaaResult:
    """First-stage decision, per-scenario recourse, exact objective,
    and the normal-approximation interval over scenario costs."""

    x: List[Fraction]
    recourse: List[List[Fraction]]
    objective: Fraction                 # c'x + mean_s q'y_s (exact)
    scenario_costs: List[Fraction]      # c'x + q'y_s per scenario
    ci95_lo: Fraction                   # normal approx on scenario costs
    ci95_hi: Fraction


def _frac(value, what: str) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Fraction(value)
    raise SaaError(f"{what} must be int or Fraction, got {value!r}")


def solve_saa(c: Sequence[Number],
              A: Sequence[Sequence[Number]], a: Sequence[Number],
              senses: Sequence[str],
              T: Sequence[Sequence[Number]],
              W: Sequence[Sequence[Sequence[Number]]],
              h: Sequence[Sequence[Number]],
              q: Sequence[Number],
              ) -> SaaResult:
    """Solve the two-stage SAA LP described in the module docstring.

    W is a list of S scenario matrices (each rows(T) x len(q)); h a
    list of S scenario right-hand sides (each len rows(T)); q is the
    shared recourse cost vector. Stage-1 rows may be empty (A = []).
    """
    c_f = [_frac(v, "c") for v in c]
    n = len(c_f)
    if n == 0:
        raise SaaError("need at least one first-stage variable")
    q_f = [_frac(v, "q") for v in q]
    p = len(q_f)
    if p == 0:
        raise SaaError("need at least one recourse variable")

    A_f = [[_frac(v, "A") for v in row] for row in A]
    if len(A_f) != len(a) or len(A_f) != len(senses):
        raise SaaError("A, a, senses must have matching row counts")
    for row in A_f:
        if len(row) != n:
            raise SaaError("every stage-1 row must have n entries")
    for sn in senses:
        if sn not in ("<=", ">=", "=="):
            raise SaaError(f"unknown sense {sn!r}")
    a_f = [_frac(v, "a") for v in a]

    T_f = [[_frac(v, "T") for v in row] for row in T]
    r = len(T_f)
    if r == 0:
        raise SaaError("need at least one linking row (T)")
    for row in T_f:
        if len(row) != n:
            raise SaaError("every T row must have n entries")

    if len(W) != len(h) or len(W) == 0:
        raise SaaError("W and h must be non-empty lists of equal length")
    S = len(W)
    W_f: List[List[List[Fraction]]] = []
    for s in range(S):
        mat = [[_frac(v, "W") for v in row] for row in W[s]]
        if len(mat) != r:
            raise SaaError(f"W[{s}] must have {r} rows")
        for row in mat:
            if len(row) != p:
                raise SaaError(f"W[{s}] must have {p} columns")
        W_f.append(mat)
    if any(len(h[s]) != r for s in range(S)):
        raise SaaError(f"every h[s] must have {r} entries")
    h_f = [[_frac(v, "h") for v in row] for row in h]

    # variables: x (n) then y_1..y_S (S * p)
    S_frac = Fraction(S)
    c_ext = list(c_f) + [v / S_frac for v in q_f] * S
    A_ext: List[List[Fraction]] = []
    b_ext: List[Fraction] = []
    senses_ext: List[str] = []

    for i in range(len(A_f)):
        row = [Fraction(0)] * (n + S * p)
        for j in range(n):
            row[j] = A_f[i][j]
        A_ext.append(row)
        b_ext.append(a_f[i])
        senses_ext.append(senses[i])

    for s in range(S):
        for i in range(r):
            row = [Fraction(0)] * (n + S * p)
            for j in range(n):
                row[j] = T_f[i][j]
            base = n + s * p
            for k in range(p):
                row[base + k] = W_f[s][i][k]
            A_ext.append(row)
            b_ext.append(h_f[s][i])
            senses_ext.append("==")

    if not A_ext:
        raise SaaError("no constraints at all")
    res = solve_lp(c_ext, A_ext, b_ext, senses_ext)
    if res.status is not LPStatus.OPTIMAL:
        raise SaaError(f"SAA LP not optimal: {res.status.value}")
    assert res.x is not None and res.objective is not None

    x = list(res.x[:n])
    recourse = [list(res.x[n + s * p: n + (s + 1) * p]) for s in range(S)]
    stage1 = sum(c_f[j] * x[j] for j in range(n))
    scenario_costs = [stage1
                      + sum((q_f[k] * recourse[s][k] for k in range(p)),
                            Fraction(0))
                      for s in range(S)]
    mean = sum(scenario_costs) / S_frac
    # normal-approximation interval on the scenario total costs
    if S > 1:
        var = sum((v - mean) ** 2 for v in scenario_costs) / (S - 1)
        se = sqrt(float(var)) / sqrt(S)
        z = NormalDist().inv_cdf(0.975)
        mid = float(mean)
        lo = Fraction(mid - z * se)
        hi = Fraction(mid + z * se)
    else:
        lo = hi = mean
    assert mean == res.objective  # same LP, recomputed two ways
    return SaaResult(x=x, recourse=recourse, objective=res.objective,
                     scenario_costs=scenario_costs, ci95_lo=lo, ci95_hi=hi)
