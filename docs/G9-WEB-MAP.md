# G9 web UI: baseline, backend map, plan

Owner request 2026-12-01 14:00 (WhatsApp, relayed): build the G9 website on a
separate feature branch, never main; no solver/model/weight/limit/default
change, no downtime support, no accounts/spend/secrets, no deleted or
weakened tests, no merge without his explicit yes.

Baseline: branch `feat/g9-web` cut from main `e1a99205fb99865fc485a7e412babf32aad27db8`,
clean tree. Existing tests untouched.

## Backend functions that exist (verified by reading the code)
| Function | Input | Output | UI use |
|---|---|---|---|
| `ingest.load_csvs(dir)` -> `IngestReport` | directory of CSVs (schema `ingest.TABLES`) | `factory` or None, `findings[]` (severity, code, table, row, detail), `score`, rows read/kept | CSV import + data-quality view |
| `connectors.JsonTablesSource(tables=)` `.pull()` | `{table: [row,...]}` same schema | `IngestReport` | JSON import |
| `connectors.CsvDirSource/CsvDirSink`, `RestSource/RestSink` | paths / URL + injectable transport | `IngestReport` / `PushReceipt` | REST is `needs_account = True`, mock-tested only: shown DISABLED |
| `synthetic.generate_fnb_factory(FnbParams)` | seed, lines, skus, days, utilization | plant with `factory`, `params.horizon_start`, `day_capacity_minutes` | labelled SYNTHETIC demo |
| `rolling.solve_window(factory, horizon_start, days, cap_min, chg_allowance, bucket_time_s, seq_time_s, ...)` | see signature | `WindowPlan` (assignments, `bucket.status`, `bucket.status_consistency`, `seq_status`, `kpis`, `problems`) | plan |
| `rolling.validate_window_plan` | factory, plan, cap_min | independent problems + KPIs | validator view |
| `cockpit.plan_to_dict`, `late_order_report`, `demand_reports` | factory, plan, cap_min | JSON-ready payloads (load per line-day, late SKUs, per-demand lateness reason) | plan, late orders |
| `replan.replan` / `opening_state` / `evaluate_execution` | factory, as_of_day, `Actuals` (qty per sku/day), window_days | `ReplanResult` (plan, inv0, back0, validator problems) | replan |
| `connectors.push_plan` / `plan_lines` | factory, plan, cap_min, Sink | `PushReceipt`; refuses when validator finds problems | plan-lines export (CSV download via `plan_lines`) |
| `cockpit.page.render_cockpit_html` | factory, plan | static HTML | kept as is; web UI is a separate app |

## Not supported (UI must say so, no fake paths)
Line downtime / capacity override; any live ERP/MES/REST connection (mock
only); hosted/multi-user deployment; authentication; persistence between
server restarts; editing factory records in the UI (read-only data views);
real plant data (demo is synthetic).

## Layout (follows repo pattern: Python package for API, `apps/web` for the front end)
- `packages/brain-core/brain_core/web/`: `models.py` (request types + validation),
  `services.py` (calls the functions above; no solver logic), `server.py`
  (stdlib HTTP, localhost only, JSON errors, static files), `__main__.py`.
- `apps/web/`: `index.html`, `css/`, `js/` ES modules (`api.js`, `validate.js`,
  `status.js`, `store.js`, `views/*.js`, `main.js`), `tests/*.test.mjs`.
- Dependencies: none new (stdlib server, vanilla JS, no build step).

## Test plan
Python (pytest): validation, services, HTTP round trips on port 0 (success,
400 invalid input, 409 no data loaded, solver error surfaced), status
mapping keeps solver strings verbatim (UNKNOWN/FEASIBLE/timeout never
become "optimal"), capability matrix marks unsupported items disabled.
JS (`node --test`): input validation, status label mapping, store,
no-fake-feature guard (every enabled control maps to an endpoint in the
capability list). Render check: headless Chrome screenshots (desktop +
narrow), keyboard tab order. Existing suite run in full.
