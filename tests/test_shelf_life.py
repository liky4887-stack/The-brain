"""F1 (docs/COMPETITOR-COMPARISON.md section 18.4): shelf-life analysis.
Read-only; hand-built plans, no solver involved."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.rolling.shelf_life import shelf_life
from tests.test_priority_maxlateness import CHG, H0, dem, factory  # noqa: F401


def test_within_shelf_no_expiry():
    # dem day 10 is due at the end of day index 9 (due_day convention)
    f = factory([dem("D1", "A", 10, 100)], skus=("A",))
    qty = {("A", 8, "L1"): 100.0}
    (r,) = shelf_life(f, H0, 11, qty, {"A": 5})
    assert r.expired_units == 0 and r.max_age_days == 1
    assert r.first_expiry_day is None


def test_early_production_expires():
    f = factory([dem("D1", "A", 10, 100)], skus=("A",))
    qty = {("A", 0, "L1"): 100.0}
    (r,) = shelf_life(f, H0, 11, qty, {"A": 5})
    # age 5 is still allowed on day 5; expires at the end of day 5
    assert r.expired_units == 100.0 and r.first_expiry_day == 5
    assert r.max_age_days == 5


def test_consumed_at_shelf_age_allowed():
    f = factory([dem("D1", "A", 6, 100)], skus=("A",))  # due end of day index 5
    qty = {("A", 0, "L1"): 100.0}
    (r,) = shelf_life(f, H0, 11, qty, {"A": 5})
    assert r.expired_units == 0 and r.max_age_days == 5


def test_initial_stock_expires_before_late_demand():
    # 50 initial units (age 0 at start, documented), shelf 2, demand due
    # end of day index 3: the stock expires at the end of day 2
    f = factory([dem("D1", "A", 4, 50)], skus=("A",))
    (r,) = shelf_life(f, H0, 11, {}, {"A": 2}, inv0={"A": 50.0})
    assert r.expired_units == 50.0 and r.first_expiry_day == 2
    assert r.max_age_days == 2


def test_fifo_order_oldest_first():
    f = factory([dem("D1", "A", 3, 60), dem("D2", "A", 5, 40)], skus=("A",))  # due end of day indexes 2 and 4
    qty = {("A", 0, "L1"): 60.0, ("A", 3, "L1"): 40.0}
    (r,) = shelf_life(f, H0, 11, qty, {"A": 10})
    # second demand is covered by the day-3 lot (age 1), the day-0 lot went first
    assert r.max_age_days == 2 and r.expired_units == 0


def test_sku_without_shelf_is_skipped():
    f = factory([dem("D1", "B", 2, 10)], skus=("B",))
    qty = {("B", 0, "L1"): 10.0}
    assert shelf_life(f, H0, 11, qty, {}) == []
