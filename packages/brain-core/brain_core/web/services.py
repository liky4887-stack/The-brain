"""Service layer: calls the existing engine functions, shapes JSON.

Rules: solver statuses are passed through VERBATIM (never renamed to
"optimal"/"feasible"); every number comes from the engine or the independent
validator; unsupported features are listed as such in `capabilities()`."""

from __future__ import annotations

import csv
import io
import tempfile
import threading
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from pathlib import Path

from ..cockpit.api import plan_to_dict
from ..connectors import (JsonTablesSource, PlanLine, PushReceipt,
                          PushRefused, plan_lines, push_plan)
from ..ingest import TABLES, IngestReport, load_csvs
from ..records.models import Factory
from ..replan import Actuals, evaluate_execution, replan
from ..rolling import solve_window
from ..planlab.metrics import stock_and_purchasing_metrics
from ..rolling.two_level import DEFAULT_WEIGHTS, WindowPlan
from ..synthetic import FnbParams, generate_fnb_factory
from .models import (PlanRequest, ReplanRequest, ValidationError,
                     parse_demo)

MAX_UPLOAD_BYTES = 5_000_000
MAX_ROWS_SHOWN = 500


class NoData(Exception):
    """An action needs data that has not been loaded yet (HTTP 409)."""


class NoPlan(Exception):
    """An action needs a plan that has not been made yet (HTTP 409)."""


class MemorySink:
    """Local in-memory Sink so the export gate can be shown without any
    external system."""
    name = "memory"
    needs_account = False

    def push(self, lines: list[PlanLine]) -> PushReceipt:
        return PushReceipt(self.name, len(lines), "validated, held in memory")


@dataclass
class Session:
    factory: Factory | None = None
    source: str = ""
    synthetic: bool = False
    findings: list = field(default_factory=list)
    score: float | None = None
    rows_read: int = 0
    rows_kept: int = 0
    horizon_start: datetime | None = None
    suggested_cap_min: float | None = None
    plan: WindowPlan | None = None
    plan_req: PlanRequest | None = None
    lock: threading.Lock = field(default_factory=threading.Lock)


CAPABILITIES: list[dict] = [
    {"id": "data.demo", "label": "Synthetic demo plant", "status": "available",
     "backend": "synthetic.generate_fnb_factory", "endpoint": "POST /api/data/demo",
     "note": "SYNTHETIC data, not a real plant."},
    {"id": "data.csv", "label": "Import CSV tables", "status": "available",
     "backend": "ingest.load_csvs", "endpoint": "POST /api/data/csv",
     "note": "Schema = ingest.TABLES; bad rows become findings."},
    {"id": "data.json", "label": "Import JSON tables", "status": "available",
     "backend": "connectors.JsonTablesSource", "endpoint": "POST /api/data/json",
     "note": "Same tables and columns as the CSV schema. Not an Odoo/SAP field mapping."},
    {"id": "plan.solve", "label": "Plan", "status": "available",
     "backend": "rolling.solve_window", "endpoint": "POST /api/plan",
     "note": "Solver status is shown exactly as returned."},
    {"id": "plan.weights", "label": "Objective weights input (optional)", "status": "available",
     "backend": "rolling.ObjectiveWeights (setup, late, early, energy)", "endpoint": "POST /api/plan (weights)",
     "note": "Opt-in. Empty = engine defaults, unchanged. Cash cycle is a reported metric, not a weight."},
    {"id": "plan.metrics", "label": "Department metrics (report only)", "status": "available",
     "backend": "planlab.metrics.stock_and_purchasing_metrics", "endpoint": "GET /api/plan (reported_metrics)",
     "note": "Warehouse units, stock value-days (if item costs exist), raw-material needs. Not constraints."},
    {"id": "plan.validate", "label": "Independent validation", "status": "available",
     "backend": "rolling.validate_window_plan", "endpoint": "GET /api/plan",
     "note": "Recomputed from records and returned assignments."},
    {"id": "plan.late", "label": "Late orders and reasons", "status": "available",
     "backend": "cockpit.late_order_report / demand_reports", "endpoint": "GET /api/plan",
     "note": ""},
    {"id": "replan.run", "label": "Replan from actuals", "status": "available",
     "backend": "replan.replan", "endpoint": "POST /api/replan",
     "note": "Production quantities only. Synthetic evidence only: beat the old "
             "plan, only slightly beat naive shifting."},
    {"id": "export.csv", "label": "Download plan lines (CSV)", "status": "available",
     "backend": "connectors.plan_lines / push_plan", "endpoint": "GET /api/plan-lines.csv",
     "note": "Refused when the validator finds problems."},
    {"id": "replan.downtime", "label": "Line downtime in replan", "status": "unavailable",
     "backend": None, "endpoint": None,
     "note": "Not supported: needs a capacity override in the solver (owner closed this)."},
    {"id": "connector.rest", "label": "REST connector (ERP/MES)", "status": "disabled",
     "backend": "connectors.RestSource / RestSink", "endpoint": None,
     "note": "Needs setup/account, not tested live (tested against a local mock only)."},
    {"id": "connector.erp", "label": "Odoo / SAP / MES / SCADA", "status": "disabled",
     "backend": None, "endpoint": None,
     "note": "Needs setup/account, not tested live. No field mapping was verified."},
    {"id": "hosting", "label": "Hosted / multi-user", "status": "unavailable",
     "backend": None, "endpoint": None,
     "note": "Local single-user only; no auth, no persistence."},
    {"id": "data.edit", "label": "Edit factory records", "status": "unavailable",
     "backend": None, "endpoint": None,
     "note": "Read-only views; change data through CSV/JSON import."},
]


def capabilities() -> list[dict]:
    return [dict(c) for c in CAPABILITIES]


def _iso(d: datetime | None) -> str | None:
    return d.isoformat() if d else None


def session_info(s: Session) -> dict:
    return {
        "loaded": s.factory is not None,
        "source": s.source,
        "synthetic": s.synthetic,
        "findings": [{"severity": f.severity, "code": f.code,
                      "table": f.table, "row": f.row, "detail": f.detail}
                     for f in s.findings],
        "data_quality_score": s.score,
        "rows_read": s.rows_read,
        "rows_kept": s.rows_kept,
        "horizon_start": _iso(s.horizon_start),
        "suggested_cap_min": s.suggested_cap_min,
        "has_plan": s.plan is not None,
    }


def _suggest_horizon(f: Factory) -> datetime | None:
    if not f.demands:
        return None
    first = min(d.due for d in f.demands)
    # a due exactly at midnight closes the previous production day
    return datetime(first.year, first.month, first.day) - timedelta(days=1)


def _take(s: Session, rep: IngestReport, source: str) -> dict:
    s.findings, s.score = list(rep.findings), rep.score
    s.rows_read, s.rows_kept = rep.rows_read, rep.rows_kept
    if rep.factory is None:
        # keep any previous data; report the fatal findings
        return {**session_info(s), "loaded": s.factory is not None,
                "import_failed": True}
    s.factory, s.source, s.synthetic = rep.factory, source, False
    s.horizon_start, s.suggested_cap_min = _suggest_horizon(rep.factory), None
    s.plan = s.plan_req = None
    return {**session_info(s), "import_failed": False}


def load_demo(s: Session, body: dict) -> dict:
    p = parse_demo(body)
    plant = generate_fnb_factory(FnbParams(
        seed=p["seed"], n_lines=p["n_lines"], n_skus=p["n_skus"],
        days=p["days"], active_fraction=0.9, utilization=p["utilization"],
        n_raw_materials=4, families=("DAIRY", "BAKERY")))
    s.factory = plant.factory
    s.source = (f"SYNTHETIC demo (generate_fnb_factory seed {p['seed']}, "
                f"{p['n_lines']} lines, {p['n_skus']} SKUs, {p['days']} days)")
    s.synthetic = True
    s.findings, s.score, s.rows_read, s.rows_kept = [], None, 0, 0
    s.horizon_start = plant.params.horizon_start
    s.suggested_cap_min = float(plant.day_capacity_minutes)
    s.plan = s.plan_req = None
    return {**session_info(s), "demo_days": p["days"]}


def load_csv_files(s: Session, files: object) -> dict:
    if not isinstance(files, dict) or not files:
        raise ValidationError({"files": "must be an object {filename: text}"})
    allowed = {fname for fname, _, _ in TABLES.values()}
    total = 0
    for name, text in files.items():
        if name not in allowed:
            raise ValidationError({"files": f"unknown file {name!r}; "
                                   f"expected one of {sorted(allowed)}"})
        if not isinstance(text, str):
            raise ValidationError({"files": f"{name}: content must be text"})
        total += len(text.encode())
    if total > MAX_UPLOAD_BYTES:
        raise ValidationError({"files": f"upload over {MAX_UPLOAD_BYTES} bytes"})
    with tempfile.TemporaryDirectory() as d:
        for name, text in files.items():
            (Path(d) / name).write_text(text, encoding="utf-8")
        rep = load_csvs(d)
    return _take(s, rep, "CSV import")


def load_json_tables(s: Session, tables: object) -> dict:
    if not isinstance(tables, dict) or not tables:
        raise ValidationError({"tables": "must be an object {table: [rows]}"})
    unknown = sorted(set(tables) - set(TABLES))
    if unknown:
        raise ValidationError({"tables": f"unknown tables {unknown}"})
    rep = JsonTablesSource(tables=tables).pull()
    return _take(s, rep, "JSON import")


def factory_summary(s: Session) -> dict:
    if s.factory is None:
        raise NoData("no data loaded")
    f = s.factory

    def cut(rows: list) -> dict:
        return {"total": len(rows), "shown": min(len(rows), MAX_ROWS_SHOWN),
                "rows": rows[:MAX_ROWS_SHOWN]}
    return {
        "source": s.source, "synthetic": s.synthetic,
        "items": cut([{"name": i.name, "unit": i.unit, "cost": i.cost}
                      for i in f.items]),
        "resources": cut([{"name": r.name, "location": r.location,
                           "efficiency": r.efficiency, "maximum": r.maximum,
                           "setup_matrix": r.setup_matrix,
                           "calendar": r.maximum_calendar}
                          for r in f.resources]),
        "demands": cut([{"name": d.name, "item": d.item, "due": d.due.isoformat(),
                         "quantity": d.quantity, "priority": d.priority}
                        for d in sorted(f.demands, key=lambda d: d.due)]),
        "inventory": cut([{"item": b.item, "location": b.location,
                           "onhand": b.onhand, "minimum": b.minimum,
                           "maximum": b.maximum} for b in f.buffers]),
        "note": ("Line capacity per day (minutes) is a PLAN input, shown in the "
                 "plan form; resources show the records as imported."),
    }


def _solver_block(plan: WindowPlan) -> dict:
    b = plan.bucket
    return {
        "bucket_status": b.status if b else None,
        "status_consistency": b.status_consistency if b else None,
        "mip_gap": b.mip_gap if b else None,
        # Display-only honesty: the window result (BucketResult) does not carry
        # the dual bound, so gap_from_solution cannot be computed here without
        # touching the solver path. It is reported as not computed.
        "computed_gap": None,
        "computed_gap_note": ("not computed: the window result does not carry "
                              "the dual bound needed for gap_from_solution"),
        "bucket_objective": b.objective if b else None,
        "sequencing_status": plan.seq_status,
        "note": ("Statuses are the solver's own strings, shown verbatim. The "
                 "UI does not translate them into a claim of optimality."),
    }


def make_plan(s: Session, req: PlanRequest) -> dict:
    if s.factory is None:
        raise NoData("no data loaded")
    hs = req.horizon_start or s.horizon_start
    if hs is None:
        raise ValidationError({"horizon_start": "required (no demands to suggest one)"})
    with s.lock:
        # No weights given: the SAME default object solve_window already uses
        # (DEFAULT_WEIGHTS), so the default path is unchanged.
        w = DEFAULT_WEIGHTS if req.weights is None else replace(DEFAULT_WEIGHTS, **req.weights)
        plan = solve_window(s.factory, hs, req.days, req.cap_min,
                            req.chg_allowance, req.bucket_time_s,
                            req.seq_time_s, weights=w)
        s.plan, s.plan_req = plan, req
        s.horizon_start = hs
        return plan_payload(s)


def plan_payload(s: Session) -> dict:
    if s.factory is None:
        raise NoData("no data loaded")
    if s.plan is None or s.plan_req is None:
        raise NoPlan("no plan yet")
    from ..cockpit.api import late_order_report
    payload = plan_to_dict(s.factory, s.plan, s.plan_req.cap_min,
                           s.plan_req.chg_allowance)
    return {**payload, "solver": _solver_block(s.plan),
            "late": late_order_report(s.factory, s.plan, s.plan_req.cap_min),
            "request": {"days": s.plan_req.days, "cap_min": s.plan_req.cap_min,
                        "bucket_time_s": s.plan_req.bucket_time_s,
                        "seq_time_s": s.plan_req.seq_time_s,
                        "chg_allowance": s.plan_req.chg_allowance,
                        "horizon_start": _iso(s.horizon_start),
                        "weights": s.plan_req.weights},
            "weights_used": {f: getattr(DEFAULT_WEIGHTS if s.plan_req.weights is None
                                        else replace(DEFAULT_WEIGHTS, **s.plan_req.weights), f)
                             for f in ("setup", "late", "early", "energy")},
            "weights_are_engine_defaults": s.plan_req.weights is None,
            "reported_metrics": stock_and_purchasing_metrics(s.factory, s.plan),
            "unsupported": ["line downtime"]}


def run_replan(s: Session, req: ReplanRequest) -> dict:
    if s.factory is None:
        raise NoData("no data loaded")
    if s.plan is None or s.plan_req is None or s.horizon_start is None:
        raise NoPlan("make a plan first: replan continues from a planned horizon")
    if req.as_of_day + req.window_days > s.plan_req.days:
        raise ValidationError({"window_days": "as_of_day + window_days exceeds "
                               f"the planned horizon ({s.plan_req.days} days)"})
    with s.lock:
        res = replan(s.factory, s.horizon_start, req.as_of_day,
                     Actuals(req.actuals), req.window_days, req.cap_min,
                     bucket_time_s=req.bucket_time_s, seq_time_s=req.seq_time_s)
        produced = dict(req.actuals)
        for a in res.plan.assignments:
            produced[(a.sku, a.day)] = produced.get((a.sku, a.day), 0.0) + a.qty
        horizon = req.as_of_day + req.window_days
        out = evaluate_execution(s.factory, s.horizon_start, horizon, produced)
        old: dict = {}
        for a in s.plan.assignments:
            old[(a.sku, a.day)] = old.get((a.sku, a.day), 0.0) + a.qty
        keep = dict(req.actuals)
        keep.update({k: v for k, v in old.items() if k[1] >= req.as_of_day})
        keep_out = evaluate_execution(s.factory, s.horizon_start, horizon, keep)
    def _o(o) -> dict:
        return {"backlog_units_end": o.backlog_units_end,
                "backlog_unit_days": o.backlog_unit_days,
                "early_unit_days": o.early_unit_days}
    return {
        "opening_inventory": res.inv0, "opening_backlog": res.back0,
        "assignments": [{"line": a.line, "day": a.day, "seq_pos": a.seq_pos,
                         "sku": a.sku, "qty": a.qty,
                         "changeover_from_prev_min": a.chg_from_prev_min}
                        for a in sorted(res.plan.assignments,
                                        key=lambda a: (a.day, a.line, a.seq_pos))],
        "kpis": res.plan.kpis,
        "problems": sorted(set(res.plan.problems)),
        "validator_problems": res.validator_problems,
        "solver": _solver_block(res.plan),
        "outcome_with_replan": _o(out),
        "outcome_keep_old_plan": _o(keep_out),
        "note": ("Both outcomes use the same stock walk over the same actuals. "
                 "Synthetic evidence only: replan beat the old plan, only "
                 "slightly beat naive shifting. Downtime is not supported."),
    }


def export_lines_csv(s: Session) -> str:
    """Plan lines as CSV, only when the independent validator finds nothing."""
    if s.factory is None or s.plan is None or s.plan_req is None:
        raise NoPlan("no plan yet")
    try:
        push_plan(s.factory, s.plan, s.plan_req.cap_min, MemorySink(),
                  s.plan_req.chg_allowance)
    except PushRefused as e:
        raise ExportRefused(str(e)) from e
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["item", "resource", "start_date", "quantity", "sequence"])
    for ln in plan_lines(s.plan):
        w.writerow([ln.item, ln.resource, ln.start_date, ln.quantity,
                    ln.sequence])
    return buf.getvalue()


class ExportRefused(Exception):
    """Plan not exported: the validator or solver reported problems."""
