# Exchange schema brain-exchange/1 (generic; FAKE samples only)

Nothing here was verified against Odoo, SAP or any MES, and nothing ran against a live system.
Column names are invented generic names. Raw-material consumption/BOM is not in this schema.

## Import (CSV, UTF-8, header row) -> engine tables, via the existing tolerant loader

| File | Columns (required first) | Engine table |
|---|---|---|
| erp_materials.csv | MATERIAL_NO; DESCRIPTION, UOM, STD_COST | items |
| erp_sales_orders.csv | SO_NO, MATERIAL_NO, DUE_DATE (ISO date), ORDER_QTY; SITE, PRIO | demands |
| erp_stock.csv | MATERIAL_NO, SITE; ON_HAND_QTY, SAFETY_QTY | buffers |
| mes_work_centers.csv | WORK_CENTER; SITE, EFFICIENCY, CHANGEOVER_GROUP | resources |
| mes_changeovers.csv | CHANGEOVER_GROUP, FROM_CLASS, TO_CLASS, MINUTES | setuprules |
| mes_routings.csv | MATERIAL_NO, WORK_CENTER, MIN_PER_UNIT; SETUP_CLASS, SITE | operations + loads (one operation per material, produces 1 unit) |

Mapping is `exchange/fieldmap.py`. Locations are derived from the SITE values. Bad rows become findings
exactly as for the native CSV schema (skipped, never coerced); a missing file is a warning and its
table stays empty.

## Export `brain-exchange-plan/1` (JSON) and work-order CSV

JSON keys: `schema`, `synthetic` (bool, copied from the caller), `horizon_start`, `days`,
`capacity_min_per_line_day`, `solver` (statuses as returned, `optimality_claim: "none..."`),
`replay_findings`, `kpis_replayed`, `plan_hash`, `class`, `lots[]` (`lot_id, work_center, day, date,
sequence, material, quantity, changeover_min, start_min, end_min`). `validate_plan_export` checks structure
(types, required keys, positive quantity, end >= start). CSV columns: WO_NO, WORK_CENTER, PLAN_DATE, SEQ,
MATERIAL_NO, QTY, CHANGEOVER_MIN, START_MIN, END_MIN, DATA_LABEL (SYNTHETIC for synthetic data).
Start/end minutes come from the replay of the returned sequence; they are not BOM-aware.

## Shapes for ERP, MES, SCADA and CRM (branch feat/exchange-schema)

`exchange/shapes.py` defines generic column rules for 10 files and `validate_exchange_dir` returns findings (errors reject a file/row; nothing is repaired).
New fake sample files: `erp_purchase_orders.csv`, `scada_line_events.csv` (TS, WORK_CENTER, EVENT RUN|STOP|FAULT), `scada_tag_readings.csv`,
`crm_opportunities.csv` (STAGE LEAD|QUOTE|WON|LOST, PROBABILITY 0..1). These four are VALIDATED ONLY: no engine function reads them (downtime is not
supported by the engine, so SCADA stop events are not used for planning). Invented column names; no vendor mapping; no live system; synthetic data.
Checks: required columns, number/probability/date/enum types, duplicate keys, empty and unknown files.
