# G9 piece 2: execution feedback and replan

Status: new package `brain_core.replan`, new files only. No solver, default,
weight or tolerance change; nothing in `rolling/` imports it, so default
behaviour is bit-identical by construction (nothing existing is edited).

## What it does
`replan(factory, horizon_start, as_of_day, actuals, window_days, cap_min)`
folds ACTUAL production before `as_of_day` into the opening state with the
same netting rule `solve_rolling` already uses (cumulative production minus
demand due before the day: surplus becomes `inv0`, shortfall becomes
`extra_due_day0`) and calls the existing `solve_window`. The result is
re-validated independently with `validate_window_plan(inv0, day0)`.
`evaluate_execution` scores any produced-quantity map with the one existing
stock walk, so strategies are compared by the same evaluator.

## Limits (stated)
- Production quantities only. Line downtime / capacity override is NOT
  supported (the day-level model takes no override; a bucket-only override
  could be contradicted by sequencing). Not built, not claimed.
- Quantities per SKU per absolute day; lot placement is not needed.
- Tests use a small SYNTHETIC plant (seed 3). Measured on that seed only:
  after a 50% shortfall on days 0-1, the replan leaves no more end backlog and
  no more backlog unit-days than keeping the old plan (asserted in
  `tests/test_replan.py`). That is a single synthetic instance, not a general
  claim and not a real-plant validation. A naive-shift baseline and a
  multi-seed measurement are NOT done yet.
- Needs no account or external system.

## Measurement (SYNTHETIC, labelled; measured by `benchmarks/g9_replan_measure.py`)
Rows: `benchmarks/results/g9_replan_measure_5e4b3f9.jsonl` (code SHA 5e4b3f9,
machine e2b.local, 2 cores, one other single-thread benchmark ran in
parallel, limits bucket 20 s / sequencing 5 s, seeds 1-5, utilization 0.5 and
0.8, shortfall fraction 0.5 and 0.8 made on days 0-1, 2 lines, 12 SKUs, 6
days). Three strategies scored by the same stock walk: `keep` (old plan),
`naive` (add the unmet units to the same SKU on day 2, NO capacity check, so
it can be infeasible), `replan`.

- 20 scenario rows; 10 were skipped because the BASE plan itself had a
  sequencing finding (seed 1 at 0.5 and seeds 1-4 at 0.8). Valid: 8 rows at
  utilization 0.5, 2 rows at 0.8 (seed 5).
- Utilization 0.5 (8 valid rows): replan has 0 end backlog in all 8 and
  every row has 0 replan findings. keep leaves 7,382 to 35,040 end-backlog
  units. replan vs naive on backlog unit-days: better in 2 rows (seed 2:
  22,210 vs 25,950 and 8,884 vs 12,624), equal in 6. replan holds less early
  stock than naive in 7 of 8 rows (equal in 1).
- Utilization 0.8 (2 valid rows, seed 5): replan is better than keep, but
  it does NOT clear the backlog (end backlog 40,472 and 18,574 units, 1
  validator finding each) because capacity is short; naive shows 0 backlog
  only because it ignores capacity, so that comparison is not like for like.
- Reading: on the valid cases replan is never worse than keep or capacity-
  unchecked naive on backlog; the gain over naive is small and mostly in early
  stock. Seven seeds' worth of coverage is thin (valid rows are few, one
  seed carries the high-utilization result). Not a general or real-plant
  claim.
