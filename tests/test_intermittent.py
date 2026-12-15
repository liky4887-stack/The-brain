"""Tests for intermittent-demand forecasting (Croston/SBA/TSB).

Oracles: hand-computed worked example, exact algebraic identities,
property checks (frozen state / geometric decay), and an inline
independent re-implementation of each recursion (brute force).
"""

import random

import pytest

from brain_core.forecast import (croston, croston_state, intermittent_stats,
                                 sba, tsb)
from brain_core.forecast.intermittent import (ADI_CUTOFF, CV2_CUTOFF)

# First nonzero 14 at t=3, then 9 at t=6 (gap 3), then 21 at t=10
# (gap 4) - the worked example used during the source cross-check.
WORKED = [0, 0, 14, 0, 0, 9, 0, 0, 0, 21]


def test_croston_worked_example_locked():
    """z = 14.25, p = 3.1, forecast = 14.25/3.1 at alpha = 0.1.

    Step 1 (t=3): z = 14, p = 3 (first demand, gap = t).
    Step 2 (t=6, gap 3): z = 14 + .1(9-14) = 13.5; p = 3 + .1(3-3) = 3.
    Step 3 (t=10, gap 4): z = 13.5 + .1(21-13.5) = 14.25;
                          p = 3 + .1(4-3) = 3.1.
    """
    mid = croston(WORKED[:6], 0.1)          # through the t=6 demand
    assert mid.z == pytest.approx(13.5, abs=1e-12)
    assert mid.p == pytest.approx(3.0, abs=1e-12)
    assert mid.forecast == pytest.approx(4.5, abs=1e-12)

    full = croston(WORKED, 0.1)
    assert full.z == pytest.approx(14.25, abs=1e-12)
    assert full.p == pytest.approx(3.1, abs=1e-12)
    assert full.forecast == pytest.approx(14.25 / 3.1, abs=1e-12)


def test_sba_is_exactly_bias_corrected_croston():
    """SBA == (1 - alpha/2) * Croston for every series (identity)."""
    rng = random.Random(7)
    for _ in range(10):
        series = [rng.choice([0, 0, 0, rng.randint(1, 40)])
                  for _ in range(30)]
        if not any(series):
            series[3] = 5
        alpha = rng.choice([0.05, 0.1, 0.2])
        assert sba(series, alpha).forecast == pytest.approx(
            (1 - alpha / 2) * croston(series, alpha).forecast, rel=1e-12)


def test_zeros_leave_croston_state_frozen():
    """Trailing zeros change neither z, p, nor the forecast."""
    base = croston_state(WORKED, 0.1)
    padded = croston_state(WORKED + [0] * 12, 0.1)
    assert (padded.z, padded.p, padded.forecast) == \
           (base.z, base.p, base.forecast)


def test_tsb_hand_locked_full_series():
    """Hand-run TSB on WORKED at alpha = 0.1.

    t3: d_hat=14, z_hat=0.1; t4: .09; t5: .081
    t6: d_hat=13.5, z_hat=.081+.1(.919)=.1729
    t7: .15561; t8: .140049; t9: .1260441
    t10: d_hat=14.25, z_hat=.1260441+.1(.8739559)=.21343969
    forecast = 14.25 * 0.21343969 = 3.04151558...
    """
    out = tsb(WORKED, 0.1)
    assert out.d_hat == pytest.approx(14.25, abs=1e-12)
    assert out.z_hat == pytest.approx(0.21343969, abs=1e-12)
    assert out.forecast == pytest.approx(14.25 * 0.21343969, abs=1e-12)


def test_tsb_geometric_decay_vs_croston_frozen():
    """On an all-zero tail TSB decays as d_hat*(1-alpha)^k exactly,
    while Croston's forecast is frozen - the obsolescence defect."""
    prefix = [7]
    tail = [0] * 6
    crost = croston(prefix + tail, 0.1)
    base = croston(prefix, 0.1)
    assert crost.forecast == base.forecast  # frozen

    for k in range(len(tail) + 1):
        out = tsb(prefix + [0] * k, 0.1)
        # init: d_hat = 7, z_hat = 0.1 at t=1; each zero multiplies
        # z_hat by (1 - alpha)
        assert out.z_hat == pytest.approx(0.1 * 0.9 ** k, abs=1e-12)
        assert out.forecast == pytest.approx(7 * 0.1 * 0.9 ** k, abs=1e-12)


def test_stats_locked_quadrants():
    """ADI = 2.5 and CV^2 = 8/75 on [5,0,0,7,0,3,0,0]; plus one
    series per classification quadrant with hand-checked thresholds."""
    stats = intermittent_stats([5, 0, 0, 7, 0, 3, 0, 0])
    assert stats.adi == pytest.approx(2.5, abs=1e-12)   # gaps 3, 2
    assert stats.cv2 == pytest.approx(8 / 75, abs=1e-12)  # var 8/3, mean 5
    assert stats.classification == "intermittent"

    assert intermittent_stats([5, 5, 5, 5, 5]).classification == "smooth"
    # consecutive demands (ADI = 1 < 1.32), sizes 1/10 alternating:
    # mean 4.6, population var 19.44, CV^2 = 19.44/21.16 = 0.9187
    erratic = intermittent_stats([1, 10, 1, 10, 1])
    assert erratic.adi < ADI_CUTOFF and erratic.cv2 >= CV2_CUTOFF
    assert erratic.classification == "erratic"
    # gaps 3,4 -> ADI 3.5 >= 1.32; sizes 1,20,40 -> CV^2 = 253.67/400
    lumpy = intermittent_stats([1, 0, 0, 20, 0, 0, 0, 40])
    assert lumpy.adi >= ADI_CUTOFF and lumpy.cv2 >= CV2_CUTOFF
    assert lumpy.classification == "lumpy"


def test_random_series_vs_inline_oracle():
    """Module recursion vs an independent inline re-implementation."""
    def inline_croston(series, alpha):
        z = p = 0.0
        last = 0
        seen = False
        for t, d in enumerate(series, 1):
            if d > 0:
                if not seen:
                    z, p, seen = float(d), float(t), True
                else:
                    z = z + alpha * (d - z)
                    p = p + alpha * ((t - last) - p)
                last = t
        return z / p

    def inline_tsb(series, alpha):
        d_hat = z_hat = 0.0
        seen = False
        for d in series:
            if d > 0:
                if not seen:
                    d_hat, seen = float(d), True
                else:
                    d_hat = d_hat + alpha * (d - d_hat)
                z_hat = z_hat + alpha * (1 - z_hat)
            elif seen:
                z_hat = z_hat + alpha * (0 - z_hat)
        return d_hat * z_hat

    rng = random.Random(20261215)
    for _ in range(20):
        series = [rng.choice([0, 0, 0, 0, rng.randint(1, 99)])
                  for _ in range(40)]
        if not any(series):
            series[0] = 10
        alpha = rng.choice([0.05, 0.1, 0.15, 0.2])
        assert croston(series, alpha).forecast == pytest.approx(
            inline_croston(series, alpha), abs=1e-12)
        assert tsb(series, alpha).forecast == pytest.approx(
            inline_tsb(series, alpha), abs=1e-12)


def test_tsb_initializes_at_first_nonzero():
    """Leading zeros: nothing to decay before the first demand; the
    first nonzero sets d_hat and starts z_hat at alpha."""
    out = tsb([0, 0, 3], 0.1)
    assert out.d_hat == 3.0
    assert out.z_hat == pytest.approx(0.1, abs=1e-12)
    assert out.forecast == pytest.approx(0.3, abs=1e-12)


def test_validation_errors():
    with pytest.raises(ValueError):
        croston([], 0.1)
    with pytest.raises(ValueError):
        croston([0, 0, 0], 0.1)          # no positive demand
    with pytest.raises(ValueError):
        croston([1, 2], 0.0)             # alpha out of range
    with pytest.raises(ValueError):
        croston([1, 2], 1.0)
    with pytest.raises(ValueError):
        tsb([-1, 2], 0.1)                # negative demand
    with pytest.raises(ValueError):
        intermittent_stats([0, 0, 0])    # no positive demand
