"""Opt-in incremental replan harness (NOT used by any default path).

Idea: after a disruption on day `as_of_day`, keep ("freeze") the OLD plan's
lots for the next `freeze_days` days, and re-solve only the days after the
freeze with the existing solver, from an opening state that includes the
actuals plus the frozen production. The default is, and stays, a full
re-solve (`replan`). This module only compares the two.

What it is not: no warm start, no solver or model change, no new solver
parameter. It calls `replan` and `solve_window` exactly as they are.

Not done on purpose: keeping the old plan for unaffected SKUs and re-solving
only the affected SKUs. That would need the lines' remaining per-day capacity
passed to the solver, and the day-level model takes one capacity number per
line (no override). That is a model change, so it is not built here.

Frozen lots are kept as planned: if the actuals make them wrong, the harness
does not repair them. That is the trade-off being measured.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime

from .loop import Actuals, evaluate_execution, opening_state, replan


def _produced(assignments) -> dict:
    out: dict = {}
    for a in assignments:
        out[(a.sku, a.day)] = out.get((a.sku, a.day), 0.0) + a.qty
    return out


@dataclass
class IncrementalComparison:
    as_of_day: int
    freeze_days: int
    days: int
    full: dict
    incremental: dict
    gap: dict
    label: str = "SYNTHETIC"
    note: str = ("Gap = incremental minus full re-solve on the same input, measured "
                 "by one evaluator. Positive backlog gap means incremental is worse. "
                 "Neither plan is claimed optimal (not proven optimal).")


def _kpis(factory, h0, days, produced, plans, wall) -> dict:
    o = evaluate_execution(factory, h0, days, produced)
    return {"backlog_unit_days": o.backlog_unit_days,
            "early_unit_days": o.early_unit_days,
            "backlog_units_end": o.backlog_units_end,
            "wall_seconds": round(wall, 2),
            "solver_statuses": [{"bucket": p.bucket.status if p.bucket else None,
                                 "sequencing": p.seq_status} for p in plans]}


def compare_incremental(factory, horizon_start: datetime, days: int, cap_min: float,
                        old_plan, actuals: Actuals, as_of_day: int, freeze_days: int,
                        *, bucket_time_s: float = 20.0, seq_time_s: float = 5.0
                        ) -> IncrementalComparison:
    """Compare incremental vs full re-solve for [as_of_day, days)."""
    if not (1 <= freeze_days < days - as_of_day):
        raise ValueError("need 1 <= freeze_days < days - as_of_day")
    base = dict(actuals.produced)
    # full re-solve of the whole open horizon
    t0 = time.monotonic()
    full = replan(factory, horizon_start, as_of_day, actuals, days - as_of_day,
                  cap_min, bucket_time_s=bucket_time_s, seq_time_s=seq_time_s)
    wf = time.monotonic() - t0
    pf = dict(base)
    for k, q in _produced(full.plan.assignments).items():
        pf[k] = pf.get(k, 0.0) + q
    # incremental: frozen old lots, then re-solve the tail only
    cut = as_of_day + freeze_days
    frozen = [a for a in old_plan.assignments if as_of_day <= a.day < cut]
    t0 = time.monotonic()
    state = Actuals({**base, **{k: base.get(k, 0.0) + q
                                for k, q in _produced(frozen).items()}})
    inv, _ = opening_state(factory, horizon_start, cut, state)  # validates ranges
    tail = replan(factory, horizon_start, cut, state, days - cut, cap_min,
                  bucket_time_s=bucket_time_s, seq_time_s=seq_time_s)
    wi = time.monotonic() - t0
    pi = dict(state.produced)
    for k, q in _produced(tail.plan.assignments).items():
        pi[k] = pi.get(k, 0.0) + q
    kf = _kpis(factory, horizon_start, days, pf, [full.plan], wf)
    ki = _kpis(factory, horizon_start, days, pi, [tail.plan], wi)
    gap = {k: ki[k] - kf[k] for k in ("backlog_unit_days", "early_unit_days",
                                      "backlog_units_end", "wall_seconds")}
    return IncrementalComparison(as_of_day, freeze_days, days, kf, ki, gap)
