"""F2 (docs/COMPETITOR-COMPARISON.md section 18.4): ATP/CTP order
promising, read-only over a solved bucket plan."""
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.rolling import solve_buckets
from brain_core.rolling.atp_ctp import promise

from tests.test_priority_maxlateness import CAP, CHG, H0, dem, factory


def _plan(demands, days=3, inv0=None):
    f = factory(demands, skus=("A",))
    r = solve_buckets(f, H0, days, CAP, CHG, inv0=inv0)
    # "no-demand" is a valid plan too: inventory covers everything.
    assert r.status.startswith("Optimization terminated") or r.status == "no-demand"
    return f, r


def test_atp_from_leftover_stock():
    # 50 on hand, only 10 due day 0: 40 left over for a new order
    f, r = _plan([dem("D1", "A", 1, 10)], inv0={"A": 50})
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 30,
                H0 + timedelta(days=3), inv0={"A": 50})
    assert p.status == "atp" and p.atp >= 30 and p.shortfall == 0.0
    assert p.promise_day is not None and p.promise_day <= p.due_day


def test_atp_zero_when_plan_fully_committed():
    f, r = _plan([dem("D1", "A", 1, 80)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 10,
                H0 + timedelta(days=3))
    assert p.atp == 0.0 and p.shortfall == 10.0 and p.status != "atp"


def test_ctp_on_time_from_free_capacity():
    # 80 due day 0: 20 free minutes day 0, 100 free on days 1-2.
    # 150 more due day 2 -> coverable by the due day (220 free).
    f, r = _plan([dem("D1", "A", 1, 80)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 150,
                H0 + timedelta(days=3))
    assert p.status == "ctp" and p.promise_day == p.due_day


def test_ctp_later_promise_day():
    # day 0 fully loaded (100 of 100); 150 due day 0 can only be
    # covered once days 1-2 free capacity accumulates (200 by day 2).
    f, r = _plan([dem("D1", "A", 1, 100)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 150,
                H0 + timedelta(days=1))
    assert p.status == "ctp" and p.promise_day is not None
    assert p.promise_day > p.due_day


def test_cannot_promise_beyond_window_capacity():
    f, r = _plan([dem("D1", "A", 1, 80)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 10000,
                H0 + timedelta(days=3))
    assert p.status == "cannot_promise" and p.promise_day is None
    assert p.shortfall == 10000.0


def test_backlog_counts_as_committed():
    # 350 due day 0 with 300 window capacity: 50 owed, nothing left.
    f, r = _plan([dem("D1", "A", 1, 350)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 10,
                H0 + timedelta(days=3))
    assert p.atp == 0.0 and p.status == "cannot_promise"


def test_unknown_item_cannot_promise():
    f, r = _plan([dem("D1", "A", 1, 10)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "ZZ", 5,
                H0 + timedelta(days=3))
    assert p.status == "cannot_promise" and "no operation" in p.detail


def test_due_outside_window_cannot_promise():
    f, r = _plan([dem("D1", "A", 1, 10)])
    p = promise(f, H0, 3, r.qty, CAP, CHG, "A", 5,
                H0 + timedelta(days=30))
    assert p.status == "cannot_promise" and "outside" in p.detail


def test_read_only_mutation_guard():
    f, r = _plan([dem("D1", "A", 1, 80)])
    before_qty = dict(r.qty)
    before_demands = len(f.demands)
    promise(f, H0, 3, r.qty, CAP, CHG, "A", 10, H0 + timedelta(days=3))
    assert r.qty == before_qty and len(f.demands) == before_demands
