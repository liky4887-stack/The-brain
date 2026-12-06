"""Service layer: calls the existing engine functions, shapes JSON.

Rules: solver statuses are passed through VERBATIM (never renamed to
"optimal"/"feasible"); every number comes from the engine or the independent
validator; unsupported features are listed as such in `capabilities()`."""

from __future__ import annotations

import csv
import io
import json
import os
import tempfile
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from ..cockpit.api import plan_to_dict
from ..connectors import (JsonTablesSource, PlanLine, PushReceipt,
                          PushRefused, plan_lines, push_plan)
from ..forecast import (forecast, make_synthetic_history,
                        rolling_origin_mae, seasonal_naive_forecast)
from ..ingest import TABLES, IngestReport, load_csvs
from ..records.models import Factory
from ..replan import Actuals, evaluate_execution, replan
from ..rolling import solve_window
from ..rolling.two_level import WindowPlan
from ..synthetic import FnbParams, generate_fnb_factory
from .audit import DECISIONS, MAX_FIELD, AuditLog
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
    audit: AuditLog = field(default_factory=lambda: AuditLog(os.environ.get("BRAIN_AUDIT_LOG")))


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
    {"id": "plan.validate", "label": "Independent validation", "status": "available",
     "backend": "rolling.validate_window_plan", "endpoint": "GET /api/plan",
     "note": "Recomputed from records and returned assignments."},
    {"id": "plan.late", "label": "Late orders and reasons", "status": "available",
     "backend": "cockpit.late_order_report / demand_reports", "endpoint": "GET /api/plan",
     "note": ""},
    {"id": "plan.late.why", "label": "Why each order is late", "status": "available",
     "backend": "explain.late_orders", "endpoint": "GET /api/explain/late",
     "note": "Orders of one SKU are taken first-due-first, like the validator's stock walk. "
             "Read-only: reports the plan, changes nothing. Opening stock is not in the web session, so it is not used."},
    {"id": "replan.run", "label": "Replan from actuals", "status": "available",
     "backend": "replan.replan", "endpoint": "POST /api/replan",
     "note": "Production quantities only. Synthetic evidence only: beat the old "
             "plan, only slightly beat naive shifting."},
    {"id": "export.csv", "label": "Download plan lines (CSV)", "status": "available",
     "backend": "connectors.plan_lines / push_plan", "endpoint": "GET /api/plan-lines.csv",
     "note": "Refused when the validator finds problems."},
    {"id": "data.csv-schema", "label": "CSV file schema", "status": "available",
     "backend": "ingest.TABLES", "endpoint": "GET /api/csv-schema",
     "note": "Expected file names, required and optional columns."},
    {"id": "plan.timeline", "label": "Gantt timeline with changeovers", "status": "available",
     "backend": "planlab.replay_plan", "endpoint": "GET /api/plan-timeline",
     "note": "Start/end minutes replayed from records and assignments; no shifts, calendars or downtime."},
    {"id": "export.xlsx", "label": "Download plan (Excel)", "status": "available",
     "backend": "connectors.plan_lines / push_plan / planlab.replay_plan", "endpoint": "GET /api/plan.xlsx",
     "note": "Refused when the validator finds problems. Plain .xlsx written with the standard library."},
    {"id": "forecast.synthetic", "label": "Demand forecast (synthetic history)", "status": "available",
     "backend": "forecast.forecast / rolling_origin_mae", "endpoint": "GET /api/forecast",
     "note": "Runs only on the SYNTHETIC demo. The import schema has no demand-history table, "
             "so uploaded data shows not computed."},
    {"id": "backtest.synthetic", "label": "Back-test: optimizer vs naive planner (synthetic)", "status": "available",
     "backend": "backtest.run_backtest / rolling.validate_window_plan", "endpoint": "GET /api/backtest",
     "note": "Stored result of 12 SYNTHETIC weekly instances, both plans scored by the same validator. "
             "Regenerate with benchmarks/backtest_report.py."},
    {"id": "decision.audit", "label": "Record decisions and audit trail", "status": "available",
     "backend": "web.audit.AuditLog", "endpoint": "POST /api/decisions, GET /api/audit",
     "note": "Records typed approve/reject/defer decisions and tool events in a hash-chained log. "
             "Records only: it changes no plan. No login, so the actor is a typed label. Kept in "
             "memory unless BRAIN_AUDIT_LOG names a file."},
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
     "note": "Local single-user only; no auth. Data and plans are not persisted; the audit log is only if BRAIN_AUDIT_LOG is set."},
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
        # Measured sizes of the level-1 bucket MIP as built (BucketResult
        # fields, read only). The level-2 CP-SAT sequencing models are not
        # counted; rule-family counts are not returned by the engine.
        "model_size": ({"level": "bucket MIP (level 1)", "variables": b.n_vars,
                        "integer_variables": b.n_binaries,
                        "constraints": b.n_rows} if b and b.n_vars else None),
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
        plan = solve_window(s.factory, hs, req.days, req.cap_min,
                            req.chg_allowance, req.bucket_time_s,
                            req.seq_time_s)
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
                        "horizon_start": _iso(s.horizon_start)},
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


def csv_schema() -> dict:
    return {"files": [{"file": fname, "table": t, "required": list(req),
                       "optional": sorted(opt)}
                      for t, (fname, req, opt) in TABLES.items()],
            "note": "Files are matched by exact name. Bad rows become findings."}


def plan_timeline(s: Session) -> dict:
    """Minute-level blocks per line and day, replayed from records only."""
    if s.factory is None or s.plan is None or s.plan_req is None:
        raise NoPlan("no plan yet")
    from ..planlab.replay import replay_plan
    rep = replay_plan(s.factory, s.plan, s.plan_req.cap_min)
    return {"capacity_minutes_per_line_day": s.plan_req.cap_min,
            "blocks": [{"line": b["line"], "day": b["day"], "sku": b["sku"],
                        "pos": b["pos"], "qty": b["qty"],
                        "changeover_min": b["changeover_min"],
                        "start_min": b["start_min"], "end_min": b["end_min"]}
                       for b in rep["timeline"]],
            "replay_findings": rep["findings"],
            "not_replayed": rep["not_replayed"]}


def _col(n: int) -> str:
    return chr(ord("A") + n)


def _sheet_xml(rows: list[list]) -> str:
    from xml.sax.saxutils import escape
    out = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, v in enumerate(row):
            ref = f"{_col(c)}{r}"
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>')
        out.append(f'<row r="{r}">{"".join(cells)}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(out)}</sheetData></worksheet>')


def export_xlsx(s: Session) -> bytes:
    """Plan lines + timeline as .xlsx (stdlib zipfile), only when the
    independent validator finds nothing (same gate as the CSV export)."""
    import zipfile
    export_lines_csv(s)  # raises NoPlan / ExportRefused
    tl = plan_timeline(s)
    assert s.plan is not None  # export_lines_csv raised NoPlan otherwise
    head: list[list] = [["item", "resource", "start_date", "quantity", "sequence"]]
    sheets = [("Plan lines", head
               + [[ln.item, ln.resource, str(ln.start_date), ln.quantity, ln.sequence]
                  for ln in plan_lines(s.plan)]),
              ("Timeline", [["line", "day", "pos", "sku", "qty", "changeover_min",
                             "start_min", "end_min"]]
               + [[b["line"], b["day"], b["pos"], b["sku"], b["qty"],
                   b["changeover_min"], b["start_min"], b["end_min"]]
                  for b in tl["blocks"]])]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                             for i in range(1, len(sheets) + 1)) + '</Types>')
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml",
                   '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join(f'<sheet name="{n}" sheetId="{i}" r:id="rId{i}"/>'
                             for i, (n, _) in enumerate(sheets, 1)) + '</sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
                             for i in range(1, len(sheets) + 1)) + '</Relationships>')
        for i, (_, rows) in enumerate(sheets, 1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", _sheet_xml(rows))
    return buf.getvalue()


FORECAST_SEASON = 13       # weeks per season of the generated history
FORECAST_WEEKS = 104
FORECAST_ORIGINS = 8       # rolling origins for the measured back-test
FORECAST_MAX_SKUS = 8


def forecast_rows(histories: dict[str, list[float]], season: int,
                  origins: int = FORECAST_ORIGINS) -> list[dict]:
    """Per-SKU forecast with the honesty gate.

    A SKU needs at least 2 seasons plus the back-test origins of history;
    below that nothing is computed for it (no number, a stated reason).
    Accuracy is MEASURED by rolling_origin_mae against seasonal-naive.
    """
    need = 2 * season + origins
    rows = []
    for sku, h in histories.items():
        if len(h) < need:
            rows.append({"sku": sku, "weeks": len(h), "computed": False,
                         "reason": f"not computed: {len(h)} weeks of history, "
                                   f"{need} needed (2 seasons + {origins} back-test origins)"})
            continue
        z, n, cov = rolling_origin_mae(h, season, origins=origins)
        f = forecast(h, season)
        rows.append({"sku": sku, "weeks": len(h), "computed": True,
                     "next_week": f.mean, "lower": f.lower, "upper": f.upper,
                     "mae_forecast": z, "mae_seasonal_naive": n,
                     "naive_next_week": seasonal_naive_forecast(h, season),
                     "range_coverage": cov,
                     "beats_naive": z < n})
    return rows


def forecast_report(s: Session) -> dict:
    if s.factory is None:
        raise NoData("no data loaded")
    base = {"season_weeks": FORECAST_SEASON, "origins": FORECAST_ORIGINS}
    if not s.synthetic:
        return {**base, "available": False, "rows": [], "summary": None,
                "reason": ("not computed: the import schema has no demand-history "
                           "table, so there is nothing to forecast from. Orders are "
                           "given inputs, not history.")}
    skus = sorted({d.item for d in s.factory.demands})[:FORECAST_MAX_SKUS]
    gen = make_synthetic_history(len(skus), FORECAST_WEEKS, FORECAST_SEASON, seed=3)
    hist = {sku: h for sku, h in zip(skus, gen.values())}
    rows = forecast_rows(hist, FORECAST_SEASON)
    ok = [r for r in rows if r["computed"]]
    z = sum(r["mae_forecast"] for r in ok)
    n = sum(r["mae_seasonal_naive"] for r in ok)
    summary = ({"skus_computed": len(ok), "skus_not_computed": len(rows) - len(ok),
                "total_mae_forecast": z, "total_mae_seasonal_naive": n,
                "improvement_pct": (1 - z / n) * 100 if n else None,
                "mean_range_coverage": sum(r["range_coverage"] for r in ok) / len(ok)}
               if ok else None)
    return {**base, "available": True, "rows": rows, "summary": summary,
            "history_source": (f"SYNTHETIC weekly history ({FORECAST_WEEKS} weeks), generated "
                               "independently of this plant's orders. Not real demand."),
            "reason": None}


BACKTEST_FILE = Path(__file__).resolve().parents[4] / "data" / "backtest" / "backtest_12w.json"
BACKTEST_EPS = 1e-6   # same dust threshold as backtest.harness (MILP float noise)


def _clean(x: float) -> float:
    return 0.0 if abs(x) < BACKTEST_EPS else x


def backtest_report(path: Path | None = None) -> dict:
    """Stored synthetic back-test, summarised from the per-week rows.

    Totals and win counts are recomputed here from the rows, never copied.
    Missing or unreadable file: available False with a stated reason.
    """
    p = Path(path or BACKTEST_FILE)
    try:
        doc = json.loads(p.read_text())
        weeks = doc["weeks"]
    except (OSError, ValueError, KeyError):
        return {"available": False, "weeks": [], "summary": None,
                "reason": "not computed: no stored back-test result. Regenerate with "
                          "benchmarks/backtest_report.py."}
    rows = []
    for w in weeks:
        rows.append({"week": w["week"], "seed": w["seed"],
                     "opt_changeover_min": _clean(w["optimizer_changeover_min"]),
                     "naive_changeover_min": _clean(w["naive_changeover_min"]),
                     "opt_late_units": _clean(w["optimizer_late_units"]),
                     "naive_late_units": _clean(w["naive_late_units"]),
                     "opt_problems": len(w["optimizer_problems"]),
                     "naive_problems": len(w["naive_problems"])})
    oc = sum(r["opt_changeover_min"] for r in rows)
    nc = sum(r["naive_changeover_min"] for r in rows)
    ol = sum(r["opt_late_units"] for r in rows)
    nl = sum(r["naive_late_units"] for r in rows)
    summary = {"weeks": len(rows), "opt_changeover_min": oc, "naive_changeover_min": nc,
               "changeover_reduction_pct": (1 - oc / nc) * 100 if nc else None,
               "weeks_optimizer_fewer_changeover": sum(r["opt_changeover_min"] < r["naive_changeover_min"] for r in rows),
               "weeks_optimizer_worse_changeover": sum(r["opt_changeover_min"] > r["naive_changeover_min"] for r in rows),
               "opt_late_units": ol, "naive_late_units": nl,
               "weeks_naive_late": sum(r["naive_late_units"] > 0 for r in rows),
               "weeks_optimizer_late": sum(r["opt_late_units"] > 0 for r in rows),
               "optimizer_plans_with_problems": sum(1 for r in rows if r["opt_problems"]),
               "naive_plans_with_problems": sum(1 for r in rows if r["naive_problems"])}
    return {"available": True, "reason": None, "weeks": rows, "summary": summary,
            "label": doc.get("label"), "baseline": doc.get("baseline"),
            "scorer": doc.get("scorer"), "params": doc.get("params"),
            "code_base_sha": doc.get("code_base_sha")}


def audit_event(s: Session, kind: str, detail: str) -> None:
    """Record a tool event (data loaded, plan made, replan run) in the audit log."""
    s.audit.record(kind, detail=detail[:500])


def record_decision(s: Session, body: dict) -> dict:
    """Record a typed decision on a finding of the current plan.

    Only records. It changes no plan and calls no solver. The finding text is
    stored as the person's page showed it; the server cannot re-derive it."""
    if s.plan is None:
        raise NoPlan("make a plan first: decisions refer to findings of a plan")
    errs: dict[str, str] = {}
    out: dict[str, str] = {}
    for key, req in (("finding", True), ("decision", True), ("note", False), ("actor", False)):
        v = body.get(key)
        if v is None or v == "":
            if req:
                errs[key] = "required"
            continue
        if not isinstance(v, str):
            errs[key] = "must be text"
            continue
        v = v.strip()
        if key == "decision" and v not in DECISIONS:
            errs[key] = "must be one of " + ", ".join(DECISIONS)
        elif len(v) > MAX_FIELD.get(key, 20):
            errs[key] = f"longer than {MAX_FIELD.get(key, 20)} characters"
        elif v:
            out[key] = v
        elif req:
            errs[key] = "required"
    if errs:
        raise ValidationError(errs)
    out.setdefault("actor", "unnamed (no login in this tool)")
    return s.audit.record("decision", **out)


def audit_snapshot(s: Session) -> dict:
    return s.audit.snapshot()


def explain_late_payload(s: Session) -> dict:
    """Per late order: measured due vs made and line-day use. Read-only."""
    if s.factory is None:
        raise NoData("no data loaded")
    if s.plan is None or s.plan_req is None:
        raise NoPlan("no plan yet")
    from ..explain.why import late_orders
    rows = late_orders(s.factory, s.plan, s.plan_req.cap_min)
    return {"orders": [{"item": r["item"], "order": r["order"], "quantity": r["quantity"],
                        "due_day": r["due_day"], "made_by_due": r["made_by_due"],
                        "earlier_due": r["earlier_due"], "late": r["late"], "lines": r["lines"],
                        "line_use_pct": r["pct"], "used_min": r["used_min"], "avail_min": r["avail_min"]}
                       for r in rows],
            "note": "Measured from the returned plan. Orders of one SKU are served first-due-first. "
                    "It reports facts, not a cause: a busy line is evidence, not a verdict."}
