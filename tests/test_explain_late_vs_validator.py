"""explain_late agrees with an independent day-by-day stock walk (the validator's rule).

Frozen plans only: no solver is run, so no solution can change (SYNTHETIC numbers).
Run: PYTHONPATH=packages/brain-core pytest tests/test_explain_late_vs_validator.py -q"""

import random
import re
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
sys.path.insert(0, str(ROOT / "tests"))

from brain_core.explain import explain_late
from brain_core.explain.why import late_orders
from brain_core.records.models import Demand
from brain_core.rolling.two_level import WindowPlan, _daily_walk, due_day
from test_explain import CAP, H0, _factory, _plan

DAYS = 8


def _walk_backlog_by_day(f, plan, inv0):
    """Independent re-implementation of the validator walk: backlog per (sku, day)."""
    dem, prod, out = {}, {}, {}
    for d in f.demands:
        dem.setdefault(d.item, [0.0] * DAYS)[due_day(d.due, plan.horizon_start)] += d.quantity
    for a in plan.assignments:
        prod.setdefault(a.sku, [0.0] * DAYS)[a.day] += a.qty
    for s in set(dem) | set(prod):
        stock = inv0.get(s, 0.0)
        for t in range(DAYS):
            stock += prod.get(s, [0.0] * DAYS)[t] - dem.get(s, [0.0] * DAYS)[t]
            out[(s, t)] = max(0.0, -stock)
    return out


def test_matches_validator_walk_on_random_frozen_plans():
    rnd = random.Random(20261204)
    checked = multi = 0
    for case in range(300):
        n = rnd.randint(1, 5)
        demands = [Demand(name=f"O{i}", item="A", due=H0 + timedelta(days=rnd.randint(1, DAYS)),
                          quantity=float(rnd.choice([20, 40, 50, 80, 100]))) for i in range(n)]
        f = _factory(demands)
        lots = [("L1", rnd.randint(0, DAYS - 1), "A", float(rnd.choice([0, 30, 60, 100])), 0.0)
                for _ in range(rnd.randint(0, 4))]
        plan = _plan(lots) if lots else WindowPlan(H0, DAYS, [], None, "frozen")
        inv0 = {"A": float(rnd.choice([0, 0, 25]))}
        walk = _walk_backlog_by_day(f, plan, inv0)
        rows = late_orders(f, plan, CAP, inv0)
        by_day = {}
        for r in rows:
            by_day[r["due_day"]] = by_day.get(r["due_day"], 0.0) + r["late"]
        for day in {due_day(d.due, plan.horizon_start) for d in demands}:
            q_day = sum(d.quantity for d in demands if due_day(d.due, plan.horizon_start) == day)
            want = min(q_day, walk[("A", day)])
            got = by_day.get(day, 0.0)
            assert abs(got - want) < 1e-6, (case, day, got, want)
            checked += 1
        assert all(0 < r["late"] <= r["quantity"] + 1e-9 for r in rows)
        multi += n > 1
        # the validator's own aggregate agrees with the independent walk
        agg = _daily_walk(f, plan.horizon_start, DAYS, plan.assignments, inv0)
        assert abs(agg["backlog_unit_days"] - sum(v for (s, t), v in walk.items())) < 1e-6
    assert checked > 500 and multi > 150


def test_single_order_text_is_unchanged():
    demands = [Demand(name="O1", item="A", due=H0 + timedelta(days=3), quantity=250.0)]
    out = explain_late(_factory(demands), _plan([("L1", 0, "A", 100.0, 0.0), ("L1", 1, "A", 100.0, 0.0)]), CAP)
    assert out == ["A: 250 units due day 2 (O1); the plan makes 200 by then - 50 late. Its eligible lines "
                   "(L1) ran at 67% of minutes on days 0..2 (200 of 300 min incl. changeovers)."]


def test_two_orders_one_sku_second_is_the_late_one():
    demands = [Demand(name="O1", item="A", due=H0 + timedelta(days=2), quantity=100.0),
               Demand(name="O2", item="A", due=H0 + timedelta(days=4), quantity=100.0)]
    out = explain_late(_factory(demands), _plan([("L1", 0, "A", 100.0, 0.0), ("L1", 2, "A", 50.0, 0.0)]), CAP)
    assert len(out) == 1 and "O2" in out[0] and "50 late" in out[0] and "owed to earlier-due orders" in out[0], out


def test_solver_modules_do_not_import_the_explain_package():
    """explain is read-only reporting: nothing on the solve path may import it, so a change
    here cannot change any plan, objective or KPI."""
    pat = re.compile(r"^\s*(from\s+(\.+|brain_core\.?)\s*(\w+\.)*explain\b|import\s+brain_core\.explain)", re.M)
    pat2 = re.compile(r"^\s*from\s+\.\.?explain\b|^\s*from\s+\.\.\s*import\s+.*\bexplain\b", re.M)
    offenders = []
    for sub in ("rolling", "solvers", "records", "validation", "lotsizing", "replan", "reschedule"):
        d = ROOT / "packages" / "brain-core" / "brain_core" / sub
        for py in d.rglob("*.py") if d.exists() else []:
            t = py.read_text(encoding="utf-8")
            if pat.search(t) or pat2.search(t):
                offenders.append(str(py))
    assert offenders == [], offenders
