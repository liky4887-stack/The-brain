# Spec C results: why does the bucket stage accept a day mix the day stage proves INFEASIBLE?

**DIAGNOSIS ONLY.** Not a benchmark row, no product code/default/weight/limit change, no merge, no 225-run rerun. Any fix to the bucket model is a separate decision for the owner with its own spec. Spec: SPEC_C.md rev 2 (commit bf2f412), approved by the owner ("موافق"), run in the order R0, R1-R4.

Environment: Linux-6.1.189+-x86_64-with-glibc2.35, Python 3.10.12, HARNESS_SHA ad5411fd1993cc488d229137a3f72141a5540ff0, linking M = v1 (product default), per-case budget 30 s (bucket 0.8, day 0.2), same machine for all runs. Cases 106, 107, 109 at margin 0.15, case 104 at margin 0.0 (as in Spec A); 103 excluded (void in Spec A).

## Validity
- Two full captures per case: grid (sku/line/day/qty), repair moves, and every day-stage call input and status were bit-identical in all 4 cases. A third run (post-hoc script below) reproduced every R3/R4 result.
- R0 reproduced INFEASIBLE on all 6 repaired days, so n = 6 (not 4). Thresholds on n = 6: 75% = 5 of 6, 50% = 3 of 6, 25% = at most 1 of 6.
- Unit: the first INFEASIBLE attempt of each repaired day. Case 106: 1 day, 107: 2, 109: 2, 104: 1.

## Per-day table (minutes; capacity = 2 lines x 1440)
| case | day | chunks | R0 | prod min / capacity | bucket flat reserve | true changeover in final plan | overflow = prod + true chg - cap | R1 | R2 | R3 | R4 | POST-HOC R5 extra min/line |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 106 (m=0.15) | 3 | 6 | INFEASIBLE | 2375 / 2880 | 432 | 30 | -475 | n/a | INFEASIBLE | INFEASIBLE | FEASIBLE | 30 |
| 107 (m=0.15) | 2 | 5 | INFEASIBLE | 2426 / 2880 | 432 | 0 | -454 | n/a | INFEASIBLE | FEASIBLE | INFEASIBLE | 30 |
| 107 (m=0.15) | 3 | 6 | INFEASIBLE | 2730 / 2880 | 432 | 180 | 30 | n/a | INFEASIBLE | FEASIBLE | INFEASIBLE | 150 |
| 109 (m=0.15) | 2 | 5 | INFEASIBLE | 2225 / 2880 | 432 | 30 | -625 | n/a | INFEASIBLE | FEASIBLE | FEASIBLE | 30 |
| 109 (m=0.15) | 3 | 6 | INFEASIBLE | 2974 / 2880 | 432 | 120 | 214 | n/a | INFEASIBLE | INFEASIBLE | INFEASIBLE | 300 |
| 104 (m=0.0) | 1 | 5 | INFEASIBLE | 2732 / 2880 | 0 | 120 | -28 | n/a | INFEASIBLE | FEASIBLE | INFEASIBLE | 180 |

R3 = changeover durations replaced by the per-state minimum incoming duration. R4 = line capacity + true changeover on that line from the final repaired plan. R5 (POST-HOC, added after run 1, not used for verdicts) = smallest uniform extra capacity per line, in 30-minute steps up to 720, that makes the day FEASIBLE.

## Two things the spec got wrong or left open (disclosed)
1. SPEC PREMISE WAS WRONG for C1: I wrote that the bucket model charges a lower bound (_min_incoming_changeover). The code does not. The bucket model charges NO per-state changeover; it reserves a flat share of line capacity, cap_eff = cap_min x (1 - chg_allowance) (two_level.py lines 363-373). The min-incoming bound is used only in the repair-pressure rule and the pin fallback. So "bucket_charged_changeover" is read as that flat reserve (15% of 2880 = 432 min/day for margin 0.15, 0 for case 104). That reading is post-hoc.
2. R4's capacity increment is measured on the FINAL repaired plan, which no longer contains the evicted chunk, so it understates the changeover of the infeasible mix (it is 0 on 107 day 2). R4 is therefore a weak probe of C2.

## Verdicts per the pre-stated criteria (n = 6 days; 3-of-4-style results are weak evidence)
- C1 (bucket under-counts changeover): overflow > 0 on 2 of 6 days (107 d3, 109 d3), threshold 5 of 6 -> NOT CONFIRMED. R3 flips INFEASIBLE to FEASIBLE on 4 of 6 days (below 5 of 6). With the flat-reserve reading, reserve >= true changeover on 5 of 6 days -> KILLED by the "killed if >= 75%" clause (post-hoc reading of "bucket-charged", see 1 above). Honest label: the under-count hypothesis as written is not supported; changeover matters on 4 of 6 days (R3) but the flat reserve is larger than the true changeover of the final plan on 5 of 6.
- C2 (still INFEASIBLE after capacity + full true changeover): INFEASIBLE after R4 on 4 of 6 days (threshold 3 of 6) -> CONFIRMED by the criterion, WEAK: n = 6, one day from the threshold, and R4 adds 0 minutes on 107 d2 (see 2 above). Not a clean result.
- C3 (chunk/lot granularity): R2 flips 0 of 6 -> KILLED (threshold at most 1 of 6). The code has no minimum-run rule, so none was removed.
- C4 (BOM timing): BOM timing was not active on any of the 6 days (link_bom off by default) -> KILLED on all 6 by rule.
- C5 (line eligibility mismatch): 0 of 6 days have a bucket line outside the day stage's eligible set -> KILLED.
- C6: not triggered as a label, but the cause is NOT established: no hypothesis is cleanly confirmed.

## Descriptive facts (not hypothesis verdicts)
- Production minutes alone fit the capacity on 5 of 6 days (109 d3 does not; prod/cap in the table), yet the day is INFEASIBLE at 5-6 chunks of up to half a line-day each. Overflow = prod + true changeover - capacity is > 0 on only 2 of 6.
- POST-HOC R5: the missing capacity is small: 30 min per line on 3 of 6 days, 150, 180 and 300 on the others (a 1440-minute line). So the infeasible day mixes miss by a few percent of a line-day, mostly, which is consistent with a packing-plus-changeover edge case at the bucket's 15% flat reserve, but that is an observation, not a tested cause.
- All the evidence is from 4 synthetic S cases from one generator. Nothing here explains the S-class losses beyond these cases.

Files: SPEC_C.md, diag_why.py (pre-registered run), why_trace_run1.json (raw), diag_why_r5.py + why_trace_posthoc_r5.json (post-hoc R5 added after run 1; also reproduces run 1 results).
