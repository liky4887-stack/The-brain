# G9 web UI

Local, single-user web interface over the existing engine. Branch
`feat/g9-web` (NOT merged; merge only on the owner's explicit yes). No solver,
model, weight, limit, default or planning-behaviour change; no downtime
support; no accounts, keys, spend or external connection. Baseline and
function map: `docs/G9-WEB-MAP.md`.

## Run it locally
    PYTHONPATH=packages/brain-core python -m brain_core.web --port 8080
    # open http://127.0.0.1:8080  (binds 127.0.0.1 only; no login, no persistence)
GitHub Pages/Actions terms prohibit customer-facing hosting (DECISIONS.md), so
there is no hosted mode.

## Layout
- `packages/brain-core/brain_core/web/`: `models.py` (request types and input
  validation), `services.py` (calls engine functions, shapes JSON, capability
  list), `server.py` (stdlib HTTP, JSON errors, static files), `__main__.py`.
- `apps/web/`: `index.html`, `css/app.css`, `js/` ES modules (`api.js`,
  `validate.js`, `status.js`, `store.js`, `features.js`, `notices.js`,
  `dom.js`, `views/`), `tests/*.test.mjs`, `e2e/` (headless-Chrome check).
- No new dependency, no build step.

## UI function -> backend code
| UI | Endpoint | Engine function |
|---|---|---|
| Load synthetic demo | POST /api/data/demo | `synthetic.generate_fnb_factory` |
| Import CSV | POST /api/data/csv | `ingest.load_csvs` |
| Import JSON | POST /api/data/json | `connectors.JsonTablesSource.pull` |
| Factory data views (items, lines, orders, on-hand) | GET /api/factory | `records.models.Factory` fields |
| Make plan | POST /api/plan | `rolling.solve_window` (limits and allowance passed through; defaults = engine defaults) |
| Solver status block | in plan payload | `WindowPlan.bucket.status`, `.status_consistency`, `.seq_status` (verbatim) |
| KPIs, line load, lots, validator findings | GET /api/plan | `cockpit.plan_to_dict` (`validate_window_plan`) |
| Late orders, per-demand reasons | GET /api/plan | `cockpit.late_order_report`, `demand_reports` (`why_late`) |
| Replan | POST /api/replan | `replan.replan`, `evaluate_execution` |
| Download plan lines | GET /api/plan-lines.csv | `connectors.push_plan` (validator gate) + `plan_lines` |
| Capabilities tab | GET /api/capabilities | `web.services.CAPABILITIES` |

## Not supported (shown disabled or unavailable in the UI)
Line downtime; REST/Odoo/SAP/MES connectors ("Needs setup/account, not tested
live"; REST was only ever tested against a local mock); hosted or multi-user
use; editing records in the UI; material/BOM validation (the engine's BOM
linking is opt-in and the UI does not enable it); any real-plant claim. Demo
data is SYNTHETIC. Replan evidence is synthetic: it beat keeping the old plan
but only slightly beat naive shifting.

## Honest-status rules (tested)
Solver strings are shown verbatim in a `<code>` block; the UI adds a caution
but never the word "optimal" unless the solver string has it; UNKNOWN,
FEASIBLE or a time-limit stop show as "Not proven optimal"; an
`optimal-inconsistent` check shows as bad. Imported text is set with
`textContent` only (no `innerHTML`).

## Tests and checks
- `PYTHONPATH=packages/brain-core pytest tests/test_web_api.py tests/test_web_frontend.py -q`
  (validation, HTTP success and error paths, 409 preconditions, replan flow,
  export gate, capability/control binding, no-innerHTML guard, runs the JS tests).
- `node --test apps/web/tests/*.test.mjs` (30 tests: validation, status
  mapping, API error/timeout handling, control gating).
- `sh apps/web/e2e/run.sh /tmp/out` from the repo root: starts the server and
  headless Chrome, drives the real UI (22 checks: tabs by keyboard, validation
  messages, demo, plan, replan, capabilities, 390 px layout, no console errors).
  Committed evidence: `docs/g9-web-evidence/` (screenshots, results JSON, log).
Screenshots use SYNTHETIC data: they prove render and arithmetic only.

## Objective weights input and department metrics (branch feat/weights-input)

- `POST /api/plan` accepts an optional `weights` object with ONLY the four existing `ObjectiveWeights` fields
  (`setup`, `late`, `early`, `energy`, each 0..1,000,000). Anything else (for example `cash_cycle`) is rejected with a field error.
  No weights = the engine's own `DEFAULT_WEIGHTS` object is passed, so the default path is unchanged
  (test: `test_default_weights_digest_is_bit_identical`: spy shows `weights is DEFAULT_WEIGHTS`; bucket digest and bucket objective equal a direct
  `solve_window` call with no weights argument; explicit weights equal to the defaults give the same bucket digest).
  Full lot-order equality is not asserted: sequencing with the default worker count is not run-to-run repeatable (docs/PLANLAB.md).
- Replan does not take weights (not exposed, unchanged).
- `GET /api/plan` returns `weights_used`, `weights_are_engine_defaults` and `reported_metrics` (warehouse units, stock value-days when item
  costs are non-zero, raw-material units needed per day). Cash cycle: "not computed" (payment terms and receivable dates are not in the records).
  All are REPORT ONLY, not constraints or objective terms.
- Evidence: `docs/weights-input-evidence/` (screenshot, e2e results). Synthetic demo data.
