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
- `node --test apps/web/tests/*.test.mjs` (46 tests as of 2026-12-08: validation, status
  mapping, API error/timeout handling, control gating).
- `sh apps/web/e2e/run.sh /tmp/out` from the repo root: starts the server and
  headless Chrome, drives the real UI (22 checks: tabs by keyboard, validation
  messages, demo, plan, replan, capabilities, 390 px layout, no console errors).
  Committed evidence: `docs/g9-web-evidence/` (screenshots, results JSON, log).
Screenshots use SYNTHETIC data: they prove render and arithmetic only.

## Redesign (branch feat/g9-web-redesign, cut from feat/makkook-base = g9-web + g9-explain-scenarios; NOT merged)
Layout only: top bar with session chips (data loaded, plan ready, SYNTHETIC), left sidebar navigation where each section shows the backend endpoints it is tied to, responsive stack under 800 px. Same four sections, same tab ids and keyboard behaviour (Arrow keys incl. Up/Down), same "not computed" gap, same disabled connectors. No backend, solver, default or behaviour change. Evidence: docs/g9-web-redesign-evidence/ (JS unit 32/32, headless-Chrome e2e 23/23, screenshots).

## Design-reference notes (branch feat/g9-web-polish, from feat/g9-web-redesign; NOT merged)
Own CSS only; no third-party code was copied. Ideas adapted from public guidance in emilkowalski/skills (MIT): strong ease-out curve, named transition properties, press scale on buttons, tabular numbers, 65ch line cap, reduced-motion respected, no animation on keyboard-driven actions (tab switching has none). Content entrance is 180 ms and only for first paint of a section. Not used: hyperframes (video tool), taste-skill (landing-page generator; photographs and marketing sections do not fit a local planning tool; its scripts and hooks were not run), awesome (a list).

## UI structure items (branch feat/g9-ui-structure; main 10666d3 + feat/g9-web-polish; NOT merged)
Own names and colours (teal, amber), no third-party assets, text or code. SYNTHETIC demo data in all evidence.
| Item | UI | Backend capability |
|---|---|---|
| CSV-only import stepper (JSON moved under "Advanced") | Data tab, 5 steps, file names checked against the server schema | GET /api/csv-schema (`ingest.TABLES`), POST /api/data/csv |
| Model summary card | Data and Plan tabs | GET /api/factory counts |
| Run-certification table | Plan tab; gap "not computed", BOM "not checked", downtime "not supported" | GET /api/plan (solver block, validator) |
| KPI cards | Plan tab (existing, kept) | GET /api/plan |
| Needs you now | Plan tab: validator findings, late SKUs, solver status, line load 95 %+, import findings | GET /api/plan, GET /api/session |
| Gantt with changeovers | Plan tab | GET /api/plan-timeline (`planlab.replay_plan`) |
| Excel export | Plan tab, sheets Plan lines and Timeline, validator-gated like CSV | GET /api/plan.xlsx |
| 2D line map | Plan tab: schematic boxes per line with load. Not a floor plan: the data has no coordinates | GET /api/plan |
Not replayed in the Gantt: BOM/material, shifts, downtime. No solver, weight, limit, tolerance or default change.

### Messy CSV measurements (tests/test_csv_messy.py, SYNTHETIC files)
Measured importer wording: missing column "demands.csv lacks required column(s): quantity"; bad date "due 'not-a-date' is not an ISO date" (row named, good rows kept); duplicate "duplicate 'A'; later rows skipped"; bad number "column 'quantity': 'abc' is not a number"; unknown item "item 'ZZZ' not in items.csv"; empty file "items.csv has no header row"; unknown file name rejected with the allowed list.
Importer gaps found here, FIXED on branch fix/importer-edge-cases (2026-12-04, not merged): header-only file now gives an info finding "header-only" (demands table); U+FFFD gives a warning "invalid-encoding" naming the first row; semicolon/tab files give an error "wrong-delimiter" (not auto-converted, a decimal comma would change numbers); the kept-rows counter drops for a skipped duplicate; a leading BOM is tolerated. The UI stepper still warns locally about replacement characters, semicolons/tabs, empty and header-only files; the server checks every row.
