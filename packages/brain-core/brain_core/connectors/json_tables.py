"""Generic JSON tables adapter: {"<table>": [ {col: value, ...}, ... ]}
with the same table and column names as ingest.TABLES (the CSV schema).
It is converted to the CSV schema and read by the SAME tolerant loader, so
bad rows become findings exactly as for CSV.

NOT an Odoo/SAP field mapping: real ERP field names were not verified
(needs account: not tested live)."""

from __future__ import annotations

import csv
import json
import tempfile
from pathlib import Path

from ..ingest import TABLES, Finding, IngestReport, load_csvs


def tables_to_csv_dir(tables: dict, directory: Path,
                      findings: list[Finding]) -> None:
    for table, (fname, required, optional) in TABLES.items():
        rows = tables.get(table, [])
        if not isinstance(rows, list):
            findings.append(Finding("error", "bad_table", table, 0,
                                    "table value is not a list"))
            rows = []
        header = list(required) + list(optional)
        with open(directory / fname, "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            for r in rows:
                if not isinstance(r, dict):
                    findings.append(Finding("error", "bad_row", table, 0,
                                            "row is not an object"))
                    continue
                w.writerow(["" if r.get(c) is None else str(r.get(c))
                            for c in header])


class JsonTablesSource:
    needs_account = False

    def __init__(self, path: str | Path | None = None,
                 tables: dict | None = None):
        if (path is None) == (tables is None):
            raise ValueError("give exactly one of path or tables")
        self.path = Path(path) if path is not None else None
        self.tables = tables
        self.name = f"json-tables:{Path(path).name if path is not None else 'inline'}"

    def pull(self) -> IngestReport:
        pre: list[Finding] = []
        try:
            if self.tables is not None:
                tables = self.tables
            else:
                assert self.path is not None
                tables = json.loads(self.path.read_text())
        except (OSError, ValueError) as e:
            rep = IngestReport(factory=None, findings=[Finding(
                "error", "unreadable", "all", 0, f"{type(e).__name__}")])
            return rep.finalize()
        if not isinstance(tables, dict):
            return IngestReport(factory=None, findings=[Finding(
                "error", "bad_json", "all", 0,
                "top level is not an object")]).finalize()
        with tempfile.TemporaryDirectory() as d:
            tables_to_csv_dir(tables, Path(d), pre)
            rep = load_csvs(d)
        rep.findings = pre + rep.findings
        return rep.finalize()
