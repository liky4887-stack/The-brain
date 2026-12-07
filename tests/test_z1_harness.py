"""Regression tests for the Z1 harness adapter (bench/z1/z1_run.py).

Covers the two spurious-INFEASIBLE bugs found in the 2026-12-07 diagnosis of
z1-run-1 (run 47815588479, 19-22% of runs returned no schedule):

1. The per-machine CP-SAT circuit had no self-loop on the source node, so the
   circuit had to pass through the source and every machine with any eligible
   component was forced to produce at least one job. When machines outnumbered
   distinct producible components (all 7M Oct epochs >= day 20 and 16M Oct
   epochs >= day 20; max matching 6 < 7 and 15 < 16), the model was INFEASIBLE.
2. The end-within-horizon constraint was unconditional, so one component whose
   processing time exceeded the horizon (Lp0099, qty up to 25,552 x 65 s >
   H = 864,000 s) made the whole model INFEASIBLE instead of being dropped.

The harness module imports pandas at module level; the main ci.yml suite does
not install pandas, so these tests skip there and run in z1-harness-tests.yml,
which installs the same pins as z1-run-1.yml.
"""

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("pandas")
pytest.importorskip("ortools")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bench" / "z1"))
from z1_run import engine, evaluate  # noqa: E402

H = 864_000


def make_inst(*, jobs, elig, machines, cycle=None, demands=None, w=None):
    cycle = cycle or {c: 10.0 for c in jobs}
    return SimpleNamespace(
        jobs=jobs,
        cycle=cycle,
        elig=elig,
        machines=machines,
        m_init={m: {"comp": None, "release": 0.0} for m in machines},
        chg=lambda a, b: 60.0 if (a is not None and a != b) else 0.0,
        crane=lambda a, b: 0.0,
        H=H,
        demands=demands or [],
        w=w or {c: 1.0 for c in jobs},
        scope="4M",
    )


def test_machine_may_produce_nothing():
    # one component, two machines: the old circuit forced both machines to
    # produce, needing two distinct components -> INFEASIBLE
    inst = make_inst(
        jobs={"C1": 5.0},
        elig={"C1": ["M1", "M2"]},
        machines=["M1", "M2"],
    )
    jobs, status = engine(inst)
    assert jobs is not None, f"still INFEASIBLE/UNKNOWN: {status}"
    assert status.startswith(("OPTIMAL", "FEASIBLE")), status
    assert len(jobs) == 1 and jobs[0]["component"] == "C1"


def test_overhorizon_component_is_dropped_not_infeasible():
    # duration > H: the old unconditional end<=H made the model INFEASIBLE;
    # the component must be dropped instead (evaluator scores it fully late)
    inst = make_inst(
        jobs={"CBIG": 100.0},
        cycle={"CBIG": H / 10.0},  # 100 * 86400 = 8,640,000 s > H
        elig={"CBIG": ["M1"]},
        machines=["M1"],
    )
    jobs, status = engine(inst)
    assert jobs is not None, f"still INFEASIBLE/UNKNOWN: {status}"
    assert "dropped=1" in status, status
    assert jobs == []


def test_normal_instance_schedules_everything():
    inst = make_inst(
        jobs={"A": 3.0, "B": 4.0, "C": 2.0},
        elig={"A": ["M1", "M2"], "B": ["M1"], "C": ["M2"]},
        machines=["M1", "M2"],
    )
    jobs, status = engine(inst)
    assert status == "OPTIMAL", status
    assert sorted(j["component"] for j in jobs) == ["A", "B", "C"]
    ev = evaluate(inst, jobs)
    assert ev["hard_violations"] == [], ev["hard_violations"]


def test_fractional_machine_release_is_ceiled():
    # M002 Oct in the real data has release 43862.4 s; rounding down put an
    # integer start 0.4 s before release and the evaluator flagged it
    # (Z1-RUN-2, 16M Oct epoch 0). int starts must be >= the float release.
    inst = make_inst(
        jobs={"A": 1.0},
        cycle={"A": 10.0},
        elig={"A": ["M1"]},
        machines=["M1"],
    )
    inst.m_init["M1"] = {"comp": None, "release": 100.4}
    jobs, status = engine(inst)
    assert status == "OPTIMAL", status
    assert jobs[0]["start"] >= 100.4, jobs
    assert jobs[0]["start"] == 101.0, jobs
    ev = evaluate(inst, jobs)
    assert ev["hard_violations"] == [], ev["hard_violations"]
