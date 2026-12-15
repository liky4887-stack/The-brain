"""Opt-in bound/gap diagnostics payload (BRAIN_RESULT_BOUNDS=1).

Default off: solver_diagnostics carries exactly the keys it always
had, SolveResult's dataclass fields are unchanged, and repr/asdict of
a result are unaffected. On: a dual_bound / optimality_gap pair is
added to the diagnostics dict ONLY when the bound is valid for the
recomputed objective (fail closed: no payload for unsupported statuses
or model domains - docs/DEFECTS.md rows 20-21)."""
import sys
from dataclasses import asdict, fields
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packages" / "brain-core"))

from brain_core.exhaustive import enumerate_best
from brain_core.problem import ProblemOrder, SchedulingProblem
from brain_core.solvers.cpsat_solver import solve_cpsat
from brain_core.solvers.ordering_solver import solve_ordering
from brain_core.solvers.result import SolveResult, SolveStatus

FLAG = "BRAIN_RESULT_BOUNDS"

CPSAT_DIAGNOSTIC_KEYS = {"solver", "weight_scale", "wall_time_s",
                         "branches", "conflicts"}
ORDERING_DIAGNOSTIC_KEYS = CPSAT_DIAGNOSTIC_KEYS | {"formulation"}


def _problem(seed, n=6):
    import random
    rng = random.Random(seed)
    orders = []
    for i in range(n):
        p = rng.randint(2, 9)
        orders.append(ProblemOrder(
            id=f"o{i}", processing_time=p,
            due_date=rng.randint(1, 3 * n),
            weight=round(rng.uniform(0.5, 4.0), 3),
            deadline=None))
    return SchedulingProblem(machine_id="m1", orders=orders)


def test_result_dataclass_fields_unchanged():
    # the default dataclass field set is exactly the pre-change one;
    # nothing bound-related may appear in repr/asdict of any result
    assert [f.name for f in fields(SolveResult)] == [
        "status", "objective", "assignments", "solve_time_ms",
        "warnings", "solver_diagnostics"]


def test_default_off_diagnostics_unchanged(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    r = solve_cpsat(_problem(1), time_limit_s=5)
    assert r.status == SolveStatus.OPTIMAL
    assert set(r.solver_diagnostics) == CPSAT_DIAGNOSTIC_KEYS
    r2 = solve_ordering(_problem(1), time_limit_s=5)
    assert set(r2.solver_diagnostics) == ORDERING_DIAGNOSTIC_KEYS
    d = asdict(r)
    assert "dual_bound" not in repr(r) and "dual_bound" not in str(d)


def test_flag_on_optimal_bound_consistent(monkeypatch):
    monkeypatch.setenv(FLAG, "1")
    p = _problem(2)
    r = solve_cpsat(p, time_limit_s=5)
    assert r.status == SolveStatus.OPTIMAL
    bound = r.solver_diagnostics["dual_bound"]
    gap = r.solver_diagnostics["optimality_gap"]
    assert 0.0 <= bound <= r.objective + 1e-9
    margin = 0.5 * len(p.orders) * p.horizon / 1000.0
    assert -1e-12 <= gap <= margin / max(1.0, r.objective) + 1e-9
    assert gap == pytest.approx(
        (r.objective - bound) / max(1.0, abs(r.objective)))


def test_bound_valid_against_brute_force_oracle(monkeypatch):
    """20 seeded instances: the reported bound is <= the independent
    brute-force optimum, and CP-SAT proves each instance optimal."""
    monkeypatch.setenv(FLAG, "1")
    for seed in range(20):
        p = _problem(100 + seed)
        r = solve_cpsat(p, time_limit_s=5)
        assert r.status == SolveStatus.OPTIMAL
        opt, _ = enumerate_best(p)
        assert r.objective == pytest.approx(opt, abs=1e-9)
        assert r.solver_diagnostics["dual_bound"] <= opt + 1e-9
        assert r.solver_diagnostics["optimality_gap"] >= -1e-12


def test_ordering_solver_populates_too(monkeypatch):
    monkeypatch.setenv(FLAG, "1")
    p = _problem(3)
    r = solve_ordering(p, time_limit_s=5)
    assert r.status == SolveStatus.OPTIMAL
    bound = r.solver_diagnostics["dual_bound"]
    assert 0.0 <= bound <= r.objective + 1e-9
    assert r.solver_diagnostics["optimality_gap"] >= -1e-12


def test_fail_closed_on_negative_due_dates(monkeypatch):
    """Pre-existing defect (DEFECTS.md row 20): negative due dates make
    the model restrictive, so no bound is valid - no payload."""
    monkeypatch.setenv(FLAG, "1")
    p = SchedulingProblem(machine_id="m1", orders=[
        ProblemOrder("o1", 1, -1, 1.0, None),
        ProblemOrder("o2", 9, 0, 100.0, None)])
    r = solve_cpsat(p, time_limit_s=5)
    assert "dual_bound" not in r.solver_diagnostics
    assert "optimality_gap" not in r.solver_diagnostics


def test_fail_closed_on_negative_weights(monkeypatch):
    """Pre-existing defect (DEFECTS.md row 21): with negative weights
    the objective can go negative and the zero clip is unsound."""
    monkeypatch.setenv(FLAG, "1")
    p = SchedulingProblem(machine_id="m1", orders=[
        ProblemOrder("o1", 3, 2, -1.0, None),
        ProblemOrder("o2", 2, 5, 1.0, None)])
    r = solve_cpsat(p, time_limit_s=5)
    assert "dual_bound" not in r.solver_diagnostics


def test_fail_closed_on_infeasible(monkeypatch):
    monkeypatch.setenv(FLAG, "1")
    p = SchedulingProblem(machine_id="m1", orders=[
        ProblemOrder("o1", 5, 10, 1.0, 3),   # deadline before earliest end
        ProblemOrder("o2", 4, 10, 1.0, None)])
    r = solve_cpsat(p, time_limit_s=5)
    assert r.status == SolveStatus.INFEASIBLE
    assert "dual_bound" not in r.solver_diagnostics


def test_flag_values_other_than_1_stay_off(monkeypatch):
    for v in ("0", "true", "yes", ""):
        monkeypatch.setenv(FLAG, v)
        r = solve_cpsat(_problem(4), time_limit_s=5)
        assert set(r.solver_diagnostics) == CPSAT_DIAGNOSTIC_KEYS
