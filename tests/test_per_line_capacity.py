"""F6 (docs/COMPETITOR-COMPARISON.md section 18.4, gap F6): opt-in per-machine
(per-line) daily capacity, measured need from the SET2/SET5 tablet
mapping failures (per-machine capacities differ; the bench adapter
could not map them onto the scalar cap_min). Default None must leave
the bucket MIP and the day CP-SAT bit-identical. Per-line RATES are
not modelled: no measured need yet, rates stay SKU-level."""
import hashlib
import math
import sys
from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.records.models import (Factory, Item, Location,
                                       Operation, OperationMaterial,
                                       OperationResource, Resource,
                                       SetupMatrix, SetupRule)
from brain_core.rolling import build_bucket_mip, solve_buckets, solve_window
from brain_core.rolling.two_level import (LotAssignment, WindowPlan,
                                          _build_day_model, _sku_data,
                                          chunk_lots, solve_day_exact,
                                          validate_window_plan)
from tests.test_priority_maxlateness import CAP, CHG, H0, dem

LINES = {"A": ("L1",), "B": ("L2",), "C": ("L1", "L2")}


def two_line_factory(demands, skus=("A", "B", "C")):
    """A runs only on L1, B only on L2, C on both; 1 min per unit."""
    ops = [Operation(name=f"MAKE-{s}", item=s, location="P",
                     duration_per=timedelta(minutes=1),
                     materials=[OperationMaterial(item=s, quantity=1)],
                     loads=[OperationResource(resource=l, setup=f"S{s}")
                            for l in LINES[s]])
           for s in skus]
    return Factory(
        locations=[Location(name="P")],
        items=[Item(name=s) for s in skus],
        setup_matrices=[SetupMatrix(name="CHG", rules=[
            SetupRule(from_setup=f"S{a}", to_setup=f"S{b}",
                      duration=timedelta(0))
            for a in skus for b in skus])],
        resources=[Resource(name="L1", location="P", setup_matrix="CHG"),
                   Resource(name="L2", location="P", setup_matrix="CHG")],
        operations=ops, demands=demands)


def _mip_digest(mip):
    """Full structural digest of a MIP (same pattern as
    tests/test_shelf_life_constraint.py)."""
    h = hashlib.sha256()
    coo = mip.A.tocoo()
    for arr in (coo.row, coo.col, coo.data, mip.c, mip.lb, mip.ub,
                mip.integrality, mip.rhs):
        h.update(np.ascontiguousarray(arr).tobytes())
    h.update("".join(mip.sense).encode())
    h.update("".join(mip.row_family or ()).encode())
    return h.hexdigest()


def _day_digest(f, chunks, **kw):
    """Day CP-SAT proto digest (same pattern as
    tests/test_bom_precedence.py)."""
    sku = _sku_data(f)
    prod = {n: math.ceil(q / sku[n.split("#")[0]][0] - 1e-9)
            for n, q in chunks}
    state = {n: sku[n.split("#")[0]][2] for n, q in chunks}
    built, problems = _build_day_model(f, chunks, 0, CAP, sku, prod,
                                       state, None, None, frozenset(),
                                       None, **kw)
    assert not problems
    return hashlib.sha256(
        built["m"].proto.SerializeToString(deterministic=True)
    ).hexdigest()


def test_mip_default_bit_identical():
    f = two_line_factory([dem("D1", "A", 1, 60), dem("D2", "B", 1, 60)])
    base, _ = build_bucket_mip(f, H0, 2, CAP, CHG)
    z, _ = build_bucket_mip(f, H0, 2, CAP, CHG, cap_min_by_line=None)
    assert _mip_digest(base) == _mip_digest(z)
    rb = solve_buckets(f, H0, 2, CAP, CHG)
    rz = solve_buckets(f, H0, 2, CAP, CHG, cap_min_by_line=None)
    assert rb.qty == rz.qty and rb.objective == rz.objective


def test_day_model_default_bit_identical():
    f = two_line_factory([dem("D1", "A", 1, 40)])
    chunks = [("A#1", 40.0), ("B#1", 40.0)]
    assert _day_digest(f, chunks) == _day_digest(
        f, chunks, cap_min_by_line=None)


def test_chunk_lots_default_unchanged():
    f = two_line_factory([])
    sku = _sku_data(f)
    assert chunk_lots(sku, {("C", 0): 60.0}, CAP) == chunk_lots(
        sku, {("C", 0): 60.0}, CAP, None)


def test_bucket_respects_per_line_cap():
    # 80 units of B (L2 only) due end of day 1: with L2 capped at 50
    # the bucket must split it across both days, never above 50.
    f = two_line_factory([dem("D1", "B", 2, 80)])
    r = solve_buckets(f, H0, 2, CAP, CHG, cap_min_by_line={"L2": 50.0})
    assert "Optimal" in r.status
    by_day = {}
    for (s, t, l), q in r.qty.items():
        if l == "L2":
            by_day[t] = by_day.get(t, 0.0) + q
    assert by_day and all(v <= 50.0 + 1e-6 for v in by_day.values())
    assert sum(q for (s, t, l), q in r.qty.items()
               if s == "B") >= 80.0 - 1e-6
    # scalar control: the same demand fits one day at cap 100
    r0 = solve_buckets(f, H0, 2, CAP, CHG)
    assert sum(q for (s, t, l), q in r0.qty.items()
               if s == "B") >= 80.0 - 1e-6


def test_day_exact_infeasible_per_line_but_not_scalar():
    f = two_line_factory([dem("D1", "B", 1, 80)])
    asg0, problems0 = solve_day_exact(f, [("B", 80.0)], 0, CAP,
                                      time_limit_s=10.0)
    assert problems0 == [] and asg0
    asg, problems = solve_day_exact(f, [("B", 80.0)], 0, CAP,
                                    time_limit_s=10.0,
                                    cap_min_by_line={"L2": 50.0})
    assert any("INFEASIBLE" in p for p in problems), problems


def test_unknown_line_name_raises():
    f = two_line_factory([dem("D1", "A", 1, 40)])
    with pytest.raises(ValueError):
        build_bucket_mip(f, H0, 2, CAP, CHG,
                         cap_min_by_line={"L9": 10.0})


def test_chunk_lots_uses_smallest_eligible_cap():
    # C is eligible on L1 (100) and L2 (50): chunks are bounded by the
    # smaller line, floor(0.5 * 50 * 1) = 25 units.
    f = two_line_factory([])
    sku = _sku_data(f)
    chunks = chunk_lots(sku, {("C", 0): 60.0}, CAP, {"L2": 50.0})[0]
    assert chunks and all(q <= 25.0 for _, q in chunks)
    assert sum(q for _, q in chunks) == 60.0


def test_window_end_to_end_clean_with_per_line_caps():
    # 80 units of B (L2 only) over 2 days with L2 capped at 50:
    # feasible (50 + 30), validator clean under the same caps.
    f = two_line_factory([dem("D1", "B", 2, 80)])
    caps = {"L2": 50.0}
    plan = solve_window(f, H0, 2, CAP, CHG, bucket_time_s=10,
                        cap_min_by_line=caps)
    assert plan.problems == [], plan.problems
    per_day = {}
    for a in plan.assignments:
        if a.line == "L2":
            per_day[a.day] = (per_day.get(a.day, 0.0)
                              + a.qty + a.chg_from_prev_min)
    assert per_day and all(v <= 50.0 + 0.05 for v in per_day.values())
    vp, _ = validate_window_plan(f, plan, CAP, cap_min_by_line=caps)
    assert vp == [], vp


def test_validator_catches_per_line_overload():
    # an 80-min day on L2 passes the scalar cap (100) but not L2's 50
    f = two_line_factory([dem("D1", "B", 1, 80)])
    plan = WindowPlan(H0, 1, [LotAssignment("L2", 0, "B", 80.0, 0, 0.0)],
                      None, "ok")
    vp0, _ = validate_window_plan(f, plan, CAP)
    assert vp0 == [], vp0
    vp, _ = validate_window_plan(f, plan, CAP,
                                 cap_min_by_line={"L2": 50.0})
    assert any("L2" in p for p in vp), vp
