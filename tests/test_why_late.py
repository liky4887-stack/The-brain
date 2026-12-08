"""G3: per-demand pegging and why-late (read-only analysis)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.cockpit.api import demand_reports
from brain_core.rolling import solve_buckets
from brain_core.rolling.two_level import WindowPlan
from brain_core.rolling.why_late import why_late
from tests.test_priority_maxlateness import CAP, CHG, H0, dem, factory


def rep(f, qty, days=3):
    return {r.demand: r for r in why_late(f, H0, days, qty, CAP, CHG)}


def test_on_time_demand():
    f = factory([dem("D1", "A", 1, 50)], skus=("A",))
    r = rep(f, {("A", 0, "L1"): 50.0})["D1"]
    assert r.reason == "on_time" and r.late_days == 0 and r.covered_day == 0


def test_capacity_binding_is_reported():
    # two 80-unit demands due end of day 0 (day index 0), cap 100/day
    f = factory([dem("D1", "A", 1, 80), dem("D2", "A", 1, 80)], skus=("A",))
    r = solve_buckets(f, H0, 3, CAP, CHG)
    out = rep(f, r.qty)
    late = [x for x in out.values() if x.reason != "on_time"]
    assert len(late) == 1
    assert late[0].reason == "eligible_lines_full"
    assert late[0].late_days == late[0].covered_day - late[0].due_day >= 1


def test_free_capacity_but_late_is_not_called_capacity():
    f = factory([dem("D1", "A", 1, 50)], skus=("A",))
    r = rep(f, {("A", 2, "L1"): 50.0})["D1"]
    assert r.reason == "capacity_free_before_due" and r.late_days == 2


def test_not_produced():
    f = factory([dem("D1", "A", 1, 50)], skus=("A",))
    r = rep(f, {("A", 0, "L1"): 20.0})["D1"]
    assert r.reason == "not_produced_in_window"
    assert r.late_days is None and r.covered_day is None


def test_fifo_split_between_demands_of_one_sku():
    f = factory([dem("D1", "A", 1, 30), dem("D2", "A", 2, 30)], skus=("A",))
    out = rep(f, {("A", 0, "L1"): 30.0, ("A", 2, "L1"): 30.0})
    assert out["D1"].reason == "on_time"
    # D2 is due on day index 1 and is covered on day 2: one day late
    assert out["D2"].covered_day == 2 and out["D2"].late_days == 1


def test_cockpit_demand_reports_use_opening_stock():
    f = factory([dem("D1", "A", 1, 50)], skus=("A",))
    plan = WindowPlan(horizon_start=H0, days=3, assignments=[],
                      bucket=None, seq_status="ok")
    reps = {r["demand"]: r for r in demand_reports(f, plan, CAP, CHG)}
    assert reps["D1"]["reason"] == "not_produced_in_window"
    covered = {r["demand"]: r for r in
               demand_reports(f, plan, CAP, CHG, inv0={"A": 50.0})}
    assert covered["D1"]["reason"] == "on_time"
    assert covered["D1"]["covered_day"] == 0
