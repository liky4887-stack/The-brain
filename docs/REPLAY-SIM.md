# Replay simulator (planlab/replay.py)

Replays a returned plan from the factory RECORDS and the plan's assignments only. It does not call the validator or any solver code, so agreement with the validator is a cross-check. Data in tests is SYNTHETIC.

## Faults it reports (structured, `fault_events`)
- `over_capacity`: line-day run plus changeover exceeds capacity.
- `unknown_sku`: assignment SKU has no record.
- `ineligible_line`: SKU not allowed on that line.
- `wrong_changeover`: recorded changeover differs from the matrix.
- Also: `missing_changeover_rule`, `duplicate_position`. Anything else is kept as kind `other`.

`inject_fault(plan, kind)` makes a synthetic faulty copy for tests only.

## Not covered (not measured)
- Materials / BOM availability and minute-level BOM precedence: not replayed, the replay has no stock-of-components model.
- Shifts and calendars: capacity is one number per line-day.
- Line downtime: not supported by the engine, so not replayed.
A clean replay says nothing about these.
