"""Plan export: brain-exchange-plan/1 JSON and a generic work-order CSV.

Every export carries its class (data label, limits, machine) and the solver
status as returned. The 'synthetic' flag is copied from the caller; an export
of synthetic data says so inside the file."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

from ..planlab.replay import replay_plan
from ..planlab.repro import plan_hash

PLAN_SCHEMA = "brain-exchange-plan/1"
LOT_FIELDS = ("lot_id", "work_center", "day", "date", "sequence", "material",
              "quantity", "changeover_min", "start_min", "end_min")


def plan_to_exchange(factory, plan, cap_min: float, *, synthetic: bool,
                     cls: dict | None = None) -> dict:
    rep = replay_plan(factory, plan, cap_min)
    lots = []
    for t in sorted(rep["timeline"], key=lambda t: (t["day"], t["line"], t["pos"])):
        day_date = (plan.horizon_start + timedelta(days=t["day"])).date().isoformat()
        lots.append({"lot_id": f"{t['line']}-D{t['day']}-P{t['pos']}",
                     "work_center": t["line"], "day": t["day"], "date": day_date,
                     "sequence": t["pos"], "material": t["sku"],
                     "quantity": round(t["qty"], 6),
                     "changeover_min": round(t["changeover_min"], 4),
                     "start_min": round(t["start_min"], 4),
                     "end_min": round(t["end_min"], 4)})
    b = plan.bucket
    return {"schema": PLAN_SCHEMA, "synthetic": bool(synthetic),
            "horizon_start": plan.horizon_start.isoformat(), "days": plan.days,
            "capacity_min_per_line_day": cap_min,
            "solver": {"bucket_status": b.status if b else None,
                       "status_consistency": b.status_consistency if b else None,
                       "sequencing_status": plan.seq_status,
                       "optimality_claim": "none: statuses are the solver's strings as returned"},
            "replay_findings": list(rep["findings"]),
            "kpis_replayed": rep["kpis"],
            "plan_hash": plan_hash(plan),
            "class": cls or {},
            "lots": lots}


def validate_plan_export(obj) -> list[str]:
    """Structural validation of a plan export. Returns problems ([] = valid)."""
    p: list[str] = []
    if not isinstance(obj, dict):
        return ["top level is not an object"]
    if obj.get("schema") != PLAN_SCHEMA:
        p.append(f"schema must be {PLAN_SCHEMA!r}")
    for k, t in (("synthetic", bool), ("horizon_start", str), ("days", int),
                 ("capacity_min_per_line_day", (int, float)), ("solver", dict),
                 ("kpis_replayed", dict), ("plan_hash", str), ("lots", list)):
        if k not in obj:
            p.append(f"missing {k}")
        elif not isinstance(obj[k], t) or (t is int and isinstance(obj[k], bool)):
            p.append(f"{k} has the wrong type")
    if isinstance(obj.get("solver"), dict) and "bucket_status" not in obj["solver"]:
        p.append("solver.bucket_status missing")
    for i, lot in enumerate(obj.get("lots") or []):
        if not isinstance(lot, dict):
            p.append(f"lots[{i}] is not an object")
            continue
        miss = [f for f in LOT_FIELDS if f not in lot]
        if miss:
            p.append(f"lots[{i}] missing {miss}")
            continue
        if not isinstance(lot["quantity"], (int, float)) or lot["quantity"] <= 0:
            p.append(f"lots[{i}].quantity must be a positive number")
        if lot["end_min"] < lot["start_min"]:
            p.append(f"lots[{i}] ends before it starts")
    return p


def work_orders_csv(export: dict) -> str:
    """Generic work-order CSV (FAKE/generic column names, not a real MES format)."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["WO_NO", "WORK_CENTER", "PLAN_DATE", "SEQ", "MATERIAL_NO", "QTY",
                "CHANGEOVER_MIN", "START_MIN", "END_MIN", "DATA_LABEL"])
    label = "SYNTHETIC" if export.get("synthetic") else "UNLABELLED"
    for lot in export["lots"]:
        w.writerow([lot["lot_id"], lot["work_center"], lot["date"], lot["sequence"],
                    lot["material"], lot["quantity"], lot["changeover_min"],
                    lot["start_min"], lot["end_min"], label])
    return buf.getvalue()
