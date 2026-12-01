# G9 runbook: what exists, what is tested, how to run it

Everything here is new files on main; no solver, default, weight or tolerance
change; nothing existing imports these packages (default behaviour
bit-identical by construction).

| Piece | Where | Tested how | Not tested |
|---|---|---|---|
| Connector contract + CSV/JSON/REST adapters | `brain_core/connectors`, `docs/G9-CONNECTORS.md` | unit tests against local files and a local stdlib mock server | any real Odoo/SAP/MES/ERP: **needs account: not tested live** |
| Execution feedback + replan | `brain_core/replan`, `docs/G9-REPLAN.md`, `benchmarks/g9_replan_measure.py` | unit tests; SYNTHETIC measurement (10 valid rows) | line downtime NOT covered; real MES feedback latency |
| Planner cockpit page | `brain_core/cockpit/page.py` | tests; rendered in headless Chrome, screenshot inspected | real planners' usability |

Cockpit screenshot: SYNTHETIC data, proves render and arithmetic only.
Replan: beat keeping the old plan, but only slightly beat naive shifting
(which ignores capacity); downtime is not covered.

## Web UI (branch feat/g9-web, not merged)
See docs/G9-WEB.md: `python -m brain_core.web`, function map, limits, tests.

## Run the cockpit locally (no hosting, no account, no network)
    cd packages/brain-core
    python -m brain_core.cockpit --out cockpit.html     # open the file
    python -m brain_core.cockpit --serve --port 8080    # 127.0.0.1 only
GitHub Pages/Actions terms prohibit customer-facing hosting (DECISIONS.md), so
the UI is local only.

## Blocked on accounts or keys (not built live)
Odoo/ERP API, SAP, MES/SCADA, hosted deployment, any SaaS.

## Open, not started
Line-downtime support in replan (needs a day-model capacity override: a solver
change, so it is a decision for the owner, not done here); a multi-seed replan
measurement with more clean base plans; a JSON-API route for the cockpit page.
