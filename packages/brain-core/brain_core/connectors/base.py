"""Source / Sink protocols and the plan-to-lines export.

Source.pull() returns an IngestReport (canonical Factory + findings +
data-quality score): a connector never hands the planner unvalidated
rows. Sink.push() receives PlanLines only through push_plan(), which
refuses to export a plan the independent validator found problems in.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from typing import Protocol

from ..ingest import IngestReport
from ..records.models import Factory
from ..rolling.two_level import (DEFAULT_CHG_ALLOWANCE, WindowPlan,
                                 validate_window_plan)


class Source(Protocol):
    name: str
    needs_account: bool   # True = would need a real account; not tested live

    def pull(self) -> IngestReport: ...


@dataclass(frozen=True)
class PlanLine:
    """One production line item, ERP-shaped and system-neutral."""
    item: str
    resource: str
    start_date: str       # ISO date of the production day
    quantity: float
    sequence: int         # position on that resource-day (0-based)

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class PushReceipt:
    sink: str
    lines_sent: int
    detail: str = ""


class PushRefused(Exception):
    """The plan was not exported (validator problems or a sink error)."""


class Sink(Protocol):
    name: str
    needs_account: bool

    def push(self, lines: list[PlanLine]) -> PushReceipt: ...


def plan_lines(plan: WindowPlan) -> list[PlanLine]:
    """Assignments as ERP-shaped lines, deterministic order."""
    out = [PlanLine(item=a.sku, resource=a.line,
                    start_date=(plan.horizon_start
                                + timedelta(days=a.day)).date().isoformat(),
                    quantity=a.qty, sequence=a.seq_pos)
           for a in plan.assignments]
    out.sort(key=lambda x: (x.start_date, x.resource, x.sequence, x.item))
    return out


def push_plan(factory: Factory, plan: WindowPlan, cap_min: float,
              sink: Sink, chg_allowance: float = DEFAULT_CHG_ALLOWANCE,
              horizon_start: datetime | None = None) -> PushReceipt:
    """Validate with the independent validator, then push. Refuses (raises
    PushRefused, nothing sent) when the plan carries solver problems or the
    validator finds any."""
    if plan.problems:
        raise PushRefused(f"plan carries problems: {plan.problems[:3]}")
    found, _ = validate_window_plan(factory, plan, cap_min)
    if found:
        raise PushRefused(f"validator problems: {found[:3]}")
    return sink.push(plan_lines(plan))
