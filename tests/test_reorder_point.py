"""Tests for the (R, Q) reorder point / safety stock module.

Oracles: the published lecture example locked (D=44.6, sigma=32.1,
L=2, SL=0.97 -> SS ~ 85.3, ROP ~ 175), the Phi/quantile round trip,
exact reduction to sigma_D*sqrt(L) at sigma_L = 0, and monotonicity.
"""

import math

import pytest

from brain_core.lotsizing import (SafetyStockError,
                                  critical_fractile, normal_cdf,
                                  normal_quantile, reorder_point)


def test_published_lecture_example_locked():
    """D = 44.6/wk, sigma_D = 32.1, L = 2 wk fixed, SL = 0.97.

    sigma_LT = 32.1 * sqrt(2) = 45.3963; z = Phi^-1(0.97) = 1.8808
    (the source uses z = 1.88); SS = 85.38 (source: 85.3);
    ROP = 89.2 + 85.38 = 174.58 (source: "about 175").
    """
    pol = reorder_point(44.6, 32.1, 2.0, 0.0, 0.97)
    assert pol.lead_time_demand == pytest.approx(89.2, abs=1e-12)
    assert pol.sigma_lead_time == pytest.approx(32.1 * math.sqrt(2),
                                                abs=1e-12)
    assert pol.z == pytest.approx(1.8808, abs=1e-3)
    assert pol.safety_stock == pytest.approx(85.3, abs=0.1)
    assert pol.reorder_point == pytest.approx(174.6, abs=0.1)


def test_quantile_cdf_round_trip():
    for p in (0.5, 0.9, 0.97, 0.99, 0.999):
        z = normal_quantile(p)
        assert normal_cdf(z) == pytest.approx(p, abs=1e-10)
    assert normal_quantile(0.5) == pytest.approx(0.0, abs=1e-10)


def test_deterministic_lead_time_sqrt_scaling():
    """sigma_L = 0 must give exactly sigma_D * sqrt(L)."""
    pol = reorder_point(50.0, 4.0, 3.0, 0.0, 0.95)
    assert pol.sigma_lead_time == pytest.approx(4.0 * math.sqrt(3.0),
                                                abs=1e-12)
    # mean lead-time demand + z*sigma: the classical textbook ROP
    expected = 50.0 * 3.0 + pol.z * 4.0 * math.sqrt(3.0)
    assert pol.reorder_point == pytest.approx(expected, abs=1e-12)


def test_zero_variability_collapses_to_deterministic():
    pol = reorder_point(30.0, 0.0, 2.0, 0.0, 0.99)
    assert pol.safety_stock == 0.0
    assert pol.reorder_point == pytest.approx(60.0, abs=1e-12)


def test_monotone_in_service_level_and_variability():
    base = reorder_point(50.0, 4.0, 3.0, 1.0, 0.90)
    higher_sl = reorder_point(50.0, 4.0, 3.0, 1.0, 0.99)
    assert higher_sl.reorder_point > base.reorder_point
    assert higher_sl.safety_stock > base.safety_stock

    more_demand_var = reorder_point(50.0, 8.0, 3.0, 1.0, 0.95)
    assert more_demand_var.reorder_point > reorder_point(
        50.0, 4.0, 3.0, 1.0, 0.95).reorder_point

    more_lt_var = reorder_point(50.0, 4.0, 3.0, 2.0, 0.95)
    assert more_lt_var.reorder_point > reorder_point(
        50.0, 4.0, 3.0, 1.0, 0.95).reorder_point


def test_newsvendor_fractile_is_the_service_level_link():
    """The cost-based service level Cu/(Cu+Co) of the newsvendor is
    the SL that plugs into z = Phi^-1(SL) - the two modules agree."""
    ratio = critical_fractile(5, 1)              # 5/6
    z = normal_quantile(float(ratio))
    assert normal_cdf(z) == pytest.approx(float(ratio), abs=1e-10)
    pol = reorder_point(50.0, 4.0, 3.0, 0.0, float(ratio))
    assert pol.z == pytest.approx(z, abs=1e-12)


def test_validation_errors():
    with pytest.raises(SafetyStockError):
        reorder_point(50.0, 4.0, 3.0, 1.0, 0.0)    # SL not in (0,1)
    with pytest.raises(SafetyStockError):
        reorder_point(50.0, 4.0, 3.0, 1.0, 1.0)
    with pytest.raises(SafetyStockError):
        reorder_point(50.0, -1.0, 3.0, 1.0, 0.95)  # negative sd
    with pytest.raises(SafetyStockError):
        reorder_point(-5.0, 4.0, 3.0, 1.0, 0.95)   # negative mean
    with pytest.raises(SafetyStockError):
        reorder_point(50.0, 4.0, 0.0, 1.0, 0.95)   # lead time <= 0
    with pytest.raises(ValueError):          # plain ValueError by design
        normal_quantile(0.0)
    with pytest.raises(ValueError):
        normal_quantile(1.0)
