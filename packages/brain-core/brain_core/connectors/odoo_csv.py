"""Odoo CSV export adapter: reads a directory of Odoo 17.0 import-compatible
CSV exports (one file per model, technical field names as headers, the shape
Odoo's own export produces when "I want to update data" is checked) and maps
them into the canonical schema via odoo_map.rows_to_tables.

Header normalization: a many2one column exported as external ID
("product_id/id") is treated like its name column ("product_id"); the value
is used as the identifier either way. Extra columns are ignored.

needs_account = True: a real Odoo export needs an account. Tested on
synthetic files in the real layout only; no live Odoo was contacted."""

from __future__ import annotations

import csv
import io
import tempfile
from pathlib import Path

from ..ingest import Finding, IngestReport, load_csvs
from .json_tables import tables_to_csv_dir
from .odoo_map import MODEL_FIELDS, MODEL_FILES, rows_to_tables


def _read_model_csv(path: Path, model: str,
                    findings: list[Finding]) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if reader.fieldnames is None:
        findings.append(Finding("error", "empty-file", model, 0,
                                "no header row"))
        return []
    wanted = set(MODEL_FIELDS[model])
    # "product_id/id" (external ID export) reads as "product_id"
    headers = {h: h.split("/", 1)[0] if isinstance(h, str) else h
               for h in reader.fieldnames if h is not None}
    rows: list[dict[str, str]] = []
    for raw in reader:
        row: dict[str, str] = {}
        for key, value in raw.items():
            if key is None:
                continue
            col = headers.get(key, key)
            if col in wanted:
                row[col] = "" if value is None else str(value)
        rows.append(row)
    return rows


class OdooCsvSource:
    """Directory of Odoo 17.0 model CSV exports -> IngestReport."""

    needs_account = True

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.name = f"odoo-csv:{self.directory.name}"

    def pull(self) -> IngestReport:
        findings: list[Finding] = []
        rows: dict[str, list[dict[str, str]]] = {}
        found = 0
        for model, fname in MODEL_FILES.items():
            path = self.directory / fname
            if not path.exists():
                continue
            found += 1
            try:
                rows[model] = _read_model_csv(path, model, findings)
            except OSError as e:
                findings.append(Finding("error", "unreadable", model, 0,
                                        type(e).__name__))
        if not found:
            return IngestReport(factory=None, findings=[Finding(
                "error", "no-odoo-files", "all", 0,
                f"no Odoo model CSVs in {self.directory}")]).finalize()
        tables, map_findings = rows_to_tables(rows)
        with tempfile.TemporaryDirectory() as d:
            tables_to_csv_dir(tables, Path(d), findings)
            rep = load_csvs(d)
        rep.findings = findings + map_findings + rep.findings
        return rep.finalize()
