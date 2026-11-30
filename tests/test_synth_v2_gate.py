"""SYNTHETIC v2 gate: a real objective/KPI/status error must still fail; assignment-digest difference is
information only on tied/time-limit cases and a hard failure elsewhere."""
import copy
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from benchmarks.synth_v2_gate import compare  # noqa: E402

OPT = "Optimization terminated successfully. (HiGHS Status 7: Optimal)"
FEAS = "Time limit reached. (HiGHS Status 13: Time limit reached)"


def digest(status=OPT, obj="1530.6", gap="0.0", sha="aaa", kpi=None, bq="b1", seq="ok"):
    return {"bucket_qty_sha256_per_window": [bq], "windows": [[status, obj, gap, seq]], "kpis": kpi or {"backlog_units_end": "100.0", "setups": "7"},
            "assignments_sha256": sha}


def test_identical_passes():
    assert compare("x", digest(), digest())["ok"]


def test_tied_label_assignment_difference_is_info_only():
    r = compare("base-u80-s11-w7", digest(sha="a"), digest(sha="b"))
    assert r["ok"] and r["info"] and not r["hard_failures"]


def test_tied_label_objective_error_still_fails():
    assert not compare("base-u80-s11-w7", digest(), digest(obj="1531.6", sha="b"))["ok"]


def test_tied_label_gap_or_status_error_still_fails():
    assert not compare("base-u80-s11-w7", digest(), digest(gap="0.01"))["ok"]
    assert not compare("base-u80-s11-w7", digest(), digest(status=FEAS))["ok"]


def test_tied_label_kpi_error_still_fails():
    k = {"backlog_units_end": "101.0", "setups": "7"}
    assert not compare("base-u80-s11-w7", digest(), digest(kpi=k))["ok"]
    k2 = {"backlog_units_end": "100.00000000001", "setups": "7"}
    assert compare("base-u80-s11-w7", digest(), digest(kpi=k2))["ok"]  # last-digit float noise (1e-9 rule)


def test_other_label_assignment_difference_fails():
    r = compare("tight-u100-s11-w14", digest(sha="a"), digest(sha="b"))
    assert not r["ok"] and r["hard_failures"]


def test_highs_time_limit_window_gets_no_exception():
    """HiGHS FEASIBLE (time limit) is NOT in the information-only class: assignment change fails."""
    r = compare("base-u80-s12-w14", digest(status=FEAS, sha="a"), digest(status=FEAS, sha="b"))
    assert not r["ok"] and r["hard_failures"] and not r["tied_class"]


def test_tied_label_with_changed_highs_output_fails():
    r = compare("base-u80-s11-w7", digest(sha="a", bq="b1"), digest(sha="b", bq="b2"))
    assert not r["ok"] and any("HiGHS" in h for h in r["hard_failures"])


def test_tied_label_without_bucket_digest_is_not_excepted():
    a, b = digest(sha="a"), digest(sha="b")
    del a["bucket_qty_sha256_per_window"], b["bucket_qty_sha256_per_window"]
    assert not compare("base-u80-s11-w7", a, b)["ok"]


def test_cpsat_time_limit_window_assignment_info_only_but_objective_hard():
    a, b = digest(sha="a", seq="sequencing problems"), digest(sha="b", seq="sequencing problems")
    assert compare("other-label", a, b)["ok"]
    b2 = copy.deepcopy(b)
    b2["windows"][0][1] = "9999"
    assert not compare("other-label", a, b2)["ok"]
