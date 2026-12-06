"""frePPLe Community CSV-folder importer (G9 piece 1d).

frePPLe (MIT, Community Edition; see docs/G9-OPEN-BASE-EVALUATION.md) reads
and writes a folder of CSV files named after the data object (item.csv,
demand.csv, operationresource.csv, ...), first line = field names, UTF-8,
delimiter comma or semicolon (doc/integration-guide/csv-files.rst in the
frePPLe repo). Field names below were read from freppledb/input/models/*.py
on 2026-12-06. No frePPLe code is used or copied: only the documented file
layout. No running frePPLe was contacted; tested on hand-written files in
that layout (needs_account = False: a local folder).

Mapping (documented, not silent):
- location(name, description), item(name, description, cost, uom -> unit)
- resource(name, location, maximum, efficiency %, setupmatrix,
  maximum_calendar): efficiency is a PERCENT in frePPLe, canonical is a
  fraction, so value / 100.
- operation(name, item, location, duration, duration_per, sizeminimum, cost):
  durations are timedelta text in frePPLe, canonical is minutes.
- operationresource(operation, resource, quantity, setup) -> operationloads
- operationmaterial(operation, item, quantity) -> operationmaterials (sign
  kept: frePPLe consumption is negative, production positive).
- buffer(item, location, onhand, minimum, maximum), demand(name, item,
  location, due, quantity, priority)
- setuprule(setupmatrix, fromsetup, tosetup, duration, cost) -> setuprules
  (duration -> minutes)
- calendar(name, defaultvalue), calendarbucket(calendar, startdate, enddate,
  value)

Duration text accepted (Django parse_duration forms, the parser frePPLe's
UI uses; INFERRED to be the same in the folder import, not verified):
"[D ][[HH:]MM:]SS[.ffffff]", ISO 8601 "P1DT2H3M4S"/"PT90M", and a bare
number = seconds. Spreadsheet (.xlsx) imports and frePPLe's
excel_duration_in_days setting are NOT supported (xlsx is ignored).

Not mapped, reported as one warning finding per file/column present:
operation types, sizemultiple/sizemaximum, fence/posttime, effectivity
dates, skills, item suppliers/distribution, customers.
"""

from __future__ import annotations

import csv
import io
import re
import tempfile
from pathlib import Path

from ..ingest import Finding, IngestReport, load_csvs
from .json_tables import tables_to_csv_dir

_STD = re.compile(
    r"^(?:(?P<days>-?\d+) (?:days?, )?)?(?P<sign>-?)"
    r"(?:(?:(?P<hours>\d+):)(?=\d+:\d+))?(?:(?P<minutes>\d+):)?"
    r"(?P<seconds>\d+)(?:[.,](?P<micro>\d{1,6})\d{0,6})?$")
_ISO = re.compile(
    r"^(?P<sign>[-+]?)P(?:(?P<days>\d+(?:[.,]\d+)?)D)?"
    r"(?:T(?:(?P<hours>\d+(?:[.,]\d+)?)H)?(?:(?P<minutes>\d+(?:[.,]\d+)?)M)?"
    r"(?:(?P<seconds>\d+(?:[.,]\d+)?)S)?)?$")


def duration_seconds(text: str) -> float:
    """frePPLe/Django duration text -> seconds. ValueError when unparseable."""
    t = str(text).strip()
    m = _STD.match(t)
    if m:
        g = m.groupdict()
        secs: float = (int(g["days"] or 0) * 86400 + int(g["hours"] or 0) * 3600
                + int(g["minutes"] or 0) * 60 + int(g["seconds"]))
        if g["micro"]:
            secs += float("0." + g["micro"])
        return -secs if g["sign"] == "-" else float(secs)
    m = _ISO.match(t)
    if m and t not in ("P", "-P", "+P") and not t.endswith("T"):
        g = m.groupdict()
        f = {k: float((v or "0").replace(",", ".")) for k, v in g.items()
             if k != "sign"}
        secs = f["days"] * 86400 + f["hours"] * 3600 + f["minutes"] * 60 \
            + f["seconds"]
        return -secs if g["sign"] == "-" else secs
    raise ValueError(f"not a duration: {text!r}")


def _minutes(raw: str, table: str, row: int, col: str,
             findings: list[Finding]) -> str | None:
    if not raw.strip():
        return None
    try:
        return repr(duration_seconds(raw) / 60.0)
    except ValueError:
        findings.append(Finding("error", "bad-duration", table, row,
                                f"column {col!r}: {raw!r} is not a duration"))
        return None


def _read(path: Path, findings: list[Finding], table: str) -> list[dict]:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        findings.append(Finding("error", "unreadable", table, 0,
                                type(e).__name__))
        return []
    head = text.splitlines()[0] if text.strip() else ""
    delim = ";" if head.count(";") > head.count(",") else ","
    rows = list(csv.DictReader(io.StringIO(text, newline=""),
                               delimiter=delim))
    return [{k.strip(): (v or "").strip() for k, v in r.items()
             if isinstance(k, str)} for r in rows]


def _find(directory: Path, obj: str) -> Path | None:
    """obj.csv, else the first obj.<anything>.csv (frePPLe allows parts)."""
    p = directory / f"{obj}.csv"
    if p.exists():
        return p
    parts = sorted(directory.glob(f"{obj}.*.csv"))
    return parts[0] if parts else None


# columns we know exist in frePPLe but cannot map (warn once if present)
_UNMAPPED = {
    "operation": ("type", "sizemultiple", "sizemaximum", "fence", "posttime",
                  "effective_start", "effective_end", "owner"),
    "operationresource": ("skill", "effective_start", "effective_end"),
    "operationmaterial": ("quantity_fixed", "effective_start",
                          "effective_end", "offset"),
}


def frepple_rows_to_tables(files: dict[str, list[dict]]
                           ) -> tuple[dict, list[Finding]]:
    f: list[Finding] = []
    out: dict[str, list[dict[str, str]]] = {}

    def need(obj: str, i: int, r: dict, *cols: str) -> bool:
        miss = [c for c in cols if not r.get(c)]
        if miss:
            f.append(Finding("error", "missing-field", obj, i,
                             f"empty {miss}"))
        return not miss

    def num(obj: str, i: int, r: dict, col: str) -> str | None:
        raw = r.get(col, "")
        if not raw:
            return None
        try:
            return repr(float(raw))
        except ValueError:
            f.append(Finding("error", "bad-number", obj, i,
                             f"column {col!r}: {raw!r} is not a number"))
            return None

    def put(row: dict, key: str, val: str | None) -> None:
        if val is not None:
            row[key] = val

    out["locations"] = []
    for i, r in enumerate(files.get("location", []), 1):
        if need("location", i, r, "name"):
            out["locations"].append({"name": r["name"],
                                     "description": r.get("description", "")})
    out["items"] = []
    for i, r in enumerate(files.get("item", []), 1):
        if not need("item", i, r, "name"):
            continue
        row = {"name": r["name"], "description": r.get("description", "")}
        put(row, "cost", num("item", i, r, "cost"))
        if r.get("uom"):
            row["unit"] = r["uom"]
        out["items"].append(row)
    out["resources"] = []
    for i, r in enumerate(files.get("resource", []), 1):
        if not need("resource", i, r, "name"):
            continue
        row = {"name": r["name"]}
        for src, dst in (("location", "location"),
                         ("setupmatrix", "setupmatrix"),
                         ("maximum_calendar", "maximum_calendar")):
            if r.get(src):
                row[dst] = r[src]
        put(row, "maximum", num("resource", i, r, "maximum"))
        eff = num("resource", i, r, "efficiency")
        if eff is not None:
            row["efficiency"] = repr(float(eff) / 100.0)   # percent -> fraction
        out["resources"].append(row)
    out["operations"] = []
    for i, r in enumerate(files.get("operation", []), 1):
        if not need("operation", i, r, "name"):
            continue
        row = {"name": r["name"]}
        for c in ("item", "location"):
            if r.get(c):
                row[c] = r[c]
        put(row, "duration_min", _minutes(r.get("duration", ""),
                                          "operation", i, "duration", f))
        put(row, "duration_per_min", _minutes(r.get("duration_per", ""),
                                              "operation", i, "duration_per",
                                              f))
        put(row, "size_minimum", num("operation", i, r, "sizeminimum"))
        put(row, "cost", num("operation", i, r, "cost"))
        out["operations"].append(row)
    out["operationloads"] = []
    for i, r in enumerate(files.get("operationresource", []), 1):
        if not need("operationresource", i, r, "operation", "resource"):
            continue
        row = {"operation": r["operation"], "resource": r["resource"]}
        put(row, "quantity", num("operationresource", i, r, "quantity"))
        if r.get("setup"):
            row["setup"] = r["setup"]
        out["operationloads"].append(row)
    out["operationmaterials"] = []
    for i, r in enumerate(files.get("operationmaterial", []), 1):
        if not need("operationmaterial", i, r, "operation", "item",
                    "quantity"):
            continue
        q = num("operationmaterial", i, r, "quantity")
        if q is not None:
            out["operationmaterials"].append(
                {"operation": r["operation"], "item": r["item"],
                 "quantity": q})
    out["buffers"] = []
    for i, r in enumerate(files.get("buffer", []), 1):
        if not need("buffer", i, r, "item", "location"):
            continue
        row = {"item": r["item"], "location": r["location"]}
        for c in ("onhand", "minimum", "maximum"):
            put(row, c, num("buffer", i, r, c))
        out["buffers"].append(row)
    out["demands"] = []
    for i, r in enumerate(files.get("demand", []), 1):
        if not need("demand", i, r, "name", "item", "due", "quantity"):
            continue
        row = {"name": r["name"], "item": r["item"], "due": r["due"]}
        put(row, "quantity", num("demand", i, r, "quantity"))
        if "quantity" not in row:
            continue
        if r.get("location"):
            row["location"] = r["location"]
        put(row, "priority", num("demand", i, r, "priority"))
        out["demands"].append(row)
    out["setuprules"] = []
    for i, r in enumerate(files.get("setuprule", []), 1):
        if not need("setuprule", i, r, "setupmatrix", "fromsetup",
                    "tosetup"):
            continue
        dur = _minutes(r.get("duration", ""), "setuprule", i, "duration", f)
        if dur is None:
            f.append(Finding("error", "missing-field", "setuprule", i,
                             "no usable duration"))
            continue
        row = {"matrix": r["setupmatrix"], "fromsetup": r["fromsetup"],
               "tosetup": r["tosetup"], "duration_min": dur}
        put(row, "cost", num("setuprule", i, r, "cost"))
        out["setuprules"].append(row)
    out["calendars"] = []
    for i, r in enumerate(files.get("calendar", []), 1):
        if need("calendar", i, r, "name"):
            row = {"name": r["name"]}
            put(row, "default_value", num("calendar", i, r, "defaultvalue"))
            out["calendars"].append(row)
    out["calendarbuckets"] = []
    for i, r in enumerate(files.get("calendarbucket", []), 1):
        if need("calendarbucket", i, r, "calendar", "startdate", "enddate",
                "value"):
            v = num("calendarbucket", i, r, "value")
            if v is not None:
                out["calendarbuckets"].append(
                    {"calendar": r["calendar"], "start": r["startdate"],
                     "end": r["enddate"], "value": v})
    for obj, cols in _UNMAPPED.items():
        present = [c for c in cols if any(c in r for r in files.get(obj, []))]
        if present:
            f.append(Finding("warning", "unmapped-columns", obj, 0,
                             f"not mapped: {present}"))
    return out, f


FILES = ("location", "item", "resource", "operation", "operationresource",
         "operationmaterial", "buffer", "demand", "setuprule", "calendar",
         "calendarbucket")


class FrepplePlanCsvSource:
    """frePPLe-layout CSV folder -> IngestReport (same tolerant loader)."""

    needs_account = False

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.name = f"frepple-csv:{self.directory.name}"

    def pull(self) -> IngestReport:
        findings: list[Finding] = []
        files: dict[str, list[dict]] = {}
        for obj in FILES:
            p = _find(self.directory, obj)
            if p is not None:
                files[obj] = _read(p, findings, obj)
        if not files:
            return IngestReport(factory=None, findings=[Finding(
                "error", "no-frepple-files", "all", 0,
                f"no frePPLe CSV files in {self.directory}")]).finalize()
        tables, mf = frepple_rows_to_tables(files)
        with tempfile.TemporaryDirectory() as d:
            tables_to_csv_dir(tables, Path(d), findings)
            rep = load_csvs(d)
        rep.findings = findings + mf + rep.findings
        return rep.finalize()
