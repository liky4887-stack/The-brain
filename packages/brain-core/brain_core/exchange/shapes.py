"""ERP-, MES-, SCADA- and CRM-SHAPED file definitions for brain-exchange/1.

Shapes only: invented generic column names, no vendor mapping, no live system.
`validate_exchange_dir` checks structure and returns findings; it rejects bad
files (error findings) and never repairs data. Files in the "planner" group
are consumed by import_exchange; files in the "validated_only" group are
checked for structure but NO engine function reads them (stated, not hidden)."""

from __future__ import annotations

import csv
import math
from datetime import datetime
from pathlib import Path

from ..ingest import Finding

# column -> kind: s string, n number >= 0, p probability 0..1, d ISO date/time, e enum
SHAPES: dict = {
    "erp_materials.csv": {"system": "ERP", "use": "planner", "key": ["MATERIAL_NO"], "required": {"MATERIAL_NO": "s"}},
    "erp_sales_orders.csv": {"system": "ERP", "use": "planner", "key": ["SO_NO"],
                             "required": {"SO_NO": "s", "MATERIAL_NO": "s", "DUE_DATE": "d", "ORDER_QTY": "n"}},
    "erp_stock.csv": {"system": "ERP", "use": "planner", "key": ["MATERIAL_NO", "SITE"],
                      "required": {"MATERIAL_NO": "s", "SITE": "s"}},
    "erp_purchase_orders.csv": {"system": "ERP", "use": "validated_only", "key": ["PO_NO"],
                                "required": {"PO_NO": "s", "MATERIAL_NO": "s", "QTY": "n", "ETA": "d"}},
    "mes_work_centers.csv": {"system": "MES", "use": "planner", "key": ["WORK_CENTER"], "required": {"WORK_CENTER": "s"}},
    "mes_changeovers.csv": {"system": "MES", "use": "planner", "key": ["CHANGEOVER_GROUP", "FROM_CLASS", "TO_CLASS"],
                            "required": {"CHANGEOVER_GROUP": "s", "FROM_CLASS": "s", "TO_CLASS": "s", "MINUTES": "n"}},
    "mes_routings.csv": {"system": "MES", "use": "planner", "key": ["MATERIAL_NO", "WORK_CENTER"],
                         "required": {"MATERIAL_NO": "s", "WORK_CENTER": "s", "MIN_PER_UNIT": "n"}},
    "scada_line_events.csv": {"system": "SCADA", "use": "validated_only", "key": ["TS", "WORK_CENTER"],
                              "required": {"TS": "d", "WORK_CENTER": "s", "EVENT": "e:RUN|STOP|FAULT"}},
    "scada_tag_readings.csv": {"system": "SCADA", "use": "validated_only", "key": ["TS", "TAG"],
                               "required": {"TS": "d", "TAG": "s", "VALUE": "f"}},
    "crm_opportunities.csv": {"system": "CRM", "use": "validated_only", "key": ["OPP_NO"],
                              "required": {"OPP_NO": "s", "MATERIAL_NO": "s", "EXPECTED_QTY": "n",
                                           "EXPECTED_DATE": "d", "STAGE": "e:LEAD|QUOTE|WON|LOST",
                                           "PROBABILITY": "p"}},
}


def _check(kind: str, v: str):
    """Return an error text or None."""
    if kind == "s":
        return None if v.strip() else "empty"
    if kind in ("n", "p", "f"):
        try:
            x = float(v)
        except ValueError:
            return "not a number"
        if not math.isfinite(x):
            return "not finite"
        if kind == "n" and x < 0:
            return "negative"
        if kind == "p" and not 0.0 <= x <= 1.0:
            return "outside 0..1"
        return None
    if kind == "d":
        try:
            datetime.fromisoformat(v.strip())
            return None
        except ValueError:
            return "not an ISO date/time"
    if kind.startswith("e:"):
        return None if v.strip() in kind[2:].split("|") else f"not one of {kind[2:]}"
    return "unknown rule"


def validate_exchange_dir(directory: str | Path) -> list[Finding]:
    d = Path(directory)
    out: list[Finding] = []
    for name, shape in SHAPES.items():
        p = d / name
        if not p.exists():
            out.append(Finding("warning", "file_absent", name, 0, f"{shape['system']} file not found"))
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            out.append(Finding("error", "unreadable", name, 0, type(e).__name__))
            continue
        rows = list(csv.DictReader(text.splitlines()))
        header = csv.reader(text.splitlines()).__next__() if text.strip() else []
        missing = [c for c in shape["required"] if c not in header]
        if missing:
            out.append(Finding("error", "missing_column", name, 0, f"missing columns {missing}; file rejected"))
            continue
        if not rows:
            out.append(Finding("warning", "empty_file", name, 0, "header only, no rows"))
        seen: set = set()
        for i, r in enumerate(rows, 1):
            bad = False
            for col, kind in shape["required"].items():
                err = _check(kind, r.get(col) or "")
                if err:
                    out.append(Finding("error", "bad_value", name, i, f"{col}: {err}"))
                    bad = True
            if not bad:
                k = tuple(r[c] for c in shape["key"])
                if k in seen:
                    out.append(Finding("error", "duplicate_key", name, i, f"key {k} repeated"))
                seen.add(k)
    known = set(SHAPES) | {"README.txt"}
    for f in sorted(d.iterdir()) if d.exists() else []:
        if f.name not in known:
            out.append(Finding("warning", "unknown_file", f.name, 0, "not part of brain-exchange/1; ignored"))
    return out


def has_errors(findings: list[Finding]) -> bool:
    return any(f.severity == "error" for f in findings)
