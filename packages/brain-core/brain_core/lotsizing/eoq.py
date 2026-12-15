"""Economic order quantity: the basic EOQ and EOQ with planned shortages.

Source: Hillier & Lieberman, Introduction to Operations Research, 7th
ed., sec. 19.3 (deterministic continuous-review models): the basic
EOQ model - constant demand rate ``a`` (units per unit time), order
cost ``K`` per batch, unit purchase cost ``c``, holding cost ``h`` per
unit per unit of time held, no shortages allowed - and the EOQ model
with planned shortages - backorders are filled on arrival, priced at
``p`` per unit per unit of time of delay.

Basic model: ordering quantity Q gives a cycle of length Q/a with
average inventory Q/2, so the total cost per unit time is

    C(Q) = K a / Q  +  h Q / 2  +  c a          (the last term is
                                                constant in Q)

C is strictly convex on (0, inf): C'(Q) = -Ka/Q^2 + h/2 = 0 gives

    Q* = sqrt(2 K a / h),        C(Q*) = sqrt(2 K a h) + c a,

and C'(Q*) = 0 is exactly the equal-split identity
``K a / Q* == h Q* / 2`` (ordering cost rate equals holding cost rate
at the optimum - the arithmetic-geometric mean argument behind the
formula).

Planned shortages: an order of Q fills a maximum backorder level S,
leaving Q - S on hand. Average inventory over a cycle is
(Q-S)^2/(2Q) and average backorders S^2/(2Q), so

    C(Q, S) = K a / Q + h (Q-S)^2 / (2Q) + p S^2 / (2Q) + c a.

dC/dS = 0 gives the split S = Q h/(h+p); substituting collapses the
last two terms to h p Q / (2(h+p)), hence

    Q* = sqrt(2 K a (h+p) / (h p)),   S* = Q* h / (h+p),

which is strictly larger than the no-shortage Q* (the book's point:
allowing shortages enlarges the order). The cost rate at the optimum
is sqrt(2 K a h p / (h+p)) + c a.

Honesty: closed forms are checked against dense grid search over Q
(and S) on seeded random parameters, against the equal-split
identity, against exact proportionality in K, a and h, and against
convexity of C on a grid. No numeric example from the book is
reproduced or locked here.
"""

from __future__ import annotations

import math
from dataclasses import dataclass


class EOQError(ValueError):
    """Nonpositive or missing model parameters."""


@dataclass(frozen=True)
class EOQPlan:
    quantity: float          # Q*
    cycle_time: float        # Q*/a
    avg_inventory: float     # Q*/2
    ordering_cost_rate: float    # K a / Q*
    holding_cost_rate: float     # h Q* / 2
    purchase_cost_rate: float    # c a
    total_cost_rate: float       # C(Q*)


@dataclass(frozen=True)
class EOQShortagePlan:
    quantity: float          # Q*
    max_backorder: float     # S*
    cycle_time: float
    avg_inventory: float     # (Q*-S*)^2 / (2 Q*)
    avg_backorder: float     # S*^2 / (2 Q*)
    total_cost_rate: float   # C(Q*, S*)


def _check(a, K, h, c=0.0):
    if a <= 0:
        raise EOQError("demand rate a must be positive")
    if K <= 0:
        raise EOQError("order cost K must be positive")
    if h <= 0:
        raise EOQError("holding cost h must be positive")
    if c < 0:
        raise EOQError("unit cost c must be nonnegative")


def eoq_cost_rate(Q, a, K, h, c=0.0) -> float:
    """C(Q) = K a / Q + h Q / 2 + c a (basic model), per unit time."""
    if Q <= 0:
        raise EOQError("Q must be positive")
    return K * a / Q + h * Q / 2.0 + c * a


def solve_eoq(a, K, h, c=0.0) -> EOQPlan:
    """Closed-form basic EOQ: Q* = sqrt(2 K a / h) (sec. 19.3)."""
    _check(a, K, h, c)
    Q = math.sqrt(2.0 * K * a / h)
    return EOQPlan(
        quantity=Q,
        cycle_time=Q / a,
        avg_inventory=Q / 2.0,
        ordering_cost_rate=K * a / Q,
        holding_cost_rate=h * Q / 2.0,
        purchase_cost_rate=c * a,
        total_cost_rate=K * a / Q + h * Q / 2.0 + c * a,
    )


def shortage_cost_rate(Q, S, a, K, h, p, c=0.0) -> float:
    """C(Q, S) for the planned-shortage model, per unit time."""
    if Q <= 0:
        raise EOQError("Q must be positive")
    if S < 0 or S > Q:
        raise EOQError("S must lie in [0, Q]")
    return (K * a / Q + h * (Q - S) ** 2 / (2.0 * Q)
            + p * S * S / (2.0 * Q) + c * a)


def solve_eoq_with_shortage(a, K, h, p, c=0.0) -> EOQShortagePlan:
    """Closed-form EOQ with planned shortages (sec. 19.3)."""
    _check(a, K, h, c)
    if p <= 0:
        raise EOQError("shortage cost p must be positive")
    Q = math.sqrt(2.0 * K * a * (h + p) / (h * p))
    S = Q * h / (h + p)
    avg_inv = (Q - S) ** 2 / (2.0 * Q)
    avg_back = S * S / (2.0 * Q)
    return EOQShortagePlan(
        quantity=Q,
        max_backorder=S,
        cycle_time=Q / a,
        avg_inventory=avg_inv,
        avg_backorder=avg_back,
        total_cost_rate=K * a / Q + h * avg_inv + p * avg_back + c * a,
    )
