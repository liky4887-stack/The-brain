"""F3 stage 3a (docs/COMPETITOR-COMPARISON.md section 18.4): rolling
window pass-through of link_bom and measured BOM timing findings in the
independent validator."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.rolling import solve_window
from brain_core.rolling.two_level import (LotAssignment, WindowPlan,
                                          validate_window_plan)
from tests.test_bom_explosion import CAP, CHG, H0, dem, two_level_factory


def _plan_with(assignments):
    f = two_level_factory([dem("D1", "A", 1, 80)])
    return f, WindowPlan(H0, 2, assignments, None, "ok", problems=[])


def test_window_default_has_no_intermediate():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    plan = solve_window(f, H0, 2, CAP, CHG, bucket_time_s=10,
                        seq_time_s=5)
    assert all(a.sku != "I" for a in plan.assignments)
    assert not any("bom" in p for p in plan.problems)


def test_window_linked_plans_intermediate():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    plan = solve_window(f, H0, 2, CAP, CHG, bucket_time_s=10,
                        seq_time_s=5, link_bom=True)
    assert plan.bucket is not None and plan.bucket.objective is not None
    assert any(a.sku == "I" for a in plan.assignments)
    # capacity accounting stays valid under the exact validator
    assert not any("min > " in p for p in plan.problems)


def test_timing_finding_on_same_line_inversion():
    # A before its intermediate I on the same line-day, no stock.
    f, plan = _plan_with([
        LotAssignment("L1", 0, "A", 40.0, 0, 0.0),
        LotAssignment("L1", 0, "I", 80.0, 1, 0.0),
        LotAssignment("L1", 1, "A", 40.0, 0, 0.0),
        LotAssignment("L1", 1, "I", 80.0, 1, 0.0),
    ])
    problems, _ = validate_window_plan(f, plan, CAP, link_bom=True)
    assert any("bom timing" in p and "before its intermediate" in p
               for p in problems)


def test_timing_clean_when_intermediate_first():
    f, plan = _plan_with([
        LotAssignment("L1", 0, "I", 160.0, 0, 0.0),
        LotAssignment("L1", 1, "A", 80.0, 0, 0.0),
    ])
    problems, _ = validate_window_plan(f, plan, CAP, link_bom=True)
    assert not any("bom" in p for p in problems)


def test_prior_day_stock_needs_no_same_day_order():
    # I produced day 0, A consumes it day 1: order inside day 1 free.
    f, plan = _plan_with([
        LotAssignment("L1", 0, "I", 160.0, 0, 0.0),
        LotAssignment("L1", 1, "A", 80.0, 0, 0.0),
        LotAssignment("L1", 1, "I", 10.0, 1, 0.0),  # unrelated extra
    ])
    problems, _ = validate_window_plan(f, plan, CAP, link_bom=True)
    assert not any("bom" in p for p in problems)


def test_balance_violation_reported_when_linked():
    # 80 units of A need 160 of I; only 80 produced, no stock.
    f, plan = _plan_with([
        LotAssignment("L1", 0, "I", 80.0, 0, 0.0),
        LotAssignment("L1", 0, "A", 80.0, 1, 0.0),
    ])
    problems, _ = validate_window_plan(f, plan, CAP, link_bom=True)
    assert any("bom balance violated" in p for p in problems)


def test_unlinked_validator_ignores_bom():
    # Same inverted plan with link_bom off: no BOM findings at all.
    f, plan = _plan_with([
        LotAssignment("L1", 0, "A", 80.0, 0, 0.0),
        LotAssignment("L1", 0, "I", 80.0, 1, 0.0),
    ])
    problems, _ = validate_window_plan(f, plan, CAP)
    assert not any("bom" in p for p in problems)
