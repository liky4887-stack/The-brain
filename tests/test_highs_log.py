import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "packages", "brain-core"))
from brain_core.solvers import highs_log  # noqa: E402
from brain_core.solvers.highs_mip import MIP, solve_mip  # noqa: E402

LOG = """Src  Proc. InQueue |  Leaves   Expl. | BestBound       BestSol              Gap |   Cuts   InLp Confl. | LpIters     Time

         0       0         0   0.00%   0               inf                  inf        0      0      0         0     0.0s
 S       0       0         0   0.00%   1667.493438     3467.532697      51.91%        0      0      0         0     0.5s
      6968       0         0   0.00%   2036.960417     2429.360389       16.15%      161      0      0    223887    19.4s
     12.3k    1.2k      9k   0.51%   2036.960417     2429.360389       16.15%      735    104    987    253599   600.0s
this line mentions 50% and ends with s
"""


def test_parse_reads_printed_values_only():
    r = highs_log.parse(LOG)
    t = r["trajectory"]
    assert len(t) == 4 and t[0]["best_sol"] == float("inf")
    assert t[1]["best_bound"] == 1667.493438 and t[1]["gap_pct"] == 51.91
    assert t[3]["t"] == 600.0 and t[3]["best_sol"] == 2429.360389


def test_at_is_none_before_first_line_and_last_line_at_or_before():
    t = highs_log.parse(LOG)["trajectory"]
    assert highs_log.at(t, -1) is None
    assert highs_log.at(t, 20)["t"] == 19.4
    assert highs_log.at(t, 600)["t"] == 600.0


def test_disp_changes_nothing_in_the_result(capfd):
    # min -x-y s.t. x+2y<=4.5, x,y int
    mip = MIP(name="t", c=np.array([-1.0, -1.0]), A=np.array([[1.0, 2.0]]),
              sense=("L",), rhs=np.array([4.5]), lb=np.zeros(2),
              ub=np.array([10.0, 10.0]), integrality=np.ones(2))
    a = solve_mip(mip, time_limit_s=10)
    b = solve_mip(mip, time_limit_s=10, disp=True)
    assert a["objective"] == b["objective"] == -4.0
    assert a["dual_bound"] == b["dual_bound"]
