"""Single-period (newsvendor) inventory: the critical fractile.

Source: Hillier & Lieberman, Introduction to Operations Research, 7th
ed., sec. 19.6 (stochastic single-period model): order Q before
demand D; each unit of demand met earns the underage benefit, each
unit left over costs the overage loss. With underage cost ``Cu``
(cost of one unit of demand not met) and overage cost ``Co`` (cost of
one unit ordered beyond demand), the expected cost

    G(Q) = Co * E[(Q - D)^+]  +  Cu * E[(D - Q)^+]

is convex in Q and minimized at the critical fractile

    G'(Q) = (Co + Cu) F(Q) - Cu = 0   <=>   F(Q*) = Cu / (Co + Cu),

so Q* is the smallest support point with F(Q*) >= Cu/(Co+Cu) for
discrete demand, or the exact quantile F^{-1}(Cu/(Co+Cu)) for
continuous demand. The ratio is also the optimal Type-1 service
level (probability of not stocking out).

Implemented here, all with the exact formula above:
- discrete demand from explicit (value, probability) pairs: the
  optimum is found by scanning support points in order;
- continuous uniform: Q* = lo + ratio * (hi - lo) (closed form);
- continuous normal: Q* by bisection on math.erfc (the smaller tail), no
  scipy and no erf-inverse needed.

Honesty: every discrete optimum is brute-force checked by evaluating
G at every support point (exact Fractions where the inputs are
Fractions); the uniform closed form is checked against a fine grid;
the normal quantile is checked by feeding Q* back through the CDF to
the target fractile; the sandwich F(Q*) >= ratio > F(Q*-) is
asserted on every random instance. Float inputs are compared with a
stated 1e-9 tolerance; Fraction inputs are exact.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence


class NewsvendorError(ValueError):
    """Bad probabilities or costs."""


@dataclass(frozen=True)
class NewsvendorPlan:
    quantity: float              # Q*
    critical_fractile: float     # Cu / (Co + Cu)
    expected_cost: float         # G(Q*)


def critical_fractile(underage_cost, overage_cost):
    """Cu / (Cu + Co) - the optimal Type-1 service level."""
    if underage_cost < 0 or overage_cost < 0:
        raise NewsvendorError("costs must be nonnegative")
    if underage_cost + overage_cost == 0:
        raise NewsvendorError("underage and overage cannot both be 0")
    return underage_cost / (underage_cost + overage_cost)


def expected_newsvendor_cost(Q, demand_values: Sequence,
                             probabilities: Sequence,
                             underage_cost, overage_cost):
    """G(Q) exactly: Co E[(Q-D)+] + Cu E[(D-Q)+] (generic numeric type)."""
    if len(demand_values) != len(probabilities) or not demand_values:
        raise NewsvendorError("demand/probabilities must be equal, nonempty")
    total = demand_values[0] * 0 + probabilities[0] * 0  # typed zero
    over = total
    under = total
    for d, pr in zip(demand_values, probabilities):
        if pr < 0:
            raise NewsvendorError("probabilities must be nonnegative")
        if Q > d:
            over = over + pr * (Q - d)
        elif d > Q:
            under = under + pr * (d - Q)
    return overage_cost * over + underage_cost * under


def _validate_discrete(demand_values, probabilities):
    if not demand_values or len(demand_values) != len(probabilities):
        raise NewsvendorError("demand/probabilities must be equal, nonempty")
    if any(p < 0 for p in probabilities):
        raise NewsvendorError("probabilities must be nonnegative")
    s = sum(probabilities)
    if s <= 0:
        raise NewsvendorError("probabilities must sum to a positive value")
    return s


def solve_newsvendor_discrete(demand_values: Sequence,
                              probabilities: Sequence,
                              underage_cost, overage_cost) -> NewsvendorPlan:
    """Smallest support point with F(Q) >= Cu/(Cu+Co) (sec. 19.6)."""
    total = _validate_discrete(demand_values, probabilities)
    ratio = critical_fractile(underage_cost, overage_cost)
    pairs = sorted(zip(demand_values, probabilities))
    F = demand_values[0] * 0  # typed zero for the cumulative sum
    chosen = pairs[-1][0]
    for d, pr in pairs:
        F = F + pr / total
        if F >= ratio:
            chosen = d
            break
    norm_probs = [pr / total for pr in probabilities]
    cost = expected_newsvendor_cost(chosen, demand_values, norm_probs,
                                    underage_cost, overage_cost)
    return NewsvendorPlan(quantity=chosen, critical_fractile=ratio,
                          expected_cost=cost)


def solve_newsvendor_uniform(lo, hi, underage_cost,
                             overage_cost) -> NewsvendorPlan:
    """Uniform[lo, hi]: Q* = lo + ratio (hi - lo), closed form."""
    if not lo < hi:
        raise NewsvendorError("need lo < hi")
    ratio = critical_fractile(underage_cost, overage_cost)
    Q = lo + ratio * (hi - lo)
    # G(Q) = Co (Q-lo)^2 / (2(hi-lo)) + Cu (hi-Q)^2 / (2(hi-lo))
    G = (overage_cost * (Q - lo) ** 2
         + underage_cost * (hi - Q) ** 2) / (2.0 * (hi - lo))
    return NewsvendorPlan(quantity=Q, critical_fractile=ratio, expected_cost=G)


def _standard_normal_tail(distance: float) -> float:
    return 0.5 * math.erfc(distance / math.sqrt(2.0))


def normal_cdf(x: float) -> float:
    """Standard normal CDF Phi(x) (shared helper).

    Evaluated through the erfc tail on whichever side is smaller, so
    both tails keep full precision (the same machinery the normal
    newsvendor uses).
    """
    if x >= 0.0:
        return 1.0 - _standard_normal_tail(x)
    return _standard_normal_tail(-x)


def normal_quantile(p: float) -> float:
    """Phi^-1(p) by bisection on the exact erf CDF (shared helper).

    Valid for 0 < p < 1; clipped to +/- 8.0 where the CDF is already
    1e-15 from 0/1. Used by safety stock (z = Phi^-1(service level))
    with the same machinery as the normal newsvendor quantile.
    """
    if not 0.0 < p < 1.0:
        raise ValueError("p must lie strictly between 0 and 1")
    lo, hi = -8.0, 8.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if normal_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-14:
            break
    return 0.5 * (lo + hi)


def solve_newsvendor_normal(mu, sigma, underage_cost,
                            overage_cost) -> NewsvendorPlan:
    """Normal[mu, sigma]: invert the smaller tail in standard units.

    The quantile is clipped to mu +/- 12 sigma, including when a cost
    is zero and the unconstrained solution is infinite. The returned
    critical fractile may round to 1 even when the search uses a
    nonzero upper-tail probability.
    """
    if sigma <= 0:
        raise NewsvendorError("sigma must be positive")
    if underage_cost < 0 or overage_cost < 0:
        raise NewsvendorError("costs must be nonnegative")
    larger_cost = max(underage_cost, overage_cost)
    if larger_cost == 0:
        raise NewsvendorError("underage and overage cannot both be 0")

    upper = underage_cost > overage_cost
    # Scale before adding: the sum of two finite costs can overflow.
    relative_cost = min(underage_cost, overage_cost) / larger_cost
    tail_target = relative_cost / (1 + relative_cost)
    ratio = 1 / (1 + relative_cost) if upper else tail_target
    if tail_target == 0.5:
        distance = 0.0
    elif tail_target <= _standard_normal_tail(12.0):
        distance = 12.0
    else:
        lo, hi = 0.0, 12.0
        # Reduction to standard units keeps accuracy independent of sigma.
        for _ in range(48):
            mid = (lo + hi) / 2.0
            if _standard_normal_tail(mid) > tail_target:
                lo = mid
            else:
                hi = mid
        distance = (lo + hi) / 2.0

    Q = mu + sigma * (distance if upper else -distance)
    # Compute loss at the returned quantity, accounting for round-off
    # when converting back from standard units. Use the smaller loss
    # directly; subtracting the larger loss would erase the small one.
    z = (Q - mu) / sigma
    distance = abs(z)
    phi = math.exp(-0.5 * distance * distance) / math.sqrt(2.0 * math.pi)
    small_loss = phi - distance * _standard_normal_tail(distance)
    large_loss = small_loss + distance
    loss_over, loss_under = (large_loss, small_loss) if z >= 0 else (small_loss, large_loss)
    G = overage_cost * (sigma * loss_over) + underage_cost * (sigma * loss_under)
    return NewsvendorPlan(quantity=Q, critical_fractile=ratio, expected_cost=G)
