"""Newsvendor critical fractile vs brute force, grids, and CDF feed-back.

Oracles:
1. Discrete: evaluate G at EVERY support point (exact Fractions on
   random rational instances) - the fractile rule must attain the
   minimum; plus the sandwich F(Q*) >= ratio > F(Q*-).
2. Uniform: the closed form against a fine grid of candidate Q's.
3. Normal: feed Q* back through the erf CDF - it must return the
   target fractile; plus mu symmetry at ratio 1/2.
4. Hand-locked textbook-size examples with all values computed in
   the test itself.
"""

import math
import random
import sys
from fractions import Fraction as F
from pathlib import Path
from statistics import NormalDist

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.lotsizing.newsvendor import (
    NewsvendorError,
    critical_fractile,
    expected_newsvendor_cost,
    solve_newsvendor_discrete,
    solve_newsvendor_normal,
    solve_newsvendor_uniform,
)


def test_critical_fractile_arithmetic():
    assert critical_fractile(4, 1) == 0.8
    assert critical_fractile(1, 3) == 0.25
    assert critical_fractile(2, 2) == 0.5
    with pytest.raises(NewsvendorError):
        critical_fractile(-1, 1)
    with pytest.raises(NewsvendorError):
        critical_fractile(0, 0)


def test_hand_example_discrete_exact():
    # demand in {0, 10, 20} with equal probabilities, Cu = 4, Co = 1
    # -> ratio 0.8; F(0) = 1/3, F(10) = 2/3, F(20) = 1 -> Q* = 20.
    vals = [0, 10, 20]
    probs = [F(1, 3)] * 3
    plan = solve_newsvendor_discrete(vals, probs, F(4), F(1))
    assert plan.quantity == 20
    assert plan.critical_fractile == F(4, 5)
    # G(Q) = Co E[(Q-D)+] + Cu E[(D-Q)+] with equal1/3 masses:
    #   G(0)  = 1*0 + 4*(0+10+20)/3 = 40
    #   G(10) = 1*10/3 + 4*10/3     = 50/3
    #   G(20) = 1*(20+10+0)/3 + 4*0 = 10
    g0 = expected_newsvendor_cost(0, vals, probs, F(4), F(1))
    g10 = expected_newsvendor_cost(10, vals, probs, F(4), F(1))
    g20 = expected_newsvendor_cost(20, vals, probs, F(4), F(1))
    assert (g0, g10, g20) == (F(40), F(50, 3), F(10))
    assert plan.expected_cost == g20 == min(g0, g10, g20)


def test_hand_example_uniform():
    # Cu = Co -> ratio 1/2 -> median of U[0, 100] = 50
    plan = solve_newsvendor_uniform(0.0, 100.0, 5.0, 5.0)
    assert plan.quantity == 50.0
    # ratio 0.8: Q = 0 + 0.8 * 10 = 8
    plan2 = solve_newsvendor_uniform(0.0, 10.0, 4.0, 1.0)
    assert plan2.quantity == 8.0
    with pytest.raises(NewsvendorError):
        solve_newsvendor_uniform(5.0, 5.0, 1.0, 1.0)


def test_hand_example_normal_median():
    # symmetric costs -> Q* = mu exactly (bisection on a symmetric CDF)
    plan = solve_newsvendor_normal(100.0, 15.0, 3.0, 3.0)
    assert abs(plan.quantity - 100.0) < 1e-9


def test_normal_cdf_feed_back():
    rng = random.Random(7)
    for _ in range(20):
        mu = rng.uniform(-50, 50)
        sigma = rng.uniform(0.5, 25)
        cu = rng.uniform(0.5, 20)
        co = rng.uniform(0.5, 20)
        plan = solve_newsvendor_normal(mu, sigma, cu, co)
        ratio = cu / (cu + co)
        cdf = 0.5 * (1.0 + math.erf((plan.quantity - mu)
                                    / (sigma * math.sqrt(2.0))))
        assert abs(cdf - ratio) < 1e-9, (mu, sigma, cu, co, cdf, ratio)


def test_random_discrete_exact_brute_force():
    rng = random.Random(20261215)
    for trial in range(50):
        n = rng.randint(1, 8)
        vals = sorted(rng.sample(range(0, 100), n))
        # rational probabilities summing to 1, exactly
        raw = [rng.randint(1, 9) for _ in range(n)]
        s = sum(raw)
        probs = [F(r, s) for r in raw]
        cu = F(rng.randint(1, 9))
        co = F(rng.randint(1, 9))
        plan = solve_newsvendor_discrete(vals, probs, cu, co)
        # brute force over every support point, exact Fractions
        costs = [expected_newsvendor_cost(q, vals, probs, cu, co)
                 for q in vals]
        assert plan.expected_cost == min(costs), (trial, vals, probs, cu, co)
        # sandwich: F(Q*) >= ratio > F(Q*-)
        ratio = cu / (cu + co)
        Fq = sum(p for v, p in sorted(zip(vals, probs)) if v <= plan.quantity)
        Fleft = sum(p for v, p in sorted(zip(vals, probs))
                    if v < plan.quantity)
        assert Fq >= ratio
        assert Fleft < ratio


def test_random_discrete_float_close_to_brute():
    rng = random.Random(5)
    for trial in range(30):
        n = rng.randint(1, 10)
        vals = sorted(rng.sample(range(0, 50), n))
        raw = [rng.random() + 0.05 for _ in range(n)]
        s = sum(raw)
        probs = [r / s for r in raw]
        cu, co = rng.uniform(0.1, 10), rng.uniform(0.1, 10)
        plan = solve_newsvendor_discrete(vals, probs, cu, co)
        costs = [expected_newsvendor_cost(q, vals, probs, cu, co)
                 for q in vals]
        assert plan.expected_cost <= min(costs) + 1e-9


def test_uniform_grid_check():
    rng = random.Random(11)
    for _ in range(20):
        lo = rng.uniform(-20, 20)
        hi = lo + rng.uniform(0.5, 40)
        cu, co = rng.uniform(0.2, 15), rng.uniform(0.2, 15)
        plan = solve_newsvendor_uniform(lo, hi, cu, co)
        # inside [lo, hi]: E[(Q-D)+] = (Q-lo)^2 / (2(hi-lo)),
        #                  E[(D-Q)+] = (hi-Q)^2 / (2(hi-lo))
        for k in range(401):
            Q = lo + (hi - lo) * k / 400.0
            over = (Q - lo) ** 2 / (2 * (hi - lo))
            under = (hi - Q) ** 2 / (2 * (hi - lo))
            G = co * over + cu * under
            assert plan.expected_cost <= G + 1e-9


def test_bad_inputs_raise():
    with pytest.raises(NewsvendorError):
        solve_newsvendor_discrete([], [], 1, 1)
    with pytest.raises(NewsvendorError):
        solve_newsvendor_discrete([1], [-1], 1, 1)
    with pytest.raises(NewsvendorError):
        solve_newsvendor_discrete([1], [0], 1, 1)
    with pytest.raises(NewsvendorError):
        solve_newsvendor_normal(0, 0, 1, 1)
    with pytest.raises(NewsvendorError):
        expected_newsvendor_cost(1, [1, 2], [1], 1, 1)


@pytest.mark.parametrize("cu, co, direction", [(1e-20, 1.0, -1), (1.0, 1e-20, 1)])
def test_normal_tail_quantile_and_loss(cu, co, direction):
    # Invert the lower tail independently, reflecting for upper-tail orders.
    # Using 1 - p would round to 1 at this probability.
    z = direction * -NormalDist().inv_cdf(1e-20)
    plan = solve_newsvendor_normal(0.0, 1.0, cu, co)
    assert plan.quantity == pytest.approx(z, rel=0, abs=1e-12)
    # At the interior optimum the linear loss terms cancel by the
    # first-order condition, leaving (Cu + Co) * phi(z).
    cost = (cu + co) * math.exp(-z * z / 2) / math.sqrt(2 * math.pi)
    assert plan.expected_cost == pytest.approx(cost, rel=1e-12, abs=0)


def test_normal_equal_costs_with_overflowing_sum():
    plan = solve_newsvendor_normal(0.0, 1.0, 1e308, 1e308)
    assert plan.quantity == 0.0
    assert plan.critical_fractile == 0.5
    assert plan.expected_cost == pytest.approx(1e308 * math.sqrt(2 / math.pi))


def test_normal_small_sigma_solves_in_standard_coordinates():
    sigma = 1e-15
    plan = solve_newsvendor_normal(0.0, sigma, 1.0, 3.0)
    assert plan.quantity / sigma == pytest.approx(NormalDist().inv_cdf(0.25),
                                                   rel=0, abs=1e-12)


@pytest.mark.parametrize("cu, co, bound", [(0.0, 1.0, -12.0), (1.0, 0.0, 12.0),
                                           (1e-40, 1.0, -12.0), (1.0, 1e-40, 12.0)])
def test_normal_documents_and_honors_the_clip(cu, co, bound):
    plan = solve_newsvendor_normal(0.0, 1.0, cu, co)
    assert plan.quantity == bound
    # At the finite clip the Gaussian still has positive tail loss.
    assert plan.expected_cost > 0
