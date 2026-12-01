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
