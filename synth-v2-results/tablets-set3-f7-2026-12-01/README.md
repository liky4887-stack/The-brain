# SET3 through F7 mrp_shortage, 2026-12-01 (class: M v2, link_bom=True, bom_lead_days=1, cap_min_by_line=scalar)

Mendeley wt4s58xwj3 v5 (CC BY 4.0, anonymised real-derived). Local
run, not CI: sandbox machine, 5 weekly buckets mapped to day buckets,
chg 0.15, 60 s bucket / 10 s sequencing, bench adapter from
origin/bench/set-mapping-f6 (5314b8f), engine main 47a8f19 (F7).
Measured exercise of the new read-only analysis, not a benchmark
claim; no comparison to any other class or run.

Plan: same SET3 mapping as ../tablets-set2-5-linkbom-2026-12-01/
(sequencing problems remain: the known honest shortfall, P007 chunk
units reported unproducible by the day level). mrp_shortage reads the
committed BUCKET plan qty.

Measured result (set3.json): 166 demand orders, 165 shortage rows.
- 146 rows are demands due OUTSIDE the 5-day window (dataset weeks
  6-8; the mapping runs 5 periods): reported fully missing at their
  due day and NOT exploded, per the documented convention. This is
  the same fact the plan reports as aggregate backlog, now attributed
  per order.
- 19 in-window rows: per-order partial coverage, e.g. order
  D888-P015-t1 gets 49.099 of 100 units of P015 from the plan
  (missing 50.9, 659.7 min of load at the recorded rate); the
  projected need behind the gap explodes into intermediates P038 /
  P039 (763.5 units each, 4314 / 3166 min).
- No raw rows on this set: outside-window gaps are not exploded, and
  SET3's in-window gaps sit at product/intermediate levels whose
  recorded recipes have no consumed materials.
