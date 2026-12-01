# Incremental replan (opt-in harness, SYNTHETIC)

`brain_core.replan.compare_incremental` freezes the old plan's lots for `freeze_days` after the replan day and re-solves only the later days with the existing solver. Full re-solve (`replan`) stays the default; nothing calls this module by default. No warm start, no solver or model change.

Not built: reuse of the old plan for unaffected SKUs with re-solve of affected SKUs only. It needs per-line-day remaining capacity passed to the solver; the model has one capacity number per line. That is a model change: DECIDE.

## One measured run (synthetic seed 3, 2 lines, 12 SKUs, 6 days, as_of day 2, freeze 1 day, disruption = half of planned output on days 0-1, limits 20 s bucket / 5 s sequencing, engine-default workers, Linux sandbox, concurrency 1)
| | full re-solve | incremental | gap (inc - full) |
|---|---|---|---|
| backlog unit-days | 13,570 | 24,180 | +10,610 |
| early unit-days | 55,766 | 74,798 | +19,032 |
| backlog units at end | ~0 | ~0 | ~0 |
| wall s | 0.26 | 0.13 | -0.13 |
Both bucket statuses "Optimal" as returned. One case only: not a general claim; sequencing is not run-to-run repeatable at the default worker count. Gap is incremental minus full on one evaluator, neither is proven optimal.
