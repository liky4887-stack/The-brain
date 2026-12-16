"""Intermittent-demand forecasting: Croston, SBA, TSB + the ADI/CV2 screen.

Slow-moving F&B SKUs (the warehouse's own case) produce series of
zeros punctuated by occasional orders; smoothing the raw series is
known to be biased, so the classical methods smooth demand SIZE and
demand INTERVAL separately.

Sources (formulas cross-checked against multiple independent public
sources during the build, see docs/BOOKS.md):
- J.D. Croston, "Forecasting and stock control for intermittent
  demands", Operational Research Quarterly 23(3), 1972: exponential
  smoothing of the nonzero size z and the interval p; the forecast is
  z/p; zero periods update neither state.
- A.E. Syntetos & J.E. Boylan, "The accuracy of intermittent demand
  estimates", International Journal of Forecasting 21(2), 2005: the
  SBA bias correction, forecast = (1 - alpha/2) * z/p.
- D. Teunter, A. Syntetos & J. Babai, "Intermittent demand: Linking
  forecasting to inventory obsolescence", EJOR 211(3), 2011: TSB
  smooths the probability of demand in EVERY period, so an all-zero
  tail decays the forecast toward zero instead of freezing it.
- Classification cut-offs (Syntetos-Boylan-Croston): ADI < 1.32 and
  CV^2 < 0.49 separate smooth / intermittent / erratic / lumpy.

Oracles (tests/test_intermittent.py):
- A hand-computed Croston worked example (alpha = 0.1) locked step
  by step: z = 14, p = 3 -> 4.6667; then z = 13.5, p = 3 -> 4.5;
  then z = 14.25, p = 3.1 -> 4.5968.
- SBA == (1 - alpha/2) * croston exactly (identity).
- Zero periods leave the Croston state unchanged (property); the TSB
  forecast on an all-zero tail of k periods equals
  d_hat * z0 * (1-alpha)^k exactly (hand-computable), where z0 is the
  occurrence estimate z_hat at the start of the tail; for a single
  initial nonzero before the tail, z0 == alpha (the alpha
  initialization), giving d_hat * alpha * (1-alpha)^k. On the same
  tail Croston's forecast is frozen (the obsolescence defect TSB
  fixes).
- ADI = 2.5 and CV^2 = 8/75 hand-locked on [5, 0, 0, 7, 0, 3, 0, 0]
  (population CV), plus the four-quadrant classification.
- Random intermittent series: the module's recursion vs an inline
  independent re-implementation in the test (brute-force oracle).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence, Union

Number = Union[int, float]

ADI_CUTOFF = 1.32   # Syntetos-Boylan-Croston: below this, frequent
CV2_CUTOFF = 0.49   # Syntetos-Boylan-Croston: below this, stable


@dataclass(frozen=True)
class IntermittentStats:
    """Average inter-demand interval, squared CV of nonzero sizes,
    and the four-quadrant class name."""

    adi: float
    cv2: float
    classification: str


@dataclass(frozen=True)
class CrostonResult:
    """Forecast z/p plus the smoothed states (kept for inspection)."""

    forecast: float
    z: float
    p: float


@dataclass(frozen=True)
class TsbResult:
    """Forecast d_hat * z_hat plus the smoothed states."""

    forecast: float
    d_hat: float
    z_hat: float


def _check_series(series: Sequence[Number]) -> List[float]:
    if not series:
        raise ValueError("series must be non-empty")
    values = [float(d) for d in series]
    if any(d < 0 for d in values):
        raise ValueError("demands must be non-negative")
    return values


def _check_alpha(alpha: float) -> None:
    if not 0.0 < alpha < 1.0:
        raise ValueError("alpha must lie in (0, 1)")


def intermittent_stats(series: Sequence[Number]) -> IntermittentStats:
    """ADI = mean gap between nonzero demands; CV^2 = (population
    standard deviation / mean)^2 over the nonzero sizes."""
    values = _check_series(series)
    positions = [t for t, d in enumerate(values, start=1) if d > 0]
    if not positions:
        raise ValueError("series contains no positive demand")
    sizes = [values[t - 1] for t in positions]
    gaps = [b - a for a, b in zip(positions, positions[1:])]
    adi = (sum(gaps) / len(gaps)) if gaps else float(positions[0])
    mean = sum(sizes) / len(sizes)
    var = sum((d - mean) ** 2 for d in sizes) / len(sizes)
    cv2 = (var / (mean ** 2)) if mean > 0 else float("inf")
    if adi < ADI_CUTOFF and cv2 < CV2_CUTOFF:
        name = "smooth"
    elif adi >= ADI_CUTOFF and cv2 < CV2_CUTOFF:
        name = "intermittent"
    elif adi < ADI_CUTOFF and cv2 >= CV2_CUTOFF:
        name = "erratic"
    else:
        name = "lumpy"
    return IntermittentStats(adi=adi, cv2=cv2, classification=name)


def croston_state(series: Sequence[Number], alpha: float) -> CrostonResult:
    """Croston's recursion: on a nonzero d at period t with observed
    gap g since the previous nonzero, z += alpha*(d - z) and
    p += alpha*(g - p); zeros change nothing. Forecast = z / p."""
    _check_alpha(alpha)
    values = _check_series(series)
    z: float = 0.0
    p: float = 0.0
    last_pos = 0
    seen = False
    for t, d in enumerate(values, start=1):
        if d > 0:
            gap = t - last_pos
            if not seen:
                z, p, seen = d, float(gap), True
            else:
                z += alpha * (d - z)
                p += alpha * (gap - p)
            last_pos = t
    if not seen:
        raise ValueError("series contains no positive demand")
    if p <= 0:
        raise ValueError("non-positive smoothed interval")
    return CrostonResult(forecast=z / p, z=z, p=p)


def croston(series: Sequence[Number], alpha: float = 0.1) -> CrostonResult:
    """Croston (1972) forecast."""
    return croston_state(series, alpha)


def sba(series: Sequence[Number], alpha: float = 0.1) -> CrostonResult:
    """Syntetos-Boylan approximation: (1 - alpha/2) * croston."""
    base = croston_state(series, alpha)
    corrected = (1.0 - alpha / 2.0) * base.forecast
    return CrostonResult(forecast=corrected, z=base.z, p=base.p)


def tsb(series: Sequence[Number], alpha: float = 0.1) -> TsbResult:
    """Teunter-Syntetos-Babai: d_hat smoothed on nonzero periods only,
    z_hat (probability of demand this period) updated EVERY period;
    forecast = d_hat * z_hat, so an all-zero tail decays geometrically.
    States initialize at zero: the first nonzero demand sets d_hat to
    that demand and smooths z_hat from 0 toward 1 at rate alpha (so
    z_hat == alpha after the first demand, not 1); before the first
    nonzero period there is nothing to decay from."""
    _check_alpha(alpha)
    values = _check_series(series)
    d_hat = 0.0
    z_hat = 0.0
    seen = False
    for d in values:
        if d > 0:
            if not seen:
                d_hat = d
                seen = True
            else:
                d_hat += alpha * (d - d_hat)
            z_hat += alpha * (1.0 - z_hat)
        else:
            if seen:
                z_hat += alpha * (0.0 - z_hat)
            # before the first nonzero there is nothing to decay from
    if not seen:
        raise ValueError("series contains no positive demand")
    return TsbResult(forecast=d_hat * z_hat, d_hat=d_hat, z_hat=z_hat)
