"""CSV directory adapter: wraps the existing ingest (load_csvs) and writes
a plan-lines CSV. Local files only; no account."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from ..ingest import IngestReport, load_csvs
from .base import PlanLine, PushReceipt


class CsvDirSource:
    needs_account = False

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.name = f"csv-dir:{self.directory.name}"

    def pull(self) -> IngestReport:
        return load_csvs(self.directory)


class CsvDirSink:
    needs_account = False
    HEADER = ["item", "resource", "start_date", "quantity", "sequence"]

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.name = f"csv-file:{self.path.name}"

    def push(self, lines: list[PlanLine]) -> PushReceipt:
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(self.HEADER)
        for ln in lines:
            w.writerow([ln.item, ln.resource, ln.start_date,
                        repr(ln.quantity), ln.sequence])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(buf.getvalue())
        return PushReceipt(self.name, len(lines), str(self.path))
