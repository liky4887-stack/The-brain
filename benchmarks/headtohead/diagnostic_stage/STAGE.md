# DIAGNOSTIC Spec A: where does each batch's day change? (not benchmark rows, not product default; SYNTHETIC)

Machine/env (state for every run): this VM, 2 vCPU Xeon, 1982 MB, Python 3.10.12, highspy 1.9.0, ortools 9.12.4544, scipy 1.15.3, numpy 2.2.6 (env_pins output equals env.json); product defaults untouched (BRAIN_LINKING_M unset = v1); same call as the harness (bucket 24 s, seq 6 s, S class). Script: diag_stage.py; raw trace: stage_trace.json. Pass-through wrappers around `chunk_lots` and `solve_day_exact` (two_level.py lines 770 and 1068) record and return the original results unchanged.

Stage order in the product (two_level.py solve_window, line 1318): solve_buckets -> chunk_lots -> per-day solve_day_exact with an eviction repair loop (about lines 1440-1470: an INFEASIBLE day mix evicts one chunk to day t+1, recorded in kpis["repair_moves"]) -> final assignments.

## Instrumentation validity (strict rule from the spec: final lots must equal the pushed row's lots bit for bit)
| case | equals pushed row lots | equals uninstrumented rerun | equals instrumented repeat |
|---|---|---|---|
| 106 @0.15 | yes | yes | yes |
| 107 @0.15 | yes | yes | yes |
| 109 @0.15 | yes | yes | yes |
| 103 @0.0 | NO | NO | NO |
| 104 @0.0 | yes | yes | yes |
Case 103 FAILS the strict rule, so by the spec its result is void. Extra check (added after the failure, so post-hoc): over 4 further uninstrumented runs of 103 the (sku, day, quantity) grid, the (sku, day, line) set, the repair moves (5) and the backlog (83,078) were identical every time; only the in-day order (seq_pos) varies between runs, so the solve is not bit-deterministic in sequencing order. 103's numbers below are shown but formally void.

## Ledgers (units): bucket -> after chunk_lots -> day-model inputs (after repair) -> final lots
| case | bucket | chunked | day-model inputs | final |
|---|---|---|---|---|
| 106 | 208,590 | 208,590 | 208,590 | 208,590 |
| 107 | 198,540 | 198,540 | 198,540 | 198,540 |
| 109 | 221,580 | 221,580 | 221,580 | 221,580 |
| 103 (void) | 208,500 | 208,500 | 161,644 | 161,644 |
| 104 | 207,510 | 207,510 | 207,510 | 207,510 |
Share of units that leave their (sku, day) cell, by stage (bucket->chunk_lots / chunk_lots->day-model inputs i.e. repair / day-model inputs->final): chunk_lots 0%, repair 100%, sequencing 0% in all 5 cases.

## Where each late batch moved (kpis["repair_moves"] and the day model's first-attempt status)
- 106: day 3: SKU-0011#0 (13,529 units) moved to day 4. Day 3 status: "exact assignment+sequencing INFEASIBLE; the bucket level's day mix cannot be realized with true changeo[vers]".
- 107: day 2: SKU-0004#0 (8,390) moved to day 3; day 3: same chunk moved to day 4. Days 2 and 3 INFEASIBLE (same message).
- 109: day 2: SKU-0001#0 (14,672) to day 3; day 3: SKU-0004#0 (26,783) to day 4. Days 2 and 3 INFEASIBLE.
- 103 (void): day 3: SKU-0002#0 (25,481) to day 4; day 4: SKU-0002#0 to day 5 and SKU-0009#0 (16,478) to day 5; day 5: SKU-0002#0 to day 6 and SKU-0010#0 (21,375) to day 6. Days 3, 4, 5 INFEASIBLE. Day 6 is past the last day, so two chunks (25,481 + 21,375 = 46,856 units) are dropped, reported as plan problems "could not be produced inside the horizon (repair moved it past the last day)"; seq_status "sequencing problems". This is the 46,856 units missing from 103's final quantity.
- 104: day 1: SKU-0000#0 (24,400) to day 2. Day 1 INFEASIBLE.

## Verdicts by the pre-stated criteria (confirm at >= 90% of moved units attributed; kill under 10%; all 5 cases needed for an overall CONFIRMED/KILLED)
- S1 repair eviction moves the batches: CONFIRMED on the 4 valid cases (106, 107, 109, 104): 100% of moved units attributed to repair_moves entries whose chunk, from-day and to-day match, and the source day's status is INFEASIBLE (not OK). On 103 the same holds numerically but the case is void under the strict validity rule, so the overall verdict is "confirmed on 4 valid cases; 103 consistent but formally void".
- S2 lot construction changes quantity or day: KILLED (0% on all 5; chunk_lots output equals bucket output per (sku, day)).
- S3 sequencing moves a chunk without a repair move: KILLED (0% on all 5; final quantities per (sku, day) equal the day-model inputs).
- S4 final assembly drops or relabels: KILLED (final equals the day-model outputs; the 46,856 units missing in 103 are dropped by the repair step at the horizon end, a S1 consequence, not by final assembly).
What is NOT answered (open): why the day mix is INFEASIBLE with true changeovers while the bucket stage thinks it fits (the bucket stage uses an aggregate changeover allowance; the day model uses the real changeover matrix). This was not measured, so no cause beyond the stage is claimed.
