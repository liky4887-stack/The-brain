"""Erlang-C delay probability and queueing-based staffing sizing.

Source: A.K. Erlang, "The theory of probabilities and telephone
conversations", Nyt Tidsskrift for Matematik B20, 1917 - the delay
formula for the M/M/c queue with c servers and Poisson arrivals
(primary-paper citation, same pattern as Kuhn 1955 / Johnson 1954).
With offered load a = lambda/mu (in erlangs):

    P(wait) = [a^c / c! * c / (c - a)] /
              [sum_{k=0}^{c-1} a^k / k! + a^c / c! * c / (c - a)]
    P(wait) = 1 for a >= c   (the c/(c-a) term diverges / no spare
                              server ever exists)

This is the "will customers wait?" number behind staffing-to-SLA:
the smallest c with P(wait) <= target is the shift headcount for the
service-level target (roster assignment then fills those seats -
staffing/roster.py).

Oracles (tests/test_erlang.py):
- Exact-Fraction locked value: a = 2, c = 3 -> P = 4/9 (hand-summed).
- The c = 1 identity P(wait) == a (classical single-server result:
  delay probability equals utilization).
- An independent birth-death recursion (pi_k = pi_{k-1} * a/k for
  k <= c, then * a/c; P = sum_{k>=c} pi_k / sum_all) must agree with
  the closed form to 1e-12 on random integer loads.
- A seeded discrete-event M/M/c simulation must match P(wait) within
  Monte-Carlo tolerance (true independent oracle).
- Staffing sizing: brute force - c* is the smallest c whose P meets
  the target (re-check c*-1 fails).
"""

from __future__ import annotations

import heapq
import math
import random
from fractions import Fraction
from typing import Union

Number = Union[int, float, Fraction]


class StaffingError(ValueError):
    """Invalid inputs to the Erlang-C computation."""


def _load(value: Number) -> Number:
    """Keep ints/Fractions exact; reject nonsense."""
    if isinstance(value, float):
        if not math.isfinite(value) or value < 0:
            raise StaffingError("offered_load must be finite and >= 0")
        return value
    if value < 0:
        raise StaffingError("offered_load must be >= 0")
    return value


def erlang_c(offered_load: Number, servers: int) -> Union[Fraction, float]:
    """Probability an arriving customer waits (Erlang's delay formula).

    Exact Fraction arithmetic when offered_load is int or Fraction;
    float arithmetic when it is a float. servers must be >= 1.
    """
    if not isinstance(servers, int) or servers < 1:
        raise StaffingError("servers must be a positive integer")
    a = _load(offered_load)
    if isinstance(a, float):
        if a >= servers:
            return 1.0
        total = 0.0
        term = 1.0  # a^k / k!
        for k in range(servers):
            total += term
            term *= a / (k + 1)
        # term is now a^c / c!
        tail = term * (servers / (servers - a))
        if math.isfinite(total) and math.isfinite(tail):
            return tail / (total + tail)
        # High offered loads overflow the direct terms (a^k/k! grows
        # until k ~ a, peaking near e^a); recompute in log space. The
        # direct path above is untouched, so every finite result it
        # already produced is preserved bit-for-bit.
        return _erlang_c_logspace(a, servers)
    # exact path: a is int or Fraction
    if Fraction(a) >= servers:
        return Fraction(1)
    f_total = Fraction(0)
    f_term = Fraction(1)
    for k in range(servers):
        f_total += f_term
        f_term *= Fraction(a) / (k + 1)
    # f_term is now a^c / c!
    f_tail = f_term * Fraction(servers) / (Fraction(servers) - Fraction(a))
    return f_tail / (f_total + f_tail)


def _erlang_c_logspace(a: float, servers: int) -> float:
    """Erlang-C via log-gamma terms: log(a^k/k!) = k*log(a) - lgamma(k+1).

    All terms are normalized by the largest log-term before
    exponentiating, so no intermediate overflows regardless of load.
    Caller guarantees 0 < a < servers.
    """
    log_a = math.log(a)
    c = servers
    log_terms = [k * log_a - math.lgamma(k + 1) for k in range(c)]
    tail_log = c * log_a - math.lgamma(c + 1) + math.log(c) - math.log(c - a)
    m = max(max(log_terms), tail_log)
    total = sum(math.exp(t - m) for t in log_terms)
    tail = math.exp(tail_log - m)
    return tail / (total + tail)


def staffing_level(offered_load: Number, target_wait: float,
                   max_servers: int = 10_000) -> int:
    """Smallest c with erlang_c(a, c) <= target_wait.

    Brute-force over c (each evaluation is O(c)); raises if no
    c <= max_servers meets the target.
    """
    if not 0.0 < target_wait < 1.0:
        raise StaffingError("target_wait must lie in (0, 1)")
    a = _load(offered_load)
    for c in range(1, max_servers + 1):
        p = erlang_c(a, c)
        if float(p) <= target_wait:
            return c
    raise StaffingError(
        f"no server count <= {max_servers} meets target {target_wait}")


def simulate_wait_probability(offered_load: Number, servers: int,
                              arrivals: int = 200_000,
                              seed: int = 20261215) -> float:
    """Seeded discrete-event M/M/c simulation of P(wait) - an
    independent oracle for erlang_c (tests only; not a planner)."""
    if not isinstance(servers, int) or servers < 1:
        raise StaffingError("servers must be a positive integer")
    a = _load(offered_load)
    if float(a) >= servers:
        return 1.0
    if float(a) == 0.0:
        return 0.0
    rng = random.Random(seed)
    # scale: mu = 1 per server stream, lambda = a  (a = lambda/mu)
    lam = float(a)
    mu = 1.0
    free = [0.0] * servers  # earliest free time per server
    heapq.heapify(free)
    t = 0.0
    waits = 0
    for _ in range(arrivals):
        t += rng.expovariate(lam)
        earliest = heapq.heappop(free)
        if earliest > t:
            waits += 1
        # the arrival occupies the earliest-free server from
        # max(earliest, t); its service time pushes the free slot on
        start = earliest if earliest > t else t
        heapq.heappush(free, start + rng.expovariate(mu))
    return waits / arrivals
