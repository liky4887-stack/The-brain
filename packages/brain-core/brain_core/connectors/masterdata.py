"""Own master-data layer (G9 piece 1c): a small, fully owned store for the
planner's master data, replacing the need for any third-party ERP as the
source of the canonical tables.

What it is: a SQLite file (stdlib sqlite3, public-domain engine, no server,
no account, no third-party code) holding the SAME tables and column names as
ingest.TABLES (the CSV schema). Rows are keyed by a natural key per table.
Rows keep first-insert order (updates keep the row's place), so the
export is deterministic and equals the import order. Every change is appended to a change log, so history is auditable.

What it is not: not an ERP, no UI, no multi-user locking, no auth. One writer
at a time (SQLite file lock). Nothing here talks to a network.

The planner reads it through MasterDataStore.source().pull(), which goes
through the SAME tolerant loader as every other adapter: bad rows become
findings, never silent coercion. Validated plans go out through
MasterDataStore.sink() (stored as DRAFT plan lines; push_plan still refuses
plans the independent validator rejects).

Schema id: "brain-masterdata/1" (stored in the meta table; a file with a
different id is refused, never silently migrated).
"""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from ..ingest import TABLES, Finding, IngestReport, load_csvs
from .base import PlanLine, PushReceipt
from .json_tables import tables_to_csv_dir

SCHEMA_ID = "brain-masterdata/1"

# natural key per table (columns of ingest.TABLES that identify a row)
KEY_COLS: dict[str, tuple[str, ...]] = {
    "locations": ("name",),
    "calendars": ("name",),
    "calendarbuckets": ("calendar", "start", "end"),
    "items": ("name",),
    "resources": ("name",),
    "setuprules": ("matrix", "fromsetup", "tosetup"),
    "operations": ("name",),
    "operationloads": ("operation", "resource"),
    "operationmaterials": ("operation", "item"),
    "buffers": ("item", "location"),
    "demands": ("name",),
}

_SEP = "\x1f"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MasterDataError(ValueError):
    """A row or table name the schema does not allow (nothing written)."""


class MasterDataStore:
    """SQLite-backed master data in the canonical (ingest.TABLES) schema."""

    needs_account = False

    def __init__(self, path: str | Path = ":memory:",
                 clock: Callable[[], str] = _utc_now):
        self.path = str(path)
        self._clock = clock
        self._db = sqlite3.connect(self.path)
        self._db.execute("PRAGMA foreign_keys=ON")
        self._init()

    # -- setup ---------------------------------------------------------
    def _init(self) -> None:
        db = self._db
        db.execute("CREATE TABLE IF NOT EXISTS meta"
                   "(k TEXT PRIMARY KEY, v TEXT NOT NULL)")
        row = db.execute("SELECT v FROM meta WHERE k='schema'").fetchone()
        if row is None:
            db.execute("INSERT INTO meta VALUES('schema', ?)", (SCHEMA_ID,))
        elif row[0] != SCHEMA_ID:
            raise MasterDataError(
                f"schema {row[0]!r} is not {SCHEMA_ID!r}; no auto-migration")
        db.execute("CREATE TABLE IF NOT EXISTS rows("
                   "tbl TEXT NOT NULL, key TEXT NOT NULL, data TEXT NOT NULL,"
                   "PRIMARY KEY(tbl, key))")
        db.execute("CREATE TABLE IF NOT EXISTS changelog("
                   "id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,"
                   "tbl TEXT NOT NULL, key TEXT NOT NULL, op TEXT NOT NULL,"
                   "before TEXT, after TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS plan_lines("
                   "id INTEGER PRIMARY KEY AUTOINCREMENT, batch INTEGER NOT NULL,"
                   "item TEXT NOT NULL, resource TEXT NOT NULL,"
                   "start_date TEXT NOT NULL, quantity REAL NOT NULL,"
                   "sequence INTEGER NOT NULL, status TEXT NOT NULL)")
        db.commit()

    def close(self) -> None:
        self._db.close()

    # -- validation ----------------------------------------------------
    @staticmethod
    def _columns(table: str) -> list[str]:
        if table not in TABLES:
            raise MasterDataError(f"unknown table {table!r}")
        _, required, optional = TABLES[table]
        return list(required) + list(optional)

    def _clean(self, table: str, row: dict) -> tuple[str, dict[str, str]]:
        cols = self._columns(table)
        if not isinstance(row, dict):
            raise MasterDataError(f"{table}: row is not an object")
        extra = sorted(set(row) - set(cols))
        if extra:
            raise MasterDataError(f"{table}: unknown column(s) {extra}")
        clean = {c: ("" if row.get(c) is None else str(row[c])) for c in cols
                 if c in row}
        for c in TABLES[table][1]:
            if not clean.get(c, "").strip():
                raise MasterDataError(f"{table}: required column {c!r} empty")
        key = _SEP.join(clean[c] for c in KEY_COLS[table])
        return key, clean

    # -- writes (each change logged) ------------------------------------
    def upsert(self, table: str, row: dict) -> str:
        """Insert or replace one row; returns 'insert', 'update' or 'noop'.
        Strings are stored as given: values are not coerced here (the
        tolerant loader reports bad numbers/dates when the planner reads)."""
        key, clean = self._clean(table, row)
        data = json.dumps(clean, sort_keys=True, separators=(",", ":"))
        old = self._db.execute("SELECT data FROM rows WHERE tbl=? AND key=?",
                               (table, key)).fetchone()
        if old is not None and old[0] == data:
            return "noop"
        op = "insert" if old is None else "update"
        self._db.execute("INSERT INTO rows VALUES(?,?,?) ON CONFLICT(tbl,key)"
                         " DO UPDATE SET data=excluded.data",
                         (table, key, data))
        self._db.execute("INSERT INTO changelog(ts,tbl,key,op,before,after)"
                         " VALUES(?,?,?,?,?,?)",
                         (self._clock(), table, key, op,
                          old[0] if old else None, data))
        self._db.commit()
        return op

    def delete(self, table: str, **key: str) -> bool:
        cols = KEY_COLS.get(table)
        if cols is None:
            raise MasterDataError(f"unknown table {table!r}")
        if set(key) != set(cols):
            raise MasterDataError(f"{table}: key columns are {list(cols)}")
        k = _SEP.join(str(key[c]) for c in cols)
        old = self._db.execute("SELECT data FROM rows WHERE tbl=? AND key=?",
                               (table, k)).fetchone()
        if old is None:
            return False
        self._db.execute("DELETE FROM rows WHERE tbl=? AND key=?", (table, k))
        self._db.execute("INSERT INTO changelog(ts,tbl,key,op,before,after)"
                         " VALUES(?,?,?,'delete',?,NULL)",
                         (self._clock(), table, k, old[0]))
        self._db.commit()
        return True

    def import_tables(self, tables: dict) -> dict[str, int]:
        """Upsert {table: [row, ...]}. All-or-nothing: every row is checked
        first; on any MasterDataError nothing is written."""
        staged: list[tuple[str, dict]] = []
        for table, rows in tables.items():
            if not isinstance(rows, list):
                raise MasterDataError(f"{table}: value is not a list")
            for r in rows:
                self._clean(table, r)
                staged.append((table, r))
        counts = {"insert": 0, "update": 0, "noop": 0}
        for table, r in staged:
            counts[self.upsert(table, r)] += 1
        return counts

    def import_csv_dir(self, directory: str | Path) -> dict[str, int]:
        """Import a directory in the canonical CSV schema (same files the
        CsvDirSource reads). Missing files are skipped."""
        d = Path(directory)
        tables: dict[str, list[dict[str, str]]] = {}
        for table, (fname, _req, _opt) in TABLES.items():
            p = d / fname
            if not p.exists():
                continue
            with open(p, newline="", encoding="utf-8-sig") as fh:
                tables[table] = [
                    {k: (v or "") for k, v in r.items() if k is not None}
                    for r in csv.DictReader(fh)]
        return self.import_tables(tables)

    # -- reads ----------------------------------------------------------
    def export_tables(self) -> dict[str, list[dict[str, str]]]:
        out: dict[str, list[dict[str, str]]] = {t: [] for t in TABLES}
        for tbl, data in self._db.execute(
                "SELECT tbl, data FROM rows ORDER BY rowid"):
            out[tbl].append(json.loads(data))
        return out

    def snapshot_hash(self) -> str:
        """sha256 of the canonical export: equal hash = equal master data."""
        blob = json.dumps(self.export_tables(), sort_keys=True,
                          separators=(",", ":")).encode()
        return hashlib.sha256(blob).hexdigest()

    def history(self, table: str | None = None) -> list[dict]:
        q = "SELECT id,ts,tbl,key,op,before,after FROM changelog"
        args: tuple = ()
        if table is not None:
            q += " WHERE tbl=?"
            args = (table,)
        q += " ORDER BY id"
        return [dict(zip(("id", "ts", "table", "key", "op", "before",
                          "after"), r))
                for r in self._db.execute(q, args)]

    def plan_lines(self, batch: int | None = None) -> list[PlanLine]:
        q = ("SELECT item,resource,start_date,quantity,sequence FROM"
             " plan_lines")
        args: tuple = ()
        if batch is not None:
            q += " WHERE batch=?"
            args = (batch,)
        q += " ORDER BY id"
        return [PlanLine(*r) for r in self._db.execute(q, args)]

    # -- connector faces -------------------------------------------------
    def source(self) -> "MasterDataSource":
        return MasterDataSource(self)

    def sink(self) -> "MasterDataSink":
        return MasterDataSink(self)


class MasterDataSource:
    needs_account = False

    def __init__(self, store: MasterDataStore):
        self.store = store
        self.name = f"masterdata:{Path(store.path).name}"

    def pull(self) -> IngestReport:
        tables = self.store.export_tables()
        if not any(tables.values()):
            return IngestReport(factory=None, findings=[Finding(
                "error", "empty-store", "all", 0,
                "master-data store has no rows")]).finalize()
        findings: list[Finding] = []
        with tempfile.TemporaryDirectory() as d:
            tables_to_csv_dir(tables, Path(d), findings)
            rep = load_csvs(d)
        rep.findings = findings + rep.findings
        return rep.finalize()


class MasterDataSink:
    """Stores validated plan lines as one DRAFT batch (never overwrites an
    earlier batch). Reached through push_plan like every other sink."""

    needs_account = False

    def __init__(self, store: MasterDataStore):
        self.store = store
        self.name = f"masterdata-plan:{Path(store.path).name}"

    def push(self, lines: list[PlanLine]) -> PushReceipt:
        db = self.store._db
        row = db.execute("SELECT COALESCE(MAX(batch),0)+1 FROM plan_lines"
                         ).fetchone()
        batch = int(row[0])
        db.executemany(
            "INSERT INTO plan_lines(batch,item,resource,start_date,"
            "quantity,sequence,status) VALUES(?,?,?,?,?,?,'draft')",
            [(batch, ln.item, ln.resource, ln.start_date, ln.quantity,
              ln.sequence) for ln in lines])
        db.commit()
        return PushReceipt(self.name, len(lines), f"batch {batch} (draft)")
