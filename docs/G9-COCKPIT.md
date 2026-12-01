# G9 piece 3: single-page planner cockpit

New file `brain_core/cockpit/page.py` (`render_cockpit_html`); existing
cockpit code, solver, defaults, weights and tolerances are untouched.

One self-contained HTML page: inline CSS + SVG, no scripts, no network, no
external assets, no new dependency. Built from the same recomputed payload
as the JSON API (`plan_to_dict`, `late_order_report`). Sections: KPI cards
(setups, changeover minutes, backlog units and unit-days, late SKUs,
validator findings), SVG Gantt (production and changeover minutes per day
and line, coloured by family), late-order table, validator findings, and a
solver-status-consistency badge.

- The badge takes `status_consistency` from the caller; absent, it reads
  "not reported" (grey), never "ok". "optimal-inconsistent" renders red.
- A `data_label` is shown in the header; all strings are HTML-escaped.
- Verified by rendering in headless Chrome and inspecting the screenshot
  (SYNTHETIC `generate_fnb_factory` seed 3 plant, 6 days, 2 lines). Not real
  plant data; no usability claim from a real planner. Static page: no
  interaction, no live data refresh (a server route is not added).
- Tests: `tests/test_cockpit_page.py` (sections, escaping, no scripts, badge
  never defaults to ok).
