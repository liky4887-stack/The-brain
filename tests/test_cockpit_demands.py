"""F4 (docs/COMPETITOR-COMPARISON.md section 18.4): per-demand lateness
cause in the shipped plan payload (plan_to_dict "demands")."""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.cockpit.api import demand_reports, plan_to_dict
from brain_core.records.models import Demand
from brain_core.rolling import solve_window
from tests.test_cockpit_api import H0, tiny_factory

CAP = 480.0
EFF = CAP * 0.85  # default changeover allowance 0.15


def _solve(f, days):
    plan = solve_window(f, H0, days, CAP, bucket_time_s=10, seq_time_s=5)
    assert plan.problems == []
    return plan


def test_on_time_demand_reported():
    f = tiny_factory(qty=100.0)
    plan = _solve(f, 1)
    reps = demand_reports(f, plan, CAP)
    assert len(reps) == 1
    r = reps[0]
    assert r["demand"] == "D1" and r["reason"] == "on_time"
    assert r["late_days"] == 0 and r["covered_day"] == 0


def test_late_with_lines_full():
    # 600 due day 0, effective capacity 408/day: covered day 1, and
    # day 0 ran at the effective limit.
    f = tiny_factory(qty=600.0)
    plan = _solve(f, 2)
    (r,) = demand_reports(f, plan, CAP)
    assert r["reason"] == "eligible_lines_full"
    assert r["late_days"] == 1 and r["covered_day"] == 1


def test_two_skus_one_line_one_goes_late():
    # A and B both due day 0, 300 each on one line (effective 408/day):
    # the optimizer fills day 0, so exactly one demand is late with the
    # measured fact that its eligible lines were full. (The
    # capacity_free_before_due wording is unit-tested in test_why_late;
    # an optimizing solver rarely leaves free minutes before a late
    # demand.)
    f = tiny_factory(qty=300.0)
    f.demands.append(Demand(name="D2", item="B", location="P",
                            due=H0 + timedelta(days=1), quantity=300.0))
    plan = _solve(f, 2)
    reps = {r["demand"]: r for r in demand_reports(f, plan, CAP)}
    assert reps.keys() == {"D1", "D2"}
    reasons = sorted(r["reason"] for r in reps.values())
    assert reasons == ["eligible_lines_full", "on_time"]
    late = [r for r in reps.values() if r["reason"] != "on_time"][0]
    assert late["late_days"] >= 1


def test_not_produced_in_window():
    f = tiny_factory(qty=1000.0)
    plan = _solve(f, 1)
    (r,) = demand_reports(f, plan, CAP)
    assert r["reason"] == "not_produced_in_window"
    assert r["covered_day"] is None and r["late_days"] is None


def test_payload_carries_every_demand():
    f = tiny_factory(qty=100.0)
    f.demands.append(Demand(name="D2", item="B", location="P",
                            due=H0 + timedelta(days=2), quantity=50.0))
    plan = _solve(f, 2)
    payload = plan_to_dict(f, plan, CAP)
    names = sorted(d["demand"] for d in payload["demands"])
    assert names == ["D1", "D2"]
    for d in payload["demands"]:
        assert set(d) == {"demand", "item", "due_day", "quantity",
                          "covered_day", "late_days", "reason", "detail"}


def test_read_only_mutation_guard():
    f = tiny_factory(qty=100.0)
    plan = _solve(f, 1)
    before = [(a.sku, a.day, a.line, a.qty) for a in plan.assignments]
    n_demands = len(f.demands)
    plan_to_dict(f, plan, CAP)
    after = [(a.sku, a.day, a.line, a.qty) for a in plan.assignments]
    assert before == after and len(f.demands) == n_demands
