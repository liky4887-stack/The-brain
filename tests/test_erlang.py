"""Tests for Erlang-C delay probability and staffing sizing.

Oracles: exact-Fraction locked value (4/9), the c=1 identity
(P = utilization), an independent birth-death recursion, a seeded
discrete-event M/M/c simulation, and a brute-force minimality check
on the staffing level.
"""

import random
from fractions import Fraction

import pytest

from brain_core.staffing import (StaffingError, erlang_c,
                                 simulate_wait_probability, staffing_level)


def test_locked_four_ninths():
    """a = 2, c = 3: numerator = (8/6)*(3/1) = 4; denominator =
    (1 + 2 + 2) + 4 = 9; P(wait) = 4/9 exactly."""
    p = erlang_c(2, 3)
    assert isinstance(p, Fraction)
    assert p == Fraction(4, 9)


def test_single_server_identity_is_utilization():
    """c = 1: P(wait) == a (classical M/M/1 result)."""
    for a in (0.1, 0.5, 0.7, 0.99, 0.0):
        assert erlang_c(a, 1) == pytest.approx(a, abs=1e-12)


def test_birth_death_recursion_oracle():
    """Independent derivation: pi_k by the balance recursion
    (pi_k = pi_{k-1} * a/k up to c, then * a/c), geometric tail
    summed in closed form - must equal the module's factorial form
    exactly (both exact Fractions of the same rational)."""
    rng = random.Random(11)
    for _ in range(15):
        a = rng.randint(1, 7)
        c = a + rng.randint(1, 6)          # c > a so P < 1
        pi = [Fraction(1)]
        for k in range(1, c + 1):
            pi.append(pi[-1] * Fraction(a, k))
        for _k in range(c + 1, c + 5):     # a few terms, then closed tail
            pi.append(pi[-1] * Fraction(a, c))
        # full tail from pi_c: sum_{k>=c} pi_k = pi_c / (1 - a/c)
        tail = pi[c] / (1 - Fraction(a, c))
        total_before = sum(pi[:c])
        p_recursion = tail / (total_before + tail)
        assert erlang_c(a, c) == p_recursion


def test_load_at_or_above_capacity_is_certain_delay():
    assert erlang_c(3, 3) == 1
    assert erlang_c(5, 3) == 1
    assert erlang_c(3.5, 3) == 1.0


def test_float_and_exact_paths_agree():
    exact = erlang_c(Fraction(5, 2), 4)
    floating = erlang_c(2.5, 4)
    assert floating == pytest.approx(float(exact), abs=1e-12)


def test_simulation_matches_exact_within_monte_carlo():
    """Seeded M/M/c discrete-event sim vs the closed form."""
    for a, c in [(2, 3), (4, 8)]:
        sim = simulate_wait_probability(a, c, arrivals=200_000)
        exact = float(erlang_c(a, c))
        # 200k arrivals: sigma <= 0.0012; 6 sigma ~ 0.007
        assert abs(sim - exact) < 0.015, (a, c, sim, exact)


def test_staffing_level_bruteforce_minimality():
    """c* = 8 for a = 4 at target 0.1, and c*-1 must FAIL."""
    c_star = staffing_level(4, 0.1)
    assert c_star == 8
    assert float(erlang_c(4, c_star)) <= 0.1
    assert float(erlang_c(4, c_star - 1)) > 0.1

    # brute-force agreement on random targets
    rng = random.Random(5)
    for _ in range(8):
        a = rng.randint(1, 6)
        target = rng.choice([0.05, 0.1, 0.2, 0.3])
        c = staffing_level(a, target)
        assert float(erlang_c(a, c)) <= target
        if c > 1:
            assert float(erlang_c(a, c - 1)) > target


def test_monotonicity():
    a = 4
    probs = [float(erlang_c(a, c)) for c in range(5, 12)]
    # more servers -> less waiting: decreasing in c
    assert probs == sorted(probs, reverse=True)
    loads = [float(erlang_c(x, 8)) for x in range(1, 8)]
    assert loads == sorted(loads)                 # up in a


def test_validation_errors():
    with pytest.raises(StaffingError):
        erlang_c(2, 0)                # no servers
    with pytest.raises(StaffingError):
        erlang_c(2, 1.5)              # non-integer servers
    with pytest.raises(StaffingError):
        erlang_c(-1, 3)               # negative load
    with pytest.raises(StaffingError):
        erlang_c(float("nan"), 3)     # non-finite load
    with pytest.raises(StaffingError):
        staffing_level(4, 0.0)        # target not in (0,1)
    with pytest.raises(StaffingError):
        staffing_level(4, 1.0)
    with pytest.raises(StaffingError):
        staffing_level(4, 0.01, max_servers=2)   # unreachable target
