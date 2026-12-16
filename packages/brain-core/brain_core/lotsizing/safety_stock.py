"""Reorder point and safety stock for the stochastic (R, Q) policy.

Source: Hillier & Lieberman, Introduction to Operations Research,
sec. 19.5 - stochastic continuous-review models: the (R, Q) policy,
the service-level options for setting the reorder point, and
"reorder point = expected demand during lead time + safety stock".
The normal approximation used here is the standard textbook result,
cross-checked against multiple independent public sources during the
build (flagged per the repo's public-docs rule):

    sigma_LT = sqrt(L * sigma_D^2 + D^2 * sigma_L^2)
    SS       = z * sigma_LT,   z = Phi^-1(service level)
    ROP      = D * L + SS

The z is computed with the SAME exact-erf bisection as the normal
newsvendor (newsvendor.normal_quantile): the newsvendor critical
fractile Cu/(Cu+Co) is the cost-based service level of this policy,
so the two modules are the when-to-order and how-much-to-order halves
of one (Q, R) decision.

Oracles (tests/test_safety_stock.py):
- The published lecture example locked: D = 44.6/wk, sigma_D = 32.1,
  L = 2 wk fixed, SL = 0.97 -> SS = z * 32.1 * sqrt(2) ~ 85.3,
  ROP ~ 174.6 ("about 175" in the source).
- Phi(z) == service level (round-trip through normal_quantile).
- sigma_L = 0 reduces exactly to the classical sigma_D * sqrt(L)
  scaling (two calls agree to 1e-12).
- Monotone in service level and in each variability input; invalid
  inputs raise.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .newsvendor import normal_quantile


class SafetyStockError(ValueError):
    """Invalid inputs to the reorder-point computation."""


@dataclass(frozen=True)
class ReorderPolicy:
    """The two numbers of a continuous-review (R, Q) policy: R here,
    Q from solve_eoq (or the newsvendor)."""

    reorder_point: float      # R = D*L + SS
    safety_stock: float       # SS = z * sigma_LT
    lead_time_demand: float   # D * L (expected demand during lead time)
    sigma_lead_time: float    # sigma_LT
    z: float                  # Phi^-1(service level)


def reorder_point(mean_demand: float, sd_demand: float,
                  mean_lead: float, sd_lead: float,
                  service_level: float) -> ReorderPolicy:
    """Normal-approximation ROP for stochastic demand and lead time.

    mean_demand / sd_demand: per-period demand mean and std dev.
    mean_lead / sd_lead: lead-time mean and std dev (same period
    units; sd_lead = 0 for fixed lead time).
    service_level: probability of no stockout during lead time
    (0 < SL < 1), i.e. H&L sec. 19.5 service option (a).
    """
    if mean_demand < 0:
        raise SafetyStockError("mean_demand must be non-negative")
    if sd_demand < 0 or sd_lead < 0:
        raise SafetyStockError("standard deviations must be non-negative")
    if mean_lead <= 0:
        raise SafetyStockError("mean_lead must be positive")
    if not 0.0 < service_level < 1.0:
        raise SafetyStockError("service_level must lie in (0, 1)")
    sigma_lt = math.sqrt(mean_lead * sd_demand ** 2
                         + mean_demand ** 2 * sd_lead ** 2)
    z = normal_quantile(service_level)
    ss = z * sigma_lt
    ltd = mean_demand * mean_lead
    return ReorderPolicy(reorder_point=ltd + ss, safety_stock=ss,
                         lead_time_demand=ltd, sigma_lead_time=sigma_lt,
                         z=z)
