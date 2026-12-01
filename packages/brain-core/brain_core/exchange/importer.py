"""Import generic exchange CSV files through the EXISTING tolerant loader.

Flow: read each exchange CSV, apply the field map to get engine table rows,
hand them to connectors.JsonTablesSource (which converts to the CSV schema
and runs ingest.load_csvs). Bad rows therefore become findings exactly as for
the native CSV schema. Unknown or missing files and columns are findings too;
nothing is silently guessed.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..connectors import JsonTablesSource
from ..ingest import Finding, IngestReport
from .fieldmap import FIELD_MAP

FIELD_MAP_VERSION = FIELD_MAP["version"]


@dataclass
class ImportResult:
    report: IngestReport
    tables: dict
    exchange_findings: list[Finding] = field(default_factory=list)

    @property
    def factory(self):
        return self.report.factory


def _read(path: Path, spec: dict, fname: str, fnd: list[Finding]) -> list[dict]:
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            cols = set(rd.fieldnames or [])
            miss = [c for c in spec["columns"] if c not in cols and c in spec.get("required", [])]
            if miss:
                fnd.append(Finding("error", "missing_column", fname, 0, f"missing columns {miss}"))
                return []
            rows = []
            for i, raw in enumerate(rd, 1):
                row = {dst: (raw.get(src) or "").strip()
                       for src, dst in spec["columns"].items() if src in cols}
                rows.append(row)
            return rows
    except (OSError, UnicodeDecodeError) as e:
        fnd.append(Finding("error", "unreadable", fname, 0, type(e).__name__))
        return []


REQUIRED = {
    "erp_materials.csv": ["MATERIAL_NO"],
    "erp_sales_orders.csv": ["SO_NO", "MATERIAL_NO", "DUE_DATE", "ORDER_QTY"],
    "erp_stock.csv": ["MATERIAL_NO", "SITE"],
    "mes_work_centers.csv": ["WORK_CENTER"],
    "mes_changeovers.csv": ["CHANGEOVER_GROUP", "FROM_CLASS", "TO_CLASS", "MINUTES"],
    "mes_routings.csv": ["MATERIAL_NO", "WORK_CENTER", "MIN_PER_UNIT"],
}


def import_exchange(directory: str | Path, field_map: dict | None = None) -> ImportResult:
    fm: dict[str, Any] = field_map or FIELD_MAP
    d = Path(directory)
    fnd: list[Finding] = []
    tables: dict[str, Any] = {"locations": [], "calendars": [], "calendarbuckets": []}
    routings: list[dict] = []
    for fname, spec in fm["files"].items():
        p = d / fname
        if not p.exists():
            fnd.append(Finding("warning", "file_absent", fname, 0, "file not found; table left empty"))
            continue
        spec = {**spec, "required": REQUIRED.get(fname, [])}
        rows = _read(p, spec, fname, fnd)
        if spec["table"] == "routings":
            routings = rows
        else:
            tables[spec["table"]] = rows
    # locations: distinct sites seen in the files (derived, not read)
    sites = sorted({r.get("location", "") for t in ("demands", "buffers", "resources")
                    for r in tables.get(t, []) if r.get("location")}
                   | {r.get("location", "") for r in routings if r.get("location")})
    tables["locations"] = [{"name": s} for s in sites]
    # routings -> operations + loads + produced material (qty 1 per unit)
    ops, loads, mats, seen = [], [], [], set()
    for r in routings:
        item, res = r.get("item", ""), r.get("resource", "")
        op = f"MAKE-{item}"
        if op not in seen:
            seen.add(op)
            ops.append({"name": op, "item": item, "location": r.get("location", ""),
                        "duration_per_min": r.get("duration_per_min", "")})
            mats.append({"operation": op, "item": item, "quantity": "1"})
        loads.append({"operation": op, "resource": res, "setup": r.get("setup", "")})
    tables["operations"], tables["operationloads"], tables["operationmaterials"] = ops, loads, mats
    rep = JsonTablesSource(tables=tables).pull()
    return ImportResult(report=rep, tables=tables, exchange_findings=fnd)
