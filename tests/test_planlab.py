"""Plan lab: independent replay, explanation, scenario runner (SYNTHETIC data)."""
from dataclasses import replace

import pytest

from brain_core.planlab import (ScenarioSpec, crosscheck, explain_structured,
                                render_markdown, replay_plan, run_scenarios)
from brain_core.rolling.two_level import solve_window, validate_window_plan
from brain_core.synthetic import FnbParams, generate_fnb_factory

CAP = 1440.0


@pytest.fixture(scope="module")
def solved():
    p = generate_fnb_factory(FnbParams(seed=3, n_lines=2, n_skus=12, days=3, active_fraction=0.9,
                                       utilization=0.85, n_raw_materials=4,
                                       families=("DAIRY", "BAKERY")))
    hs = p.params.horizon_start
    plan = solve_window(p.factory, hs, 3, CAP, 0.15, 10.0, 3.0, seq_num_workers=1)
    return p, hs, plan


def test_replay_matches_validator_on_a_real_plan(solved):
    p, _, plan = solved
    probs, kp = validate_window_plan(p.factory, plan, CAP)
    rep = replay_plan(p.factory, plan, CAP)
    xc = crosscheck(rep, kp, probs)
    assert rep["findings"] == [] and probs == []
    assert xc["kpis_all_match"] and xc["problem_verdict_agrees"]
    assert all(r["match"] is True for r in xc["kpi_rows"])


def _with(plan, assignments):
    return replace(plan, assignments=assignments, problems=[]) if hasattr(plan, "__dataclass_fields__") else plan


def test_replay_and_validator_both_flag_over_capacity(solved):
    p, _, plan = solved
    bad = [replace(a, qty=a.qty * 3) for a in plan.assignments]
    pl = _with(plan, bad)
    probs, kp = validate_window_plan(p.factory, pl, CAP)
    rep = replay_plan(p.factory, pl, CAP)
    assert probs and rep["findings"]
    assert any("over capacity" in f for f in rep["findings"])
    assert crosscheck(rep, kp, probs)["problem_verdict_agrees"]


def test_replay_flags_unknown_sku_ineligible_line_and_wrong_changeover(solved):
    p, _, plan = solved
    a0 = plan.assignments[0]
    rep = replay_plan(p.factory, _with(plan, [replace(a0, sku="NOPE")]), CAP)
    assert any("unknown SKU" in f for f in rep["findings"])
    rep = replay_plan(p.factory, _with(plan, [replace(a0, line="LINE-99")]), CAP)
    assert any("not eligible" in f for f in rep["findings"])
    by_ld = {}
    for a in plan.assignments:
        by_ld.setdefault((a.line, a.day), []).append(a)
    multi = next(v for v in by_ld.values() if len(v) > 1)
    multi = sorted(multi, key=lambda a: a.seq_pos)
    tampered = [multi[0], replace(multi[1], chg_from_prev_min=multi[1].chg_from_prev_min + 99)]
    rep = replay_plan(p.factory, _with(plan, tampered), CAP)
    assert any("recorded changeover" in f for f in rep["findings"])


def test_empty_plan_lists_every_order_as_not_covered(solved):
    p, _, plan = solved
    rep = replay_plan(p.factory, _with(plan, []), CAP)
    assert rep["late_orders"] and all(o["status"] == "not covered in window" for o in rep["late_orders"])
    assert rep["kpis"]["backlog_units_end"] > 0


def test_binding_constraints_found_when_capacity_equals_peak_use(solved):
    p, _, plan = solved
    rep = replay_plan(p.factory, plan, CAP)
    use = {}
    for t in rep["timeline"]:
        use[(t["line"], t["day"])] = max(use.get((t["line"], t["day"]), 0), t["end_min"])
    peak = max(use.values())
    ex = explain_structured(p.factory, plan, peak)
    got = {(b["line"], b["day"]) for b in ex["binding_line_days"]}
    assert got == {k for k, v in use.items() if v >= peak - 0.05} and got
    assert "full" in ex["statements"][0]
    assert "not solver output" in ex["basis"]
    assert ex["not_covered"]


def test_no_binding_statement_when_capacity_is_loose(solved):
    p, _, plan = solved
    ex = explain_structured(p.factory, plan, CAP * 10)
    assert ex["binding_line_days"] == []
    assert "not what limits" in ex["statements"][0]


def test_runner_validates_specs(solved):
    p, hs, _ = solved
    with pytest.raises(ValueError):
        run_scenarios(p.factory, hs, 3, CAP, [ScenarioSpec("a"), ScenarioSpec("a")])
    with pytest.raises(ValueError):
        ScenarioSpec("x", {"bogus": 1.0}).objective_weights()
    with pytest.raises(ValueError):
        run_scenarios(p.factory, hs, 3, CAP, [])


@pytest.fixture(scope="module")
def report(solved):
    p, hs, _ = solved
    specs = [ScenarioSpec("base"), ScenarioSpec("setup x4", {"setup": 200.0}),
             ScenarioSpec("cap-10%", {}, CAP * 0.9)]
    kw = dict(bucket_time_s=10.0, seq_time_s=3.0, seed=3, code_sha="testsha", seq_num_workers=1)
    return (run_scenarios(p.factory, hs, 3, CAP, specs, **kw),
            run_scenarios(p.factory, hs, 3, CAP, specs, **kw))


def test_runner_report_carries_class_and_flags_different_capacity(report):
    r, _ = report
    c = r["class"]
    for k in ("data", "seed", "bucket_time_limit_s", "sequencing_time_limit_s", "machine",
              "concurrency", "code_sha", "seq_num_workers", "kpi_scale"):
        assert k in c
    assert c["data"] == "SYNTHETIC" and c["code_sha"] == "testsha"
    flags = {s["name"]: s["input"]["like_for_like_with_base"] for s in r["scenarios"]}
    assert flags == {"base": True, "setup x4": True, "cap-10%": False}
    for s in r["scenarios"]:
        assert s["replay"]["crosscheck"]["kpis_all_match"]
        assert s["solver"]["gap_from_returned_plan"] == "not computed"


def test_runner_report_is_reproducible_in_repro_mode(report):
    a, b = report
    assert a["content_hash"] == b["content_hash"]
    assert [s["plan_hash"] for s in a["scenarios"]] == [s["plan_hash"] for s in b["scenarios"]]


def test_markdown_never_claims_proof_and_shows_limit_status_verbatim(report):
    r, _ = report
    md = render_markdown(r)
    assert "Reported MIP gap" not in md
    assert "not computed" in md and "what-if (different capacity)" in md
    fake = {"class": r["class"], "scenarios": [dict(r["scenarios"][0])]}
    fake["scenarios"][0] = {**fake["scenarios"][0],
                            "solver": {**fake["scenarios"][0]["solver"],
                                       "bucket_status": "Time limit reached. (HiGHS Status 13: Time limit reached)",
                                       "status_consistency": "not-checked"}}
    md2 = render_markdown(fake)
    assert "Time limit reached" in md2 and "proven optimal" not in md2.lower()
    assert "not proven within the limit" in md2


# ---- explanation layer, extended (feat/explain) ----

def test_most_loaded_is_sorted_and_binding_flag_is_measured(solved):
    from brain_core.planlab import most_loaded
    p, _, plan = solved
    rows = most_loaded(p.factory, plan, CAP, top_n=3)
    loads = [r["load_pct"] for r in rows]
    assert loads == sorted(loads, reverse=True) and len(rows) <= 3
    peak = rows[0]["used_min"]
    tight = most_loaded(p.factory, plan, peak, top_n=3)
    assert tight[0]["binding"] is True


def test_late_causes_distinguish_capacity_from_other_reasons(solved):
    from brain_core.planlab import late_causes
    p, _, plan = solved
    # no production at all: every order late, capacity was NOT the limit (all line-days empty)
    empty = replace(plan, assignments=[], problems=[])
    rows = late_causes(p.factory, empty, CAP)
    assert rows and all(r["capacity_was_the_limit"] is False for r in rows)
    # drop one SKU's lots from the real plan: its orders become late; the flag must equal "no slack found"
    victim = plan.assignments[0].sku
    cut = replace(plan, assignments=[x for x in plan.assignments if x.sku != victim], problems=[])
    rows2 = late_causes(p.factory, cut, 1.0)
    assert rows2 and all(r["capacity_was_the_limit"] == (not r["line_days_with_slack_before_due"]) for r in rows2)
    rows3 = late_causes(p.factory, cut, CAP * 10)
    assert all(r["capacity_was_the_limit"] is False for r in rows3)


def test_explain_full_labels_alternatives_and_never_claims_proof(solved):
    from brain_core.planlab import explain_full
    p, hs, plan = solved
    e = explain_full(p.factory, hs, 3, CAP, plan, bucket_time_s=10.0, seq_time_s=3.0, seed=3)
    assert e["solver_as_returned"]["bucket_status"]
    assert "not proven optimal" in e["best_measured_like_for_like"]["meaning"]
    for a in e["alternatives"]:
        assert set(a["inputs"]) >= {"weights", "cap_min", "chg_allowance", "like_for_like_with_base"}
        assert ("DIFFERENT INPUT" in a["label"]) == (not a["inputs"]["like_for_like_with_base"])
    assert any("DIFFERENT INPUT" in a["label"] for a in e["alternatives"])
    assert e["class"]["data"] == "SYNTHETIC"
