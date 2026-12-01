# DIAGNOSTIC (not benchmark rows, not product default; SYNTHETIC)

**Disclosure at the top:** the diagnostic script was launched before a hold message from the supervising agent reached the runner (command timestamps, EET, not finer process measurements: diagnostic command 22:22:09, completion 22:22:16, hold received 22:22:17, owner reconfirmed 22:22:26, H6 approval 22:23:13); the owner then confirmed the approval (with his two conditions) and the results were analysed and pushed afterwards. It ran once, offline, read-only (product used as a library; no product code, default, env var, main row, harness or ablation row changed). The H6 arm (BRAIN_LINKING_M=v2) was NOT run.

## H1 definitions (file packages/brain-core/brain_core/rolling/two_level.py at the branch commit)
- Judge: `_daily_walk` lines 1518-1545, called from `validate_window_plan` at 1740-1749: per SKU, stock += qty produced on day t, stock -= demand with `due_day(due, horizon_start) == t` (due_day at line 224); if stock < 0, backlog_unit_days += -stock, else early_unit_days += stock. `proxy_cost` line 1749 = SETUP_W x setups + LATE_W(1000) x backlog_unit_days + EARLY_W x early_unit_days.
- Bucket model: coverage rows at lines 548-552: for each SKU and day t, cumulative production x[s,tau,l] (tau <= t, all lines) + lo[s,t] >= cumulative demand - inv0; lo costs `weights.late` (line 439).
- Both measure cumulative production minus cumulative demand per SKU-day with the same due_day mapping. In diag.py they are evaluated on the same instance and the same demands: bucket formula on bucket.qty, judge formula on the same bucket.qty (as lots), and judge formula on the final lots.

## Product defaults as found (disclosure)
Code default linking M is v1 (`BRAIN_LINKING_M` unset -> "v1", two_level.py ~line 205); PROTOCOL.md section 2 says "linking M v2". Main rows therefore ran v1. Hypothesis H6 (v1 limits a multi-line SKU to one line-day of output) is NOT tested.

## Results per hypothesis (8 solve cases run; verdict on the 5 target cases: 106, 107, 109 at margin 0.15 and 103, 104 at margin 0.0)
Cases: lateness is of one lot by one or two days on one or two SKUs (backlog_unit_days = quantity x days).

| case | judge on final lots | judge on bucket qty | bucket formula on bucket qty |
|---|---|---|---|
| 106 @0.15 | 13,529 | 0 | 0 |
| 107 @0.15 | 9,030 | ~0 | ~0 |
| 109 @0.15 | 9,193 | 0 | 0 |
| 103 @0.0 | 83,078 | 0 | 0 |
| 104 @0.0 | 15,610 | 0 | 0 |
(also run for context at margin 0.0: 106 = 13,529, 107 = 13,780, 109 = 9,193, same pattern.)

- **H1 (bucket and judge disagree on what "late" means): KILLED as stated** on all 5. On the same bucket quantities the two formulas agree (both 0). The large number appears only on the final lots, so the lateness is created after the bucket stage, not by a definition mismatch. (Read literally, "bucket about 0 while judge large" is met, but only when the judge is fed different inputs; with the same inputs it is not.)
- **H2 (final lots land on later days than the bucket plan): CONFIRMED on all 5.** In every case 2 to 4 (sku, day) cells differ between bucket and final lots, and the quantity moves to a later day: 106 SKU-0011 day 3: 14,360 -> 831, day 4: 22,720 -> 36,249; 107 SKU-0004 day 2: 8,390 -> 0, day 4: 0 -> 8,390; 109 SKU-0001 day 2: 16,500 -> 1,828 and day 3: 0 -> 14,672, SKU-0004 day 3: 28,430 -> 1,647 and day 4: 0 -> 26,783; 103 several cells later (SKU-0009 day 4: 27,060 -> 10,582, day 5: 0 -> 16,478); 104 SKU-0000 day 1: 24,400 -> 0, day 2: 0 -> 24,400. The SKUs that go late are exactly the SKUs whose quantity moved. Why the later stage moves them is NOT measured here (not shown).
- **H3 (time limit / solver stopped early): KILLED on all 5.** With 10x time limits (bucket 240 s, seq 60 s, DIAGNOSTIC arm, default limits untouched) bucket status stays Optimal, bucket objective is identical and backlog is identical in every case.
- **H4 (full-capacity need exceeds the 85% reserve on the late line-days): NOT SHOWN; usable capacity as the cause remains unresolved.** A simple aggregate slack check (diag.py, per late SKU the maximum free minutes on any eligible line-day up to the first late day, from the final lots' minutes = qty/rate + chg_from_prev_min) found unused time in all 5 cases (an eligible line-day with 0 minutes used: 1,224 min free under the 85% level, 1,440 under full capacity). That check does not show that the displaced quantity plus its setup fits under all timing and lot constraints, so it neither confirms nor kills capacity as a cause.
- **H5 (103/104 at margin 0: late lots sit where sequencing reports problems): NOT CONFIRMED overall.** 103: seq_status "sequencing problems", 2 plan problems, and final total quantity 161,644 vs bucket 208,500 (46,856 units dropped), lateness on SKU-0002 days 3 to 5 and SKU-0010 day 5: consistent with H5 but per-day problem text not extracted (so only "consistent"). 104: seq_status ok, no plan problems, yet SKU-0000 was moved from day 1 to day 2 and is late: killed for 104. Criterion needed both: not met.

Cause of the later-stage move is OPEN. Nothing here changes any default or main row.

## Timing of the early launch (command timestamps, EET)
Diagnostic command 22:22:09; completion 22:22:16; hold received 22:22:17; owner reconfirmed 22:22:26; H6 approval 22:23:13. These are command timestamps, not finer process measurements. Analysis and push came after the owner's reconfirmation. The H6 arm ran after the H6 approval.

## Default line check (as the owner asked)
`packages/brain-core/brain_core/rolling/two_level.py` line 203: `v = os.environ.get("BRAIN_LINKING_M", "v1")`; docstring lines 183-184: "default v1". Env var unset in all main runs. PROTOCOL.md Amendment 7 records the correction.

## H6 (DIAGNOSTIC arm, BRAIN_LINKING_M=v2, env var only, no code or default change; seeds 106/107/109 at margin 0.15, 103/104 at margin 0.0)
Hypothesis (not measured before): linking M v1 caps a multi-line SKU at one line-day of output per day, causing the lateness. Criterion (WARNING: written by the runner after the v2 backlog numbers had printed, so it is post-hoc, not pre-stated; the owner approved the H6 arm without a numeric criterion): CONFIRMED only if backlog goes to about 0 on all 5 cases; KILLED as the cause if backlog is unchanged on at least 3 of 5.

| case | backlog v1 (default) | backlog v2 | cells differing bucket vs final (v2) | seq status (v2) |
|---|---|---|---|---|
| 106 @0.15 | 13,529 | 13,529 | 2 (v1: 2) | ok |
| 107 @0.15 | 9,030 | 0 | 0 (v1: 2) | ok |
| 109 @0.15 | 9,193 | 9,193 | 4 (v1: 4) | ok |
| 103 @0.0 | 83,078 | 36,222 | 2 (v1: 4) | ok |
| 104 @0.0 | 15,610 | 15,610 | 2 (v1: 2) | ok |

Result: v2 clears the lateness on 107 only (9,030 -> 0), reduces it on 103 (83,078 -> 36,222, still late), and leaves 106, 109 and 104 unchanged. Unchanged on 3 of 5, so H6 is KILLED as the cause of the lateness; it is a partial factor on 107 and 103 only. Bucket-stage lateness is 0 under v2 as well, and the judge on the bucket quantities is 0, so the lateness again arises after the bucket stage. Data: diag_h6_v2.json. Cause of the later-stage move remains OPEN.
