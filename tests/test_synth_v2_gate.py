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


# ---- separate gate: base-u80-s12-w14 HiGHS time-limit windows (best incumbent observed within limits) ----
S12 = "base-u80-s12-w14"
K = {"assignments": "139", "setups": "55", "changeover_minutes": "285.0", "production_minutes": "80638.68573666667",
     "energy_proxy": "80638.68573666667", "proxy_cost": "484746.8226357203", "early_unit_days": "853942.19",
     "backlog_unit_days": "481.14288044445", "backlog_units_end": "0.0"}


def tl(obj="484746.8226", gap="0.000604", dual="484453.75", kpi=None, sha="a", bq="q1", status=FEAS):
    d = digest(status=status, obj=obj, gap=gap, sha=sha, bq=bq, kpi=dict(K, **(kpi or {})))
    d["solver_trace"][0] = {"solver": "HiGHS(scipy.milp)", "status": 1, "dual_bound": dual}
    return d


def test_s12_identical_and_different_incumbent_within_bounds_pass_info_only():
    assert compare(S12, tl(), tl())["ok"]
    r = compare(S12, tl(), tl(obj="484748.2787", gap="0.000607", sha="b", bq="q2", kpi={"proxy_cost": "484748.2786", "early_unit_days": "855398.23"}))
    assert r["ok"] and r["info"] and r["gate"] == "time-limit-bounds"


def test_s12_status_must_stay_time_limit():
    assert not compare(S12, tl(), tl(status=OPT))["ok"]
    assert not compare(S12, tl(status=OPT), tl(status=OPT))["ok"]


def test_s12_objective_bound():
    assert compare(S12, tl(), tl(obj=str(484746.8226 * (1 + 1.9e-5))))["ok"]
    assert not compare(S12, tl(), tl(obj=str(484746.8226 * (1 + 2.1e-5))))["ok"]


def test_s12_gap_bound():
    assert compare(S12, tl(), tl(gap="0.0007"))["ok"]
    assert not compare(S12, tl(), tl(gap="0.00071"))["ok"]


def test_s12_dual_bound():
    assert compare(S12, tl(), tl(dual=str(484453.75 * (1 + 4.9e-5))))["ok"]
    assert not compare(S12, tl(), tl(dual=str(484453.75 * (1 + 5.1e-5))))["ok"]
    assert not compare(S12, digest(status=FEAS, obj="484746.8226", gap="0.000604", kpi=K, trace=False), tl())["ok"]


def test_s12_kpi_exact_fields():
    for k in ("assignments", "setups", "changeover_minutes", "production_minutes", "energy_proxy"):
        bad = str(float(K[k]) + 1.0)
        assert not compare(S12, tl(), tl(kpi={k: bad}))["ok"], k


def test_s12_kpi_relative_fields():
    assert compare(S12, tl(), tl(kpi={"proxy_cost": str(484746.8226357203 * (1 + 1.9e-5))}))["ok"]
    assert not compare(S12, tl(), tl(kpi={"proxy_cost": str(484746.8226357203 * (1 + 2.1e-5))}))["ok"]
    assert compare(S12, tl(), tl(kpi={"early_unit_days": str(853942.19 * (1 + 2.9e-3))}))["ok"]
    assert not compare(S12, tl(), tl(kpi={"early_unit_days": str(853942.19 * (1 + 3.1e-3))}))["ok"]


def test_s12_backlog_keeps_1e9_rule():
    assert compare(S12, tl(), tl(kpi={"backlog_units_end": "9.3e-11", "backlog_unit_days": "481.14288044536"}))["ok"]
    assert not compare(S12, tl(), tl(kpi={"backlog_units_end": "1e-6"}))["ok"]


def test_onhand_stays_on_full_gate():
    a = tl()
    b = tl(obj="484746.9", sha="b", bq="q2")
    assert compare("onhandprobe-u80-s11-w14", a, b)["ok"] is False
