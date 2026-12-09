"""Regression: decomposed rolling windows past the first must not raise
false "day outside window" invariants.

solve_decomposed re-validates the merged plan on the full factory. Before
the fix it called validate_window_plan without day0/inv0, so any rolling
window with start_day > 0 saw its absolute-day assignments flagged as
outside [0, window_days). Found in a clean-room suite run (2026-12-08):
the benchmark capstone test carried 21 false invariant problems.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.decompose import solve_decomposed
from brain_core.rolling import solve_rolling
from brain_core.synthetic import FnbParams, generate_fnb_factory


def _decomposed_window(factory, ws, window_days, cap_min, chg_allowance,
                       bucket_time_s, seq_time_s, **kw):
    return solve_decomposed(factory, ws, window_days, cap_min,
                            chg_allowance=chg_allowance,
                            bucket_time_s=bucket_time_s,
                            seq_time_s=seq_time_s, **kw).plan


def test_decomposed_rolling_second_window_has_no_false_invariants():
    p = generate_fnb_factory(FnbParams(
        seed=0, n_lines=3, n_skus=40, days=8,
        active_fraction=0.9, utilization=0.5, n_raw_materials=5,
        families=("DAIRY", "BAKERY", "SAUCE")))
    res = solve_rolling(p.factory, p.params.horizon_start,
                        window_days=4, freeze_days=2, n_windows=2,
                        cap_min=p.day_capacity_minutes,
                        bucket_time_s=20, seq_time_s=10,
                        window_solver=_decomposed_window)
    assert res.problems == [], res.problems[:5]
    # the case only bites when window 1 actually produces beyond
    # window_days: guard the test against going trivially empty
    assert any(a.day >= 4 for a in res.windows[1].assignments), (
        "window 1 produced nothing past day 3; test cannot see the bug")
