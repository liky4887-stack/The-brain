"""F3 stage 3b (docs/COMPETITOR-COMPARISON.md section 18.4): opt-in
minute-level intermediate-before-parent precedence in the day CP-SAT.
Default off must leave the day model bit-identical; when active, lots
carry measured start minutes and the validator checks the order."""
import hashlib
import math
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.records.models import (Factory, Item, Location,
                                       Operation, OperationMaterial,
                                       OperationResource, Resource,
                                       SetupMatrix, SetupRule)
from brain_core.rolling import solve_window
from brain_core.rolling.two_level import (LotAssignment, WindowPlan,
                                          _build_day_model, _sku_data,
                                          chunk_lots, validate_window_plan)
from tests.test_bom_explosion import CHG, H0, dem

CAP2 = 200.0


def cross_line_factory(demands):
    """I runs only on L1, A runs only on L2: same-day order can only
    be enforced across lines."""
    ops = [
        Operation(name="MAKE-A", item="A", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="A", quantity=1),
                             OperationMaterial(item="I", quantity=-2)],
                  loads=[OperationResource(resource="L2", setup="SA")]),
        Operation(name="MAKE-I", item="I", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="I", quantity=1),
                             OperationMaterial(item="R", quantity=-3)],
                  loads=[OperationResource(resource="L1", setup="SI")]),
    ]
    return Factory(
        locations=[Location(name="P")],
        items=[Item(name="A"), Item(name="I"), Item(name="R")],
        setup_matrices=[SetupMatrix(name="CHG", rules=[
            SetupRule(from_setup=a, to_setup=b,
                      duration=timedelta(0))
            for a in ("SA", "SI") for b in ("SA", "SI")])],
        resources=[Resource(name="L1", location="P", setup_matrix="CHG"),
                   Resource(name="L2", location="P", setup_matrix="CHG")],
        operations=ops, demands=demands)


def _day_digest(f, chunks, **kw):
    sku = _sku_data(f)
    prod = {n: math.ceil(q / sku[n.split("#")[0]][0] - 1e-9)
            for n, q in chunks}
    state = {n: sku[n.split("#")[0]][2] for n, q in chunks}
    built, problems = _build_day_model(f, chunks, 0, CAP2, sku, prod,
                                       state, None, None, frozenset(),
                                       None, **kw)
    assert not problems
    return hashlib.sha256(
        built["m"].proto.SerializeToString(deterministic=True)
    ).hexdigest()


def test_default_day_model_bit_identical():
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    sku = _sku_data(f)
    chunks = chunk_lots(sku, {("A", 0): 40.0, ("I", 0): 80.0}, CAP2)[0]
    assert _day_digest(f, chunks) == _day_digest(f, chunks,
                                                 link_bom=False)


def test_precedence_changes_model_when_active():
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    sku = _sku_data(f)
    chunks = chunk_lots(sku, {("A", 0): 40.0, ("I", 0): 80.0}, CAP2)[0]
    assert _day_digest(f, chunks) != _day_digest(
        f, chunks, link_bom=True, bom_timing={"I": 80.0})


def test_window_enforces_cross_line_order():
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    plan = solve_window(f, H0, 2, CAP2, CHG, bucket_time_s=10,
                        seq_time_s=5, link_bom=True)
    assert not plan.problems, plan.problems
    day0 = [a for a in plan.assignments if a.day == 0]
    assert day0 and all(a.start_min >= 0 for a in day0)
    i_lots = [a for a in day0 if a.sku == "I"]
    a_lots = [a for a in day0 if a.sku == "A"]
    assert i_lots and a_lots
    # partial flow: A needs 80 units of I (40 x 2); at 1 min/unit the
    # 80th unit of the I lot exists at minute 80, so A may start at 80
    # even though the (overproduced) I lot ends later
    assert all(a.start_min >= 80 - 1e-9 for a in a_lots)
    assert not any("bom" in p for p in plan.problems)


def test_window_unlinked_has_no_start_times():
    # link_bom off: no intermediate planning, no start minutes, no
    # BOM findings - the pre-stage-3 behavior, unchanged.
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    plan = solve_window(f, H0, 2, CAP2, CHG, bucket_time_s=10,
                        seq_time_s=5)
    assert all(a.start_min == -1.0 for a in plan.assignments)
    assert all(a.sku != "I" for a in plan.assignments)
    assert not any("bom" in p for p in plan.problems)


def test_linked_without_same_day_need_stays_untimed():
    # I fully produced on day 0, A consumes it on day 1: day 1 has no
    # same-day need, so its lots carry no start minutes and no day-1
    # precedence vars are added (measured via the validator staying
    # clean and the timed day-0 lots).
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    plan = solve_window(f, H0, 2, CAP2, CHG, bucket_time_s=10,
                        seq_time_s=5, link_bom=True)
    by_day = {}
    for a in plan.assignments:
        by_day.setdefault(a.day, []).append(a)
    timed_days = {d for d, lots in by_day.items()
                  if all(a.start_min >= 0 for a in lots)}
    untimed_days = {d for d, lots in by_day.items()
                    if all(a.start_min == -1.0 for a in lots)}
    assert timed_days | untimed_days == set(by_day)  # never mixed
    assert not any("bom" in p for p in plan.problems)


def test_measured_violation_reported_on_timed_plan():
    # Timed plan where A starts at minute 10 but its 80 units of I
    # only finish at minute 80: the validator must measure it.
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    plan = WindowPlan(H0, 2, [
        LotAssignment("L1", 0, "I", 80.0, 0, 0.0, 0.0),
        LotAssignment("L2", 0, "A", 40.0, 0, 0.0, 10.0),
    ], None, "ok", problems=[])
    problems, _ = validate_window_plan(f, plan, CAP2, link_bom=True)
    assert any("bom timing" in p and "measured violation" in p
               for p in problems)


def test_timed_plan_with_order_ok_is_clean():
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    plan = WindowPlan(H0, 2, [
        LotAssignment("L1", 0, "I", 80.0, 0, 0.0, 0.0),
        LotAssignment("L2", 0, "A", 40.0, 0, 0.0, 80.0),
    ], None, "ok", problems=[])
    problems, _ = validate_window_plan(f, plan, CAP2, link_bom=True)
    assert not any("bom timing" in p for p in problems)


def test_stock_covered_consumption_needs_no_order():
    # Opening stock covers day-0 consumption of I: A may start at 0.
    f = cross_line_factory([dem("D1", "A", 1, 40)])
    plan = WindowPlan(H0, 2, [
        LotAssignment("L1", 0, "I", 10.0, 0, 0.0, 0.0),
        LotAssignment("L2", 0, "A", 40.0, 0, 0.0, 0.0),
    ], None, "ok", problems=[])
    problems, _ = validate_window_plan(f, plan, CAP2, inv0={"I": 80},
                                       link_bom=True)
    assert not any("bom timing" in p for p in problems)
