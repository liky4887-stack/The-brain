"""F3 stage 2 (docs/COMPETITOR-COMPARISON.md section 18.4): opt-in
multi-level BOM linking in the bucket MILP. Default off must leave the
model bit-identical."""
import sys
from datetime import timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.records.models import (Item, Location, Operation,
                                       OperationMaterial, Factory,
                                       OperationResource, Resource,
                                       SetupMatrix, SetupRule)
from brain_core.rolling import build_bucket_mip, solve_buckets
from tests.test_bom_explosion import (CAP, CHG, H0, dem,
                                      two_level_factory)
from tests.test_shelf_life_constraint import _mip_digest


def test_default_bit_identical_with_intermediate_present():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    base, _ = build_bucket_mip(f, H0, 3, CAP, CHG)
    z, _ = build_bucket_mip(f, H0, 3, CAP, CHG, link_bom=False)
    assert _mip_digest(base) == _mip_digest(z)
    rb = solve_buckets(f, H0, 3, CAP, CHG)
    rz = solve_buckets(f, H0, 3, CAP, CHG, link_bom=False)
    assert rb.qty == rz.qty and rb.objective == rz.objective


def test_default_produces_no_intermediate():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 3, CAP, CHG)
    assert all(s != "I" for (s, t, l) in r.qty)


def test_link_forces_intermediate_production():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 3, CAP, CHG, link_bom=True)
    assert r.status.startswith("Optimization terminated")
    tot_a = sum(q for (s, t, l), q in r.qty.items() if s == "A")
    tot_i = sum(q for (s, t, l), q in r.qty.items() if s == "I")
    assert tot_a == pytest.approx(80.0) and tot_i == pytest.approx(160.0)
    # per-day cumulative balance: I produced up to t covers 2x A up to t
    for day in range(3):
        ca = sum(q for (s, t, l), q in r.qty.items()
                 if s == "A" and t <= day)
        ci = sum(q for (s, t, l), q in r.qty.items()
                 if s == "I" and t <= day)
        assert ci >= 2.0 * ca - 1e-6


def test_inv0_covers_intermediate():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 3, CAP, CHG, inv0={"I": 160},
                      link_bom=True)
    assert r.status.startswith("Optimization terminated")
    assert all(s != "I" for (s, t, l) in r.qty)


def test_balance_rows_count_and_family():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    mip, maps = build_bucket_mip(f, H0, 3, CAP, CHG, link_bom=True)
    assert maps["inter"] == ["I"]
    assert list(mip.row_family).count("bom balance") == 3


def test_v3_rejects_link_bom(monkeypatch):
    monkeypatch.setenv("BRAIN_LINKING_M", "v3")
    f = two_level_factory([dem("D1", "A", 1, 80)])
    with pytest.raises(NotImplementedError):
        build_bucket_mip(f, H0, 3, CAP, CHG, link_bom=True)


def three_level_factory(demands):
    """A consumes I (2x); I consumes R2 (3x); R2 consumes raw X."""
    ops = [
        Operation(name="MAKE-A", item="A", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="A", quantity=1),
                             OperationMaterial(item="I", quantity=-2)],
                  loads=[OperationResource(resource="L1", setup="SA")]),
        Operation(name="MAKE-I", item="I", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="I", quantity=1),
                             OperationMaterial(item="R2", quantity=-3)],
                  loads=[OperationResource(resource="L1", setup="SI")]),
        Operation(name="MAKE-R2", item="R2", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="R2", quantity=1),
                             OperationMaterial(item="X", quantity=-1)],
                  loads=[OperationResource(resource="L1", setup="SR")]),
    ]
    states = ["SA", "SI", "SR"]
    return Factory(
        locations=[Location(name="P")],
        items=[Item(name=s) for s in ("A", "I", "R2", "X")],
        setup_matrices=[SetupMatrix(name="CHG", rules=[
            SetupRule(from_setup=a, to_setup=b, duration=timedelta(0))
            for a in states for b in states])],
        resources=[Resource(name="L1", location="P", setup_matrix="CHG")],
        operations=ops, demands=demands)


def test_three_level_chain_links():
    f = three_level_factory([dem("D1", "A", 1, 20)])
    r = solve_buckets(f, H0, 5, CAP, CHG, link_bom=True)
    assert r.status.startswith("Optimization terminated")
    for s_, want in (("A", 20.0), ("I", 40.0), ("R2", 120.0)):
        tot = sum(q for (s, t, l), q in r.qty.items() if s == s_)
        assert tot == pytest.approx(want)


def test_cyclic_bom_raises():
    f = two_level_factory([dem("D1", "A", 1, 10)])
    f.operations[1].materials.append(OperationMaterial(item="A",
                                                       quantity=-1))
    with pytest.raises(ValueError):
        build_bucket_mip(f, H0, 3, CAP, CHG, link_bom=True)


def test_lead_zero_is_bit_identical():
    # stage 3c: explicit bom_lead_days=0 under link_bom must not
    # change the model
    f = two_level_factory([dem("D1", "A", 1, 80)])
    z0, _ = build_bucket_mip(f, H0, 3, CAP, CHG, link_bom=True)
    z1, _ = build_bucket_mip(f, H0, 3, CAP, CHG, link_bom=True,
                             bom_lead_days=0)
    assert _mip_digest(z0) == _mip_digest(z1)


def test_lead_requires_link_bom():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    with pytest.raises(ValueError, match="requires link_bom"):
        build_bucket_mip(f, H0, 3, CAP, CHG, bom_lead_days=1)


def test_lead_one_plans_intermediate_a_day_early():
    # A due day 1 needs 160 of I; with lead 1 the I must exist a day
    # before its consumption. Measured on this fixture (CAP 100):
    # lead 0 produces A on day 1 with its I the same day; lead 1
    # produces NO A on day 1 (day-0 capacity is exhausted, so the
    # model pays one day of lateness instead) and no I on day 2.
    # Day-0 consumption is covered by day-0 production in both cases:
    # nothing exists before the horizon, the standard boundary.
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r0 = solve_buckets(f, H0, 3, CAP, CHG, link_bom=True)
    a0 = {t: q for (s, t, l), q in r0.qty.items() if s == "A"}
    i0 = {t: q for (s, t, l), q in r0.qty.items() if s == "I"}
    assert a0.get(1, 0.0) > 0 and i0.get(1, 0.0) > 0
    r1 = solve_buckets(f, H0, 3, CAP, CHG, link_bom=True,
                       bom_lead_days=1)
    assert r1.status.startswith("Optimization terminated")
    i1 = {t: q for (s, t, l), q in r1.qty.items() if s == "I"}
    a1 = {t: q for (s, t, l), q in r1.qty.items() if s == "A"}
    assert a1.get(1, 0.0) == 0.0 and 2 not in i1
    for day in range(3):
        ci = sum(q for t, q in i1.items() if t <= day)
        ca = sum(q for t, q in a1.items() if t <= day + 1)
        assert ci >= 2.0 * ca - 1e-6


def test_lead_one_with_stock_needs_no_production():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 3, CAP, CHG, inv0={"I": 160},
                      link_bom=True, bom_lead_days=1)
    assert r.status.startswith("Optimization terminated")
    assert all(s != "I" for (s, t, l) in r.qty)
