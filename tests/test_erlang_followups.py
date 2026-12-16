"""Follow-up regressions for the external PR #10 staffing module
(independent-review findings, 2026-12-16):

1. erlang_c returned NaN for high but finite offered loads (direct
   a^k/k! terms overflow), leaving staffing_level unable to answer.
   Fixed by a log-space fallback that triggers ONLY when the direct
   computation goes non-finite - so every finite result the original
   code produced is preserved bit-for-bit (locked below).
2. Independent oracle at high load: the exact Fraction path
   (arbitrary precision) recomputed at the same (a, c).
"""
import math
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.staffing.erlang import (StaffingError, _erlang_c_logspace,
                                        erlang_c, staffing_level)


# ---------- bit-for-bit preservation of ordinary outputs ----------
# Values captured from the original implementation on 44e0ddb.

@pytest.mark.parametrize("a,c,want", [
    (2.0, 3, 0.4444444444444444),
    (9.5, 12, 0.3502218417740033),
    (0.5, 1, 0.5),
    (100.0, 110, 0.23700750028505277),
    (700.0, 750, 0.037926942972943495),
])
def test_ordinary_outputs_bit_identical(a, c, want):
    got = erlang_c(a, c)
    assert got == want and isinstance(got, float)


# ---------- high-load fix ----------

def test_high_load_is_finite_and_matches_exact_path():
    a, c = 1000.0, 1050
    got = erlang_c(a, c)
    assert math.isfinite(got) and 0.0 < got < 1.0
    exact = erlang_c(Fraction(1000), 1050)   # arbitrary-precision oracle
    assert got == pytest.approx(float(exact), rel=1e-9)


def test_very_high_load_beyond_e_to_the_a_overflow():
    # e^1000 overflows float64; the answer must still exist
    got = erlang_c(2000.0, 2100)
    assert math.isfinite(got) and 0.0 < got < 1.0
    exact = erlang_c(Fraction(2000), 2100)
    assert got == pytest.approx(float(exact), rel=1e-9)


def test_staffing_level_answers_at_high_load():
    c = staffing_level(1000.0, 0.5)
    assert isinstance(c, int) and 1000 < c < 2000
    assert erlang_c(1000.0, c) <= 0.5          # meets the target
    assert erlang_c(1000.0, c - 1) > 0.5       # and is the smallest


def test_fallback_agrees_with_direct_path_in_overlap_region():
    # both computations are valid here; they must agree
    for a, c in [(100.0, 110), (300.0, 330), (700.0, 750)]:
        direct = erlang_c(a, c)                # direct path (finite)
        assert direct == pytest.approx(_erlang_c_logspace(a, c), rel=1e-12)


def test_monotonic_in_servers_at_high_load():
    ps = [erlang_c(1000.0, c) for c in range(1020, 1060)]
    assert all(math.isfinite(p) for p in ps)
    assert all(x > y for x, y in zip(ps, ps[1:]))


def test_edges_and_invalid_unchanged():
    assert erlang_c(0.0, 1) == 0.0
    assert erlang_c(1000.0, 500) == 1.0        # a >= c, high load
    assert erlang_c(1000.0, 1000) == 1.0       # boundary a == c
    with pytest.raises(StaffingError):
        erlang_c(float("nan"), 3)
    with pytest.raises(StaffingError):
        erlang_c(float("inf"), 3)
    with pytest.raises(StaffingError):
        erlang_c(2.0, 0)
