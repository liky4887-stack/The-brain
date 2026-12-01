# SET2-5 link_bom mapping attempts, 2026-12-01 (class: M v2, link_bom=True, bom_lead_days=1)

Mendeley wt4s58xwj3 v5 (CC BY 4.0, anonymised real-derived). Local
runs, not CI: sandbox machine, 5 weekly buckets mapped to day buckets,
chg 0.15, 60 s bucket / 10 s sequencing, bench files from
origin/bench/set-mapping (a9c6e99). Measured attempts, not benchmark
claims; no comparison to any other class or run.

- SET2: MAPPING FAILED - per-machine capacities differ
  (OPER002 10, OPER006 15); solve_window takes one cap_min. This is
  the measured need for F6 (per-machine rates/capacity).
  set2-mapping.json (code: main 3d665e9).
- SET3 (two-level, 15 materials): maps and solves. Code main 3d665e9
  (set3-prefix.json): 34 assignments, 1 honest problem - a 5208-unit
  P007 chunk bounced across days and was reported unproducible (its
  day mixes were infeasible every day). The repair trail exposed a
  latent bug: moved chunks collide with same-named chunks of the
  target day (names restart at #0 daily) and the day model merged
  them; only consecutive infeasible days prevented a silent unit
  drop here. Fixed on main da87c25 (rename on move + duplicate-name
  normalization, 2 tests). Re-run on the fixed code (set3.json):
  same totals (13992 of 19200, 5208 honestly reported), now with the
  renamed chunk label P007#0#mv1 in the problem row.
- SET4: MAPPING FAILED - P060 is neither produced nor consumed (orphan
  material); the adapter refuses it. set4-mapping.json
  (code: main 3d665e9).
- SET5 (productionstages=3): MAPPING FAILED - per-machine capacities
  differ (OPER001/002/005 10, OPER006/014 15); same F6 gap. The
  three-level BOM itself was not reached. set5-mapping.json
  (code: main 3d665e9).
