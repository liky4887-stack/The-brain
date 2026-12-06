# Open-source base evaluation and per-source licence table

Date: 2026-12-06. Documentation only; no code from any listed project was copied or vendored. "Measured" = read from the project's own repo/docs on this date (shallow clones of default branches). Product stays proprietary, so copyleft (GPL/AGPL) sources are excluded as code or schema sources.

## Licence per source
| Source | Licence (where read) | OK for a proprietary product? | Use |
|---|---|---|---|
| frePPLe Community (github.com/frePPLe/frepple) | MIT; `COPYING` states dual licence, MIT for the community edition, Enterprise is proprietary and NOT in the repo; docs https://frepple.com/docs/current/license.html ; release notes (doc/release-notes.rst) record the change from AGPL to MIT at v8 | Yes, with copyright + MIT notice kept in anything copied. Older AGPL versions (< v8) are NOT OK: never copy from them | schema reference, concepts, optional importer. Not a runtime dependency |
| Apache OFBiz (github.com/apache/ofbiz) | Apache-2.0 (`LICENSE`, `NOTICE`); `OPTIONAL_LIBRARIES` lists third-party jars left out for licensing reasons | Yes, keep NOTICE/attribution | data-model reference only (Java, heavy) |
| Odoo Community | LGPL-3 (https://www.odoo.com/documentation/20.0/legal/licenses.html); Enterprise proprietary | Calling its external API is fine; copying/linking its code is not our path | existing optional adapter, needs_account |
| ERPNext | GPL-3 (frappe/erpnext license.txt); Frappe framework MIT | No for ERPNext code | excluded |
| Tryton production | GPL-3.0-or-later (PyPI trytond-production) | No | excluded |
| Datasets in repo | see REAL-DATA-DISCOVERY.md: Mendeley wt4s58xwj3 (tablets) CC BY 4.0; cable S&OP CC BY 4.0 (dataset page); car seats Zenodo CC BY per record only, real-vs-generated origin unconfirmed | Yes with attribution | real-data runs |
"ABGL" could not be identified from public sources; the candidates above are hypotheses.

## frePPLe schema vs our canonical schema (measured from freppledb/input/models/*.py)
Table names match one to one: item, location, buffer, calendar, calendarbucket, demand, operation, operationmaterial, operationresource (our operationloads), resource, setupmatrix, setuprule. Matching columns: demand(name,item,location,due,quantity,priority), buffer(item,location,onhand,minimum,maximum), resource(location,maximum,efficiency,setupmatrix,maximum_calendar), setuprule(fromsetup,tosetup,duration,cost), item(description,cost).
Differences to handle in any importer (not built yet):
- Durations are Django DurationField (timedelta); ours are minutes (`duration_min`, `duration_per_min`). The CSV text format frePPLe exports was NOT checked.
- frePPLe has extra concepts we lack or model differently: operation types, size_multiple/size_maximum, fence/posttime, ItemSupplier/ItemDistribution (multi-site), Skill, effective_start/end on material and resource links, OperationPlan (its plan output).
- Our `operations.item/location`, `size_minimum` map to frePPLe `item`, `location`, `sizeminimum`.
Reading: our schema is already frePPLe-shaped, so an own layer (G9-MASTERDATA.md) plus an optional frePPLe CSV importer is cheap; running frePPLe itself (Django + C++ solver) adds a second planner and is not needed.

## Real datasets already in the repo (can run in parallel on separate CI jobs)
- Tablets, KIT, Mendeley wt4s58xwj3 v5 (MODEL001-004 mapped; run3 on tablets/run3). Anonymised real-derived, rescaled by authors.
- Cable factory S&OP, Mendeley (Pereira 2020), branch feat/cable-sop-real-data. S&OP, no changeover.
- Car seats CLSP, Zenodo (Colmenar 2024), origin real-vs-generated unconfirmed: do not label as real.
- Not usable (discovery gates failed): GECAD textile (no due dates/weights), Thailand automotive (no BOM/due), others in REAL-DATA-DISCOVERY.md.
All are anonymised or rescaled public data, not raw plant data; no customer data exists. "Accurate results, not probabilities" is a claim about checker-validated plans (independent validator), not a forecast of savings.
