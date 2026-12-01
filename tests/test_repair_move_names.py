"""Repair-move chunk naming (measured on SET3 2026-12-01): chunk names
restart at #0 each day, so a chunk moved into a day that already has a
same-SKU chunk collided with it; the day model keys variables by name
and would merge the two, silently producing only one quantity when the
merged day was feasible. The move now renames until unique, and the
day model refuses duplicate names outright."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.rolling import solve_window
from brain_core.rolling.two_level import solve_day_exact
from tests.test_bom_explosion import CAP, CHG, H0, dem, two_level_factory


def _chg_factory(demands):
    # A (state SA) and I (state SI) on one line, 30 min changeover,
    # zero bucket allowance: the bucket packs day 0 to 100 min and the
    # exact level finds 130, forcing an eviction into day 1.
    from datetime import timedelta
    from brain_core.records.models import (Factory, Item, Location,
                                           Operation, OperationMaterial,
                                           OperationResource, Resource,
                                           SetupMatrix, SetupRule)
    ops = [
        Operation(name="MAKE-A", item="A", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="A", quantity=1)],
                  loads=[OperationResource(resource="L1", setup="SA")]),
        Operation(name="MAKE-I", item="I", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="I", quantity=1)],
                  loads=[OperationResource(resource="L1", setup="SI")]),
    ]
    return Factory(
        locations=[Location(name="P")],
        items=[Item(name="A"), Item(name="I")],
        setup_matrices=[SetupMatrix(name="CHG", rules=[
            SetupRule(from_setup=a, to_setup=b,
                      duration=timedelta(minutes=0 if a == b else 30))
            for a in ("SA", "SI") for b in ("SA", "SI")])],
        resources=[Resource(name="L1", location="P", setup_matrix="CHG")],
        operations=ops, demands=demands)


def test_moved_chunk_keeps_its_quantity_next_day():
    # day 0 packs A 60 + I 40 (= cap 100) but the exact changeover
    # (30 min) overflows the day: A#0 (50) is evicted into day 1,
    # which already plans its own A#0 (30). Pre-fix the two merged
    # (variables are keyed by name) and day 1 silently produced only
    # one quantity (100 of 130 units, zero problems); now both land
    # and nothing is lost.
    f = _chg_factory([dem("DA", "A", 1, 60), dem("DI", "I", 1, 40),
                      dem("DA2", "A", 2, 30)])
    plan = solve_window(f, H0, 3, CAP, CHG, bucket_time_s=10,
                        seq_time_s=5)
    produced = sum(a.qty for a in plan.assignments)
    assert produced == 130.0
    assert not plan.problems, plan.problems
    day1 = sorted((a.qty for a in plan.assignments if a.day == 1))
    assert day1 == [30.0, 50.0]


def test_day_model_normalizes_duplicate_chunk_names():
    # Accepted legacy input: interchangeable same-SKU lots repeated
    # under one name. Every lot keeps its quantity (pre-normalize the
    # merged variable produced only one).
    f = two_level_factory([dem("D0", "A", 1, 10)])
    asg, problems = solve_day_exact(f, [("A#0", 40.0), ("A#0", 30.0)],
                                    0, CAP, time_limit_s=5)
    assert not problems
    assert sum(a.qty for a in asg) == 70.0
