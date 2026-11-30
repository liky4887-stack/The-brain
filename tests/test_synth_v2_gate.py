"""SYNTHETIC v2 gate guard tests: HiGHS stays a bit gate; assignment difference is information only only when the
solver trace attributes it to CP-SAT (OPTIMAL equal objective = tied, or FEASIBLE = time limit)."""
import copy
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from benchmarks.synth_v2_gate import compare  # noqa: E402

OPT = "Optimization terminated successfully. (HiGHS Status 7: Optimal)"
FEAS = "Time limit reached. (HiGHS Status 13: Time limit reached)"


def cp(status="OPTIMAL", obj="120.0"):
    return {"solver": "CP-SAT", "caller": "solve_day_exact:871", "status": status, "objective": obj}


def digest(status=OPT, obj="1530.6", gap="0.0", sha="aaa", kpi=None, bq="b1", seq="ok", trace=True, cps=None):
    d = {"bucket_qty_sha256_per_window": [bq], "windows": [[status, obj, gap, seq]],
         "kpis": kpi or {"backlog_units_end": "100.0", "setups": "7"}, "assignments_sha256": sha}
    if trace:
        d["solver_trace"] = [{"solver": "HiGHS(scipy.milp)", "status": 0}] + (cps if cps is not None else [cp(), cp()])
    return d


def test_identical_passes():
    assert compare("x", digest(), digest())["ok"]


def test_tied_cpsat_assignment_difference_is_info_only():
    r = compare("any-label", digest(sha="a"), digest(sha="b"))
    assert r["ok"] and r["info"] and r["cpsat_class"] == "tied"


def test_cpsat_optimal_objective_change_fails():
    r = compare("x", digest(sha="a"), digest(sha="b", cps=[cp(), cp(obj="121.0")]))
    assert not r["ok"]


def test_cpsat_time_limit_feasible_difference_is_info_only():
    a = digest(sha="a", cps=[cp("FEASIBLE", "130.0")])
    b = digest(sha="b", cps=[cp("FEASIBLE", "131.0")])
    r = compare("x", a, b)
    assert r["ok"] and r["cpsat_class"] == "time-limit"


def test_cpsat_status_change_fails():
    assert not compare("x", digest(sha="a"), digest(sha="b", cps=[cp(), cp("FEASIBLE")]))["ok"]


def test_no_trace_means_no_exception():
    assert not compare("base-u80-s11-w7", digest(sha="a", trace=False), digest(sha="b", trace=False))["ok"]


def test_highs_gap_difference_fails_even_if_assignments_equal():
    assert not compare("x", digest(status=FEAS, gap="0.00058"), digest(status=FEAS, gap="0.00056"))["ok"]


def test_highs_objective_status_kpi_errors_fail():
    assert not compare("x", digest(), digest(obj="1531.6"))["ok"]
    assert not compare("x", digest(), digest(status=FEAS))["ok"]
    k = {"backlog_units_end": "101.0", "setups": "7"}
    assert not compare("x", digest(), digest(kpi=k))["ok"]
    assert compare("x", digest(), digest(kpi={"backlog_units_end": "100.00000000001", "setups": "7"}))["ok"]


def test_highs_bucket_output_change_fails_even_with_tied_cpsat():
    r = compare("x", digest(sha="a", bq="b1"), digest(sha="b", bq="b2"))
    assert not r["ok"] and any("HiGHS" in h for h in r["hard_failures"])


def test_highs_time_limit_window_assignment_change_without_cpsat_attribution_fails():
    a, b = digest(status=FEAS, sha="a", trace=False), digest(status=FEAS, sha="b", trace=False)
    assert not compare("x", a, b)["ok"]


def test_cpsat_call_count_mismatch_fails():
    assert not compare("x", digest(sha="a"), digest(sha="b", cps=[cp()]))["ok"]


def test_input_digests_not_mutated():
    a = digest(sha="a")
    c = copy.deepcopy(a)
    compare("x", a, digest(sha="b"))
    assert a == c
