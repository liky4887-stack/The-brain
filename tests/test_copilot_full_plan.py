"""Regression: lateness answers must read the FULL rolling plan.

Found by the SYNTHETIC end-to-end test (docs/SYNTHETIC-E2E.md): the copilot read window 0 only and said
"COLA-330 is not late" while the whole rolling result had that SKU short at its day-9 due date.
Fixed here: the copilot takes the whole rolling result, and refuses lateness questions when given one
window that does not cover all demand dates.
NOT fixed (known limit, pinned by an xfail test): explain_late tests each order alone against the SKU's
total production, so a SKU with several orders can look on time.
Invented numbers; no real data."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

import pytest

from brain_core.copilot import answer
from brain_core.explain import explain_late
from brain_core.records.models import (Demand, Factory, Item, Location, Operation,
                                       OperationMaterial, OperationResource, Resource)
from brain_core.rolling.two_level import LotAssignment, RollingResult, WindowPlan

H0 = datetime(2026, 11, 30)
CAP = 100.0


def _world():
    return Factory(
        locations=[Location(name="P")], items=[Item(name="A")],
        resources=[Resource(name="L1", location="P")],
        operations=[Operation(name="make-A", item="A", location="P",
                              duration_per=timedelta(minutes=1),
                              materials=[OperationMaterial(item="A", quantity=1)],
                              loads=[OperationResource(resource="L1", setup="sA")])],
        demands=[Demand(name="D1", item="A", due=H0 + timedelta(days=3), quantity=100.0),   # due day 2
                 Demand(name="D2", item="A", due=H0 + timedelta(days=6), quantity=100.0)])  # due day 5


def _rolling():
    """Two 3-day windows. Frozen production: 100 on day 0, 50 on day 4.
    By D2's due day 5 only 150 of the 200 due were made: D2 is 50 short."""
    f = _world()
    lots = [LotAssignment("L1", 0, "A", 100.0, 0, 0.0), LotAssignment("L1", 4, "A", 50.0, 0, 0.0)]
    w0 = WindowPlan(H0, 3, [lots[0]], None, "test")                   # sees days 0..2 only
    w1 = WindowPlan(H0 + timedelta(days=3), 3, [lots[1]], None, "test")
    return f, RollingResult(H0, 6, lots, [w0, w1], [], {})


def _single_order_rolling():
    """One order of A (due day 5, 100 units); only 50 made by then: 50 short. A per-order test is
    enough here, so this does not depend on how several orders of one SKU are counted."""
    f = _world()
    f.demands = [Demand(name="D2", item="A", due=H0 + timedelta(days=6), quantity=100.0)]
    lots = [LotAssignment("L1", 4, "A", 50.0, 0, 0.0)]
    w0 = WindowPlan(H0, 3, [], None, "test")
    w1 = WindowPlan(H0 + timedelta(days=3), 3, lots, None, "test")
    return f, RollingResult(H0, 6, lots, [w0, w1], [], {})


def test_copilot_reads_full_rolling_result():
    f, res = _single_order_rolling()
    a = answer("why is A late?", f, res, CAP)
    assert a.evidence["late"] is True and "50 late" in a.text, a
    b = answer("how much of A is late?", f, res, CAP)
    assert b.evidence["late_units"] == 50.0, b


@pytest.mark.xfail(strict=True, reason="KNOWN LIMIT: explain_late tests each order alone against the SKU's "
                   "total production, so a SKU with several orders can look on time. A cumulative (FIFO) fix "
                   "was merged and then reverted (bit-identity of the solution was not shown in 2 of 8 "
                   "comparisons). This test documents the wrong answer; it will fail strictly when fixed.")
def test_explain_late_multi_order_sku_known_limit():
    f, res = _rolling()
    full = WindowPlan(H0, 6, res.assignments, None, "frozen")
    lines = explain_late(f, full, CAP)
    assert len(lines) == 1 and "50 late" in lines[0], lines


def test_copilot_refuses_lateness_from_a_partial_window():
    f, res = _rolling()
    a = answer("why is A late?", f, res.windows[0], CAP)
    assert a.evidence.get("scope_refused") and a.evidence["demands_beyond_plan"] == 1, a
    assert "not late" not in a.text
    b = answer("how much of A is late?", f, res.windows[0], CAP)
    assert b.evidence.get("scope_refused"), b
