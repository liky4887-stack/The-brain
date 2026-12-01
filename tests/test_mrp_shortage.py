"""F7 (docs/COMPETITOR-COMPARISON.md section 18.4, gap F7): per-order
missing-materials explosion over a committed bucket plan. Read-only;
the module changes no solver input, so no bit-identical gate applies
(the solve path is untouched)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.records.models import Buffer
from brain_core.rolling.mrp_shortage import mrp_shortage
from tests.test_bom_precedence import (H0, cross_line_factory,
                                    dem)


def run(factory, qty, days=3, inv0=None):
    return mrp_shortage(factory, H0, days, qty, inv0=inv0)


def test_covered_order_has_no_shortage():
    # A needs 2 I per unit; plan makes 80 I on day 0, 40 A on day 1;
    # the committed I production consumes R, so raw R must be on hand
    f = cross_line_factory([dem("D1", "A", 2, 40)])
    f.buffers.append(Buffer(item="R", location="P", onhand=240.0))
    rep = run(f, {("I", 0, "L1"): 80.0, ("A", 1, "L2"): 40.0})
    assert rep.orders == ["D1"]
    assert rep.rows == []


def test_missing_intermediate_and_raw_explode():
    # no I planned: A 40 -> I 80 missing (intermediate), and the net
    # 80 I explode into 240 R missing (raw purchase)
    f = cross_line_factory([dem("D1", "A", 2, 40)])
    rep = run(f, {("A", 1, "L2"): 40.0})
    by_item = {r.item: r for r in rep.rows}
    assert by_item["I"].missing == 80.0
    assert by_item["I"].kind == "intermediate"
    assert by_item["I"].minutes == 80.0   # 1 min per unit recorded
    assert by_item["R"].missing == 240.0
    assert by_item["R"].kind == "raw"
    assert by_item["R"].minutes is None
    assert all(r.order == "D1" for r in rep.rows)


def test_stock_nets_a_level_and_stops_the_explosion():
    # 80 I on hand: the I need is covered by stock, so no R is needed
    f = cross_line_factory([dem("D1", "A", 2, 40)])
    f.buffers.append(Buffer(item="I", location="P", onhand=80.0))
    rep = run(f, {("A", 1, "L2"): 40.0})   # inv0 from buffers
    assert rep.rows == []
    # explicit inv0 wins over buffers
    rep2 = run(f, {("A", 1, "L2"): 40.0}, inv0={})
    assert {r.item for r in rep2.rows} == {"I", "R"}


def test_partial_stock_splits_available_and_missing():
    f = cross_line_factory([dem("D1", "A", 2, 40)])
    rep = run(f, {("A", 1, "L2"): 40.0}, inv0={"I": 30.0})
    row = {r.item: r for r in rep.rows}["I"]
    assert row.required == 80.0 and row.available == 30.0
    assert row.missing == 50.0
    # only the net 50 I explode into R
    assert {r.item: r for r in rep.rows}["R"].missing == 150.0


def test_earlier_order_nets_first():
    # two orders, stock for one: D1 (earlier due) nets the stock,
    # D2 reports the full miss - no unit promised twice
    f = cross_line_factory([dem("D2", "A", 2, 40),
                            dem("D1", "A", 1, 40)])
    rep = run(f, {("A", 0, "L2"): 40.0, ("A", 1, "L2"): 40.0},
              inv0={"I": 80.0})
    assert rep.orders == ["D1", "D2"]
    d2 = [r for r in rep.rows if r.order == "D2" and r.item == "I"]
    assert d2 and d2[0].missing == 80.0
    assert not [r for r in rep.rows if r.order == "D1"
                and r.item == "I"]


def test_need_day_is_the_consuming_due_day():
    # dem(..., 2, ...) is due at the midnight ending day index 1
    f = cross_line_factory([dem("D1", "A", 2, 40)])
    rep = run(f, {})
    days = {(r.item, r.need_day) for r in rep.rows}
    assert ("A", 1) in days and ("I", 1) in days and ("R", 1) in days


def test_demand_outside_window_reported_not_exploded():
    f = cross_line_factory([dem("D1", "A", 9, 40)])
    rep = run(f, {}, days=3)
    assert len(rep.rows) == 1
    r = rep.rows[0]
    assert r.item == "A" and r.need_day == 8 and r.missing == 40.0
    assert r.kind == "product" and r.minutes is None


def test_limits_and_structure_carried():
    f = cross_line_factory([dem("D1", "A", 2, 40)])
    rep = run(f, {})
    assert rep.cycles == [] and rep.multi_output == []
    assert any("committed consumption" in lim for lim in rep.limits)
