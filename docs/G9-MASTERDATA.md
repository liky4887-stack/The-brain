# G9 own master-data layer (piece 1c)

Branch: feat/g9-own-masterdata (based on feat/g9-odoo-connector). New files only: `connectors/masterdata.py`, `tests/test_masterdata.py`, this doc, plus exports in `connectors/__init__.py`. No solver, weight, default or tolerance change; nothing in rolling/ imports the module.

## Why
Third-party ERPs (Odoo) are an optional adapter that needs an account. The planner must not depend on any of them. This is a store we own: stdlib `sqlite3` only, no server, no account, no third-party code, no licence to carry.

## What it is
- `MasterDataStore(path)`: a SQLite file holding the SAME tables and columns as `ingest.TABLES` (the CSV schema). Natural key per table (`KEY_COLS`). Schema id `brain-masterdata/1`; a file with another id is refused, never migrated silently.
- `upsert / delete / import_tables / import_csv_dir`: columns are checked against the schema (unknown table, unknown column, empty required value raise `MasterDataError`). `import_tables` is all-or-nothing. Values are stored as given; bad numbers and dates are reported as findings when the planner reads, exactly as for CSV.
- Change log: every insert/update/delete is recorded with before/after and a timestamp (injectable clock in tests). Re-importing identical data is a no-op and adds no history.
- `export_tables()`, `snapshot_hash()` (sha256 of the canonical export: equal hash = equal master data), rows keep first-insert order.
- `source().pull()` returns an `IngestReport` through the same tolerant loader as every other adapter; an empty store is a fatal finding, not an exception.
- `sink()` stores a validated plan as a DRAFT batch of plan lines (`push_plan` still refuses plans with solver or validator problems; nothing is stored then).

## What it replaces
The role of Odoo (or any ERP) as the system of record the planner reads from. The Odoo adapters stay as an optional import path and stay `needs_account = True`, field names unverified against a real Odoo version. Nothing was deleted.

## What is NOT claimed
- Not an ERP: no UI, no users, no locking beyond SQLite's file lock, no authentication.
- Tests use the existing synthetic plant fixture (as the other connector tests do) to prove the store reads back identically to the CSV source. No real plant data was loaded here; real data must come from the owner's plants or the licensed public datasets already in the repo.
- Not tested at scale (large plants, concurrent writers).
