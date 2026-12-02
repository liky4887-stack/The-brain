# G9 web: premium visual layer

Branch `feat/ui-premium` (cut from `feat/g9-ui-structure` eeb0d93, because `main` does not
yet contain the web package). Visual layer only.

## What changed
- `apps/web/css/app.css`: new "obsidian and champagne" system. Dark surfaces with hairline borders,
  one gold accent, serif display type for headings and big numbers, small-caps labels,
  tabular numerals, press feedback, short strong ease-out motion, reduced motion respected,
  gold focus ring. System fonts only (the front-end test forbids external URLs).
- `apps/web/js/main.js`: product mark (own drawing) in the masthead.
- `apps/web/js/views/parts.js`: the Line map is now a 3D isometric scene (one slab per line,
  height and glowing inlay = average load, tick = peak day). Gantt recoloured for the dark theme.
- `apps/web/js/views/plan.js`: load bars use the gold gradient and sit in a chart panel.
- `apps/web/tests/iso.test.mjs`: tone thresholds and projection geometry.

## Not changed
Solver, rolling, replan, defaults, weights, tolerances, server, API, every text the e2e check
reads, every honesty label (SYNTHETIC banner, "Not a full plan", "not computed", "not checked").
The 3D map is a schematic: the data has no plant coordinates, and the page says so.

## Design sources (licences read from the repos' own LICENSE files via the GitHub API)
Learning only, no code copied: emilkowalski/skills (MIT) for motion and polish rules,
leonxlnx/taste-skill (MIT) for the one-system, consistent-radii idea. heygen-com/hyperframes
(Apache-2.0, HTML to video) and sindresorhus/awesome (CC0, a list of lists) have no UI code
to reuse. Instruction files inside those repos were treated as untrusted data; nothing was
installed or run from them. Makkook screens were used as a general visual reference only.

## Measured
See the PR/branch CI run for the SHA and `docs/ui-premium-evidence/` for screenshots and
`e2e-results.json` (headless Chrome, 1200 px and 390 px wide).

## Update: light "coral and teal" skin, Overview, journey strip (owner's reference)
Owner replaced the dark direction with reference screens (light, coral and teal, soft cards, wizard
strip, 3D plant map, KPI cards with sparklines). Own names, own logo, own code, nothing copied.
- Light theme (navy headings, coral actions, teal progress), journey strip from real session state,
  grouped sidebar (Home, Inputs, Planning, System), 3D map recoloured, coral Gantt with blue
  changeover blocks, "Data is ready" card.
- New Overview tab: plan status, 8 KPI cards with sparklines. Every value is recomputed from the returned
  plan (`daySeries` in `js/views/overview.js`, unit-tested).
### Reference gap list (not built, with reason)
Money savings headline (EGP), OEE, on-time-in-full against shipments, forecast accuracy, working
capital: no such data in The-brain, would be invented. Live connectors (SAP/Odoo/Oracle...) and
login: not supported, stay disabled and labelled "not tested live". Interventions with Approve and
Audit trail, Procurement, Food safety, Strategy control, Lines and machines telemetry: no backend.
Demo-tour control bar: not a product feature. Gantt filters by factory/SKU/horizon: not yet.

## Update 2: closer to the reference
Added: Overview slots for money saving, OEE, on-time-in-full, forecast accuracy and working-capital days
shown as "not computed" with the reason (no values invented); solver-run table (status, time limits as set,
objective, consistency; runtimes are not returned by the engine so none are shown); Gantt with line/SKU/day
filters, export button and a blue "C" chip per changeover (clean/CIP cycles are not in the data and not drawn);
onboarding wizard on Data (Source, Ingest, Map and validate, Analyse, Live) with table bars from real row counts
and a "plan is ready" card; CSV field-mapping view (header vs server schema, `mappingRows`, unit-tested);
one small block per planned lot on the 3D map; nav icons and a validator-findings badge.

## Update 3: structure rework (owner direction)
Main app = ten sidebar pages (Home dashboard, Interventions, Strategy control, Audit trail, Lines and machines,
Quality and food safety, Scheduling, Demand and output, Procurement, System limits). Load data, plan, certification
and replan are no longer pages: they are a guided setup overlay (Connect, Ingest, Modeling and composition, Live,
Replan), opened automatically when no data is loaded and from the sidebar button. Connect shows source tiles; only
upload and the synthetic demo are available, the rest are shown "Needs setup", never "connected", no credential fields.
Model assembly shows decision variables/constraints/rules as "not computed" (engine does not return them).
Pages with no data (Audit trail, Quality, Procurement) show an honest "not computed" state. UI only.
