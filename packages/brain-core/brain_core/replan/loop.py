"""Execution-aware replan: fold what was ACTUALLY produced into the opening
state and re-plan the open horizon with the existing solver.

No solver, default or tolerance changes: the actuals enter only through the
parameters solve_rolling already feeds each next window (`inv0`,
`extra_due_day0`), computed with the same netting rule (cumulative
production minus cumulative demand due before the replan day: surplus is
opening stock, shortfall is backlog due on day 0).

Scope limits (stated, not hidden): production quantities only. Line
downtime is NOT supported: the day-level model does not take a capacity
override, so a bucket-only override could be contradicted by the sequencing
level. Quantities are per SKU per absolute day; where on a line a lot ran is
not needed for the netting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from ..records.models import Factory
from ..rolling.two_level import (DEFAULT_CHG_ALLOWANCE, LotAssignment,
                                 WindowPlan, _daily_walk, due_day,
                                 solve_window, validate_window_plan)


@dataclass(frozen=True)
class Actuals:
    """Quantity actually produced, {(sku, absolute day index): qty}, for the
    days BEFORE the replan day. Negative quantities are rejected."""
    produced: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        for k, q in self.produced.items():
            if q < 0:
                raise ValueError(f"negative actual quantity for {k}")


def opening_state(factory: Factory, horizon_start: datetime,
                  as_of_day: int, actuals: Actuals
                  ) -> tuple[dict, dict]:
    """(inv0, back0) at the start of `as_of_day`, the solve_rolling rule:
    net = produced - demand due on days [0, as_of_day); inv0 = max(0, net),
    back0 = max(0, -net). Actuals on or after as_of_day are rejected
    (they would be the future)."""
    net: dict[str, float] = {}
    for (sku, day), q in actuals.produced.items():
        if not (0 <= day < as_of_day):
            raise ValueError(f"actual for day {day} outside [0, {as_of_day})")
        net[sku] = net.get(sku, 0.0) + q
    for d in factory.demands:
        dd = due_day(d.due, horizon_start)
        if 0 <= dd < as_of_day:
            net[d.item] = net.get(d.item, 0.0) - d.quantity
    inv = {s: v for s, v in net.items() if v > 0.0}
    back = {s: -v for s, v in net.items() if v < 0.0}
    return inv, back


@dataclass
class ReplanResult:
    plan: WindowPlan
    inv0: dict
    back0: dict
    validator_problems: list[str]   # independent re-validation, with inv0/day0


def replan(factory: Factory, horizon_start: datetime, as_of_day: int,
           actuals: Actuals, window_days: int, cap_min: float,
           chg_allowance: float = DEFAULT_CHG_ALLOWANCE,
           bucket_time_s: float = 60.0, seq_time_s: float = 10.0
           ) -> ReplanResult:
    """Re-plan [as_of_day, as_of_day + window_days) from the actual state."""
    if as_of_day < 0 or window_days < 1:
        raise ValueError("as_of_day >= 0 and window_days >= 1 required")
    inv, back = opening_state(factory, horizon_start, as_of_day, actuals)
    ws = horizon_start + timedelta(days=as_of_day)
    plan = solve_window(factory, ws, window_days, cap_min, chg_allowance,
                        bucket_time_s, seq_time_s, inv0=inv,
                        extra_due_day0=back, window_start_day=as_of_day)
    again, _ = validate_window_plan(factory, plan, cap_min, inv0=inv,
                                    day0=as_of_day)
    return ReplanResult(plan, inv, back, again)


@dataclass(frozen=True)
class ExecutionOutcome:
    backlog_unit_days: float   # unit-days a demand waited unmet
    early_unit_days: float     # unit-days of stock above demand
    backlog_units_end: float


def evaluate_execution(factory: Factory, horizon_start: datetime, days: int,
                       produced: dict) -> ExecutionOutcome:
    """One evaluator for every strategy: day-by-day stock walk over
    {(sku, absolute day): qty} against the demands due in [0, days)."""
    asg = [LotAssignment(line="", day=day, sku=sku, qty=q, seq_pos=0,
                         chg_from_prev_min=0.0)
           for (sku, day), q in sorted(produced.items())]
    w = _daily_walk(factory, horizon_start, days, asg)
    return ExecutionOutcome(w["backlog_unit_days"], w["early_unit_days"],
                            w["backlog_units_end"])
