# G9 plan: execution-aware replanning, connectors, planner cockpit

Date: 2026-12-01. Owner instruction 10:51: start G9 (UI and connectors). The separate website is NOT part of this (it waits for the owner's GitHub link).
Labels: measured / hypothesis / judgment. Sources: docs/COMPETITOR-COMPARISON.md (G9 row, W4), docs/DECISIONS.md (cockpit slice 4, ingestion, serving), docs/ROADMAP.md, repo listing on main b755c2a.

## What exists (measured by reading main)
- `ingest/csv_io.py`: CSV to canonical records with a data-quality score (stdlib csv + pydantic). `records/frepple_map.py`: frePPLe-shaped mapping.
- `cockpit/api.py` (272 lines): read-only stdlib JSON API (/api/plan, /api/kpis, /api/late-orders) + a zero-dependency SVG Gantt page. Per-demand lateness reasons via `rolling/why_late`.
- `serving/`: queue + stdlib HTTP API (POST/GET /jobs) + worker calling `solve_rolling`.
- `solve_window` / `solve_rolling` already accept opening stock and backlog (`inv0`, `extra_due_day0`): the hook an execution-aware replan needs.
- `apps/web`, `apps/api`: one-line placeholders.

## Constraints (all from the owner's gates and DECISIONS.md)
No spend; no account creation; no terms accepted; no external API keys. A connector that needs an account is built against a local/mock interface and marked "needs account: not tested live". No JS toolchain or JS library without a licence audit (no AGPL); decision-4 precedent is stdlib/vanilla first. GitHub Pages/Actions terms prohibit customer-facing hosting (DECISIONS.md), so the UI runs locally, no hosting. Demos use synthetic or anonymised data, labelled. No solver/default/weight/tolerance change; default behaviour bit-identical; merge only with ci + repo-hygiene green on the same SHA.

## What G9 is, split into pieces (order = value first, judgment)
1. **Connector contract + local adapters** (feat/g9-connectors). A small `connectors/` package: a `Source` protocol (pull canonical records, report data-quality findings) and a `Sink` protocol (push a validated plan as ERP-shaped lines). Adapters: CSV directory (wraps existing ingest), JSON-file export in an Odoo-shaped layout, a generic REST pull/push with an injectable transport (tests run against a local stdlib mock server). Everything Odoo/SAP/MES-specific is marked "needs account: not tested live". Measurable: round-trip of the synthetic factory through each adapter yields identical canonical records (digest), data-quality findings for bad rows, plan export validated by the independent validator.
2. **Execution feedback + replan loop** (feat/g9-replan). Ingest actuals (produced quantity per SKU/line/day, optional line downtime) and re-plan the open horizon: actuals fold into `inv0` / `extra_due_day0` through the existing parameters, no solver change. Measurable on synthetic data: replan after injected deviations (shortfall, downtime) gives a plan with 0 validator problems, compared on late units/changeovers with "keep the old plan" and with "naive shift" baselines, same validator. Default `solve_rolling` untouched (digest).
3. **Planner cockpit page** (feat/g9-cockpit-ui). Extend the stdlib cockpit with one vanilla HTML/JS page: KPI cards, SVG Gantt (exists), late-order table with reasons, validator findings, and a bucket-solve badge that shows `status_consistency` ("HiGHS says optimal" vs proven). No JS dependency, no build step. Visual check: rendered with headless Chrome and the screenshot inspected. Synthetic/anonymised data only, labelled on the page.
4. **Docs** (docs/G9-*.md): connector contract, what is tested live (nothing external) vs mock, how to run the cockpit locally.

## Needs external accounts or keys (NOT built live, not tested live)
Odoo/ERP API, SAP, MES/SCADA, any hosted deployment, any SaaS. Each gets only the mock-tested interface.

## Not measurable here
Customer-system integration quality, real MES feedback latency, UI usability with real planners (no users, no customer data). Stated, not estimated.

## Out of scope
Website (owner's), Next.js/vis-timeline (licence audit and toolchain, deferred per DECISIONS.md), stochastic planning, GPU paths.
