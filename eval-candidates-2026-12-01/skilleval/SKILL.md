---
name: resequence-shift-downtime
description: Re-sequence a production shift when a line goes down, using The-brain's rolling two-level solver. Use when a planner reports a machine outage, unplanned downtime, or a lost line-day during a live schedule and needs the remaining lots re-sequenced honestly.
metadata:
  author: The-brain evaluation sandbox <sandbox@example.com>
---

# Re-sequence a shift under downtime

## Instructions

1. Freeze the past: keep every lot already produced or in progress exactly as it is; never re-plan history.
2. Mark the outage: reduce the affected line's remaining capacity to zero for the downtime window with a per-(line, day) capacity override (`cap_override` in `build_bucket_mip` / `solve_buckets`); do not change the scalar default capacity.
3. Re-solve only the remaining window with `solve_window` on the same weights and limits as the original run; never change solver settings, weights, or tolerances to make a plan pass.
4. Report what moved: per lot, old line-day versus new line-day, plus any demand now late with its measured lateness from the validator (`validate_window_plan`); a lot that cannot be re-placed inside the window is reported as unproduced, never silently dropped.
5. Label the result: state the seed, limits, and machine class of the re-solve, and mark any unverified assumption (for example repair crew ETA) as an estimate, not a measurement.

## Examples

User: "Line L2 just died at 10:00 and will be down for the rest of today's shift. Re-plan the day."

Assistant: "Froze the morning's produced lots, set L2's remaining capacity today to 0 via cap_override, and re-solved the rest of the window with unchanged settings. 14 lots moved: 9 to L1 (sequence listed), 5 to tomorrow on L2. Demand D-104 (400 units of SKU P008) is now 1 day late by the validator. Two lots (600 units of P015) could not be placed inside the window and are reported unproduced. Repair ETA of end-of-shift is an estimate from maintenance, not a measurement."
