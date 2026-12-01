"""F3 stage 1 (docs/COMPETITOR-COMPARISON.md section 18.4): multi-level
BOM structure measurement and read-only requirements explosion."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.records.models import (Demand, Factory, Item, Location,
                                       Operation, OperationMaterial,
                                       OperationResource, Resource,
                                       SetupMatrix, SetupRule)
from brain_core.rolling import solve_buckets
from brain_core.rolling.bom_explosion import (bom_structure,
                                              explode_demands,
                                              explode_plan)

H0 = datetime(2026, 11, 30)
CAP = 100.0
CHG = 0.0


def two_level_factory(demands):
    """A is finished; I is an intermediate produced from raw R and
    consumed by A at ratio 2; R is external."""
    ops = [
        Operation(name="MAKE-A", item="A", location="P",
                  duration_per=timedelta(minutes=1),
                  materials=[OperationMaterial(item="A", quantity=1),
                             OperationMaterial(item="I", quantity=-2)],
                  loads=[OperationResource(resource="L1", setup="SA")]),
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
            SetupRule(from_setup=a, to_setup=b, duration=timedelta(0))
            for a in ("SA", "SI") for b in ("SA", "SI")])],
        resources=[Resource(name="L1", location="P", setup_matrix="CHG")],
        operations=ops, demands=demands)


def dem(name, item, day, qty):
    return Demand(name=name, item=item, location="P",
                  due=H0 + timedelta(days=day), quantity=qty)


def test_levels_measured():
    f = two_level_factory([dem("D1", "A", 1, 10)])
    bom = bom_structure(f)
    assert bom.levels["A"] == 0 and bom.levels["I"] == 1
    assert "R" not in bom.levels          # raw: external, no level
    assert bom.cycles == [] and bom.multi_output == []


def test_explode_plan_requirements():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 2, CAP, CHG)
    rows = explode_plan(f, H0, 2, r.qty)
    a_prod = sum(q for (s, t, l), q in r.qty.items() if s == "A")
    i_need = sum(x.required for x in rows if x.item == "I")
    assert all(x.kind == "intermediate" for x in rows if x.item == "I")
    assert i_need == a_prod * 2
    # I is never produced by the single-level plan: raw-only rows absent
    assert all(x.item != "R" for x in rows)  # MAKE-I never ran


def test_explode_demands_shows_unlinked_shortfall():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 2, CAP, CHG)
    gaps = explode_demands(f, H0, 2, r.qty)
    assert gaps, "intermediate requirements expected"
    for g in gaps.values():
        assert g["produced_same_day"] == 0.0
        assert g["unlinked_shortfall"] == g["required"] > 0.0


def test_cycle_reported_not_followed():
    f = two_level_factory([dem("D1", "A", 1, 10)])
    f.operations[0].materials.append(OperationMaterial(item="R", quantity=-1))
    f.operations[1].materials.append(OperationMaterial(item="A", quantity=-1))
    bom = bom_structure(f)  # A -> I -> A cycle through consumption
    assert bom.cycles  # reported
    # and the call returned instead of recursing forever


def test_multi_output_operation_flagged():
    f = two_level_factory([dem("D1", "A", 1, 10)])
    f.operations[1].materials.append(OperationMaterial(item="A", quantity=1))
    bom = bom_structure(f)
    assert bom.multi_output == ["MAKE-I"]


def test_read_only_mutation_guard():
    f = two_level_factory([dem("D1", "A", 1, 80)])
    r = solve_buckets(f, H0, 2, CAP, CHG)
    before = dict(r.qty)
    n_ops = len(f.operations)
    explode_demands(f, H0, 2, r.qty)
    assert r.qty == before and len(f.operations) == n_ops
