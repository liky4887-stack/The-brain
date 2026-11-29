# Setup / lateness weight audit (2026-11-27, results branch monolith-results, 123 raw JSON files)

Requirement (user, Nov 26 10:35 PM and 11:19 PM): the CG setup weight (50) and the monolith calibration setup weight (27 at the time) must not differ in any comparison; every comparison shows setup and lateness weights. A comparison with different weights measures the weights.

Method: every raw JSON on `monolith-results` scanned for `weights.*`, `calibration.setup_weight`, `*.late_weight`. Code defaults read from `two_level.py` (SETUP_W 50, LATE_W 1000, EARLY_W 0.001) and from the runners on main.

| Rows | Setup weight | Lateness weight | Source in the record |
|---|---|---|---|
| calib / rerun monolith rows (root: `cs-calib*` 15 files; `rerun/` 5 files) | 2.30 to 24.83, a different value per row (EOQ-calibrated: S = TBO^2 x 0.001 x median daily demand / 2) | not recorded in these rows | `calibration.setup_weight`, `holding_weight` 0.001 |
| root `cs-easy-*`, `cs-hard-*`, `exp-hard128-*` (14 files) | NOT DETERMINABLE: no weights field and no calibration block; the runner default of the day is not recorded in the row | not recorded | none |
| `mono-plan/` mp-v1-*, mp-v2-* (12 files), `mpv2/` mp-* (6 files): the 18 retained-plan rows | 50 | 1000 (early 0.001, energy 0) | `weights` dict |
| `mono-plan/` mp-caps*, `mpv2/` caps-* (12 files), `opt/` (2) | `mp-caps*`, `caps-*`: pool-caps records, no solve, weights not applicable. `opt/`: NOT DETERMINABLE, no weights field | n/a / not recorded | none |
| CG rows `cgcb-s*` (3 files) | 50 | 1000 (early 0.001, energy 0) | `weights` (nested in a list entry) |
| CG rows `cg2-*` to `cg7-*` (17 files), `cgv2/` (6), `cgv2b/` (6), `mlt/` (3), `trace/` (19) | NOT RECORDED. Inferred, not measured: the CG runners at main call `column_generation` without `weights`, so `DEFAULT_WEIGHTS` = 50 / 1000 / 0.001 applies. Not checked at each historical SHA | `cgv2b/` and `tolb/` record `pool_bound.late_weight` = 1000 (the lateness bound, not the solver weight) | none for the solver weights |
| `revalidation/` (1) | not applicable (validation only) | n/a | n/a |

Findings (MEASURED from the records unless marked):
1. The monolith calibration rows used setup weights 2.3-24.8 (per-row), CG used 50 (inferred). Any CG-vs-calibration-monolith comparison made so far compared different weights. This is the 50 vs 27 defect.
2. Rows with `weights.setup` 50 / late 1000 (mono-plan mp-v1/mp-v2, mpv2 mp-*) are on the same weights as the CG default, so same-pool CG vs monolith comparisons on those rows (the three agreements on 100003, 200006, 700021) are weight-consistent IF the CG rows used the default (inferred).
3. Of the CG rows, only the 3 `cgcb-*` files recorded the weights they used (50/1000); the other CG rows (51 files) did not.

Status of the fix:
- Done in this change: `cg_trace.py` passes `WEIGHTS` explicitly to the solver, seals them in the manifest (`weights`) and shows them in the class name ("weights setup 50/late 1000"). Test fails on the old runner, passes on the new. Applies to NEW rows only.
- Not done: old CG rows cannot be corrected (weights not recorded); `coupled_comparison.py`, `coupled_cg_scaling.py` do not yet record weights; the monolith calibration path still uses per-row EOQ setup weights, so a CG row and a calibration monolith row are still not comparable by construction. A guard that refuses a comparison with unequal weights does not exist. All CG numbers stay "pre weight-fix, not a claim".

## Choice made (2026-11-27, decided by the agent under the user's standing rule "results, not decisions"; reversible)

- New CG-vs-monolith comparison rows use the SAME weights on both sides, the defaults 50 / 1000 / 0.001 (early), the same as the 18 retained plans. All three CG runners and `coupled_comparison.py` now pass them explicitly and record them.
- Old calibration monolith rows (per-row EOQ setup weight 2.3-24.8) are kept as they are and labelled NON-COMPARABLE with CG. The guard `brain_core/guards/weights_guard.py` returns `calibration_weights_not_comparable` for them, `weights_differ_not_comparable` for two rows that declare different weights, and `weights_not_recorded` (never a silent pass) when a row declares none.
- Reason: it keeps the 18 validated plans and every same-pool agreement usable without re-running the calibration rows, and it needs no new runs (no spend).
- To reverse: run CG at the calibration row's S (pass `ObjectiveWeights(setup=S)` in the runner) and compare only rows whose `weights` match; the guard needs no change.
- Not wired: no code path compares a CG row with a monolith row automatically (the comparisons are made in reports), so `compare_weights` is a helper to call before filing a comparison, not an automatic stop. Tested on real raw rows from the results branch (the retained plan compares clean with a CG row at the defaults; a calibration row is flagged) when that branch is checked out locally; skipped in CI.
- `coupled_dual` (Lagrangian) has no weights argument and uses solver defaults; recorded in its row as `weights_note`.

## Same-pool CG rerun with recorded weights (2026-11-28, MEASURED)

Class: pools 0.9/0.9, n=2, 7 days, linking-M v2 (caps-v2 pools), CG wall 900 s, cap 400 iterations, concurrency 3, codespace 4 cores. CG code SHA 9615471 (ci green), weights 50/1000/0.001 sealed in each row. Monolith rows: `codespace-results/mpv2/mp-SEED.json`, SHA 821b8ed, weights 50/1000/0.001, limit 300 s, Optimal, gap 0. Each pair was compared through `benchmarks/compare_cg_monolith.py`: `weights_verdict: weights_comparable`, `pools_verdict: pools_same` (CG pools_hash equals the hash computed from the monolith caps file). Raw: monolith-results `codespace-results/wfix/`.

| Seed | CG status | Iter | CG wall | CG value | Monolith objective | Monolith minus CG | Relative |
|---|---|---|---|---|---|---|---|
| 100003 | converged (exact pricing) | 116 | 257.9 s | 134,176,888.217 (converged master LP) | 134,177,450.883 | 562.67 | 4.19e-6 |
| 200006 | stalled, bound flat (progress guard) | 247 | 460.9 s | 152,746,440.316 (last valid bound, NOT converged) | 152,747,200.117 | 759.80 | 4.97e-6 |
| 700021 | converged (exact pricing) | 203 | 413.3 s | 147,326,980.061 (converged master LP) | 147,327,889.439 | 909.38 | 6.17e-6 |

Worst row: 700021, relative 6.17e-6 (mean of the three 5.1e-6). In all three the CG value is not above the monolith optimum (valid bound), and none of the 3 runs had pool findings.

What this settles, and what it does not:
- The CG numbers with recorded weights are identical to the old unrecorded cgv2b rows (same 134,176,888.217 / 152,746,440.316 / 147,326,980.061 values to 3 decimals). So for these three seeds the inference "the old CG rows ran at the default weights 50/1000/0.001" is now consistent with a measurement: the same code path at recorded 50/1000/0.001 reproduces them. It is not proven for the other old rows (other seeds, sizes, pool factors).
- Agreement with the monolith at the same weights holds for these 3 seeds only (CG LP below the integer optimum by 4-6e-6 relative, consistent with an integrality gap, not a weight effect).
- 200006 stalls again at the same bound; it is the seed `tol_rel` handled (explicit option, not default).
- The old cgv2 / cgv2b / mlt / trace / cg2-cg7 rows still carry no weights and still do not count as results. Only rows from SHA 9615471 or later with weights in the manifest count.
- No weight difference was found for these seeds, so no old CG comparison is removed on this evidence. The calibration monolith rows (per-row EOQ setup weights 2.3-24.8) stay non-comparable with CG.


## CG vs monolith, 6 more seeds (run 46174161341, SHA d2e7c50)
Class: pools 0.9/0.9, n=2, 7 days, linking-M v2, weights 50/1000/0.001 (both sides, in rows). CG 900 s, monolith 600 s, side by side on one 4-vCPU Actions runner (not wall-comparable with codespace rows). Raw: monolith-results codespace-results/wfix2/.
Guard: every pair weights_comparable and pools_same (hash matched per pair).

| seed | pools_hash | guard (weights/pools) | CG converged LP | monolith objective | monolith status | mono wall s | rel_diff |
|---|---|---|---|---|---|---|---|
| 300009 | aeb5b7a5ca972328 | weights_comparable / pools_same | 2295.41 (86 it, converged certified) | 2735.76 | Time limit (incumbent), gap 12.39% | 600.0 | 16.1% |
| 400012 | 5535f5a3209663d0 | weights_comparable / pools_same | 1980.45 (92 it, converged certified) | 2439.93 | Time limit (incumbent), gap 4.49% | 600.0 | 18.8% |
| 500015 | f93f841ff8f35ccb | weights_comparable / pools_same | 1945.13 (90 it, converged certified) | 2353.37 | Optimal, gap 0.00% | 589.4 | 17.3% |
| 600018 | ae9d0c72262ef285 | weights_comparable / pools_same | 2043.06 (54 it, converged certified) | 2452.77 | Time limit (incumbent), gap 12.11% | 600.0 | 16.7% |
| 800024 | 8a60844c25683c38 | weights_comparable / pools_same | 2268.58 (91 it, converged certified) | 2669.81 | Time limit (incumbent), gap 7.95% | 600.0 | 15.0% |
| 900027 | 2ac84e7e9d50b3d7 | weights_comparable / pools_same | 2175.05 (89 it, converged certified) | 2605.35 | Time limit (incumbent), gap 7.07% | 600.0 | 16.5% |

rel_diff = (monolith - CG LP) / monolith. Worst 18.8%, mean 16.8%. Only seed 500015 is a proven optimum; the other five are time-limited incumbents (gap > 0), not optima.
Result: the 4e-6 agreement of seeds 100003/200006/700021 does NOT carry to these seeds. The CG value is a converged LP value and sits 15-19% (of the monolith value) below the monolith integer value. The guard shows weights are not the cause here. Not measured: why. Hypothesis only: integrality gap of the setup terms (uncoupled sum for 500015 is 1721.7, physical lateness bound 0, so lateness does not dominate the objective as it did at ~1e8). The earlier agreement is therefore scoped to lateness-dominated instances.

## Physical lateness bound on more classes (benchmarks/physical_bound_classes.py, SHA d2e7c50, linking-M v2, n=2, 7 d, weights 50/1000/0.001)
Any validator-passed plan must have backlog >= bound; monolith run with a short limit (10-15 s, local, 2 cores), so some plans are incumbents (still a valid test). Bound 0 = vacuous (cannot fail).

| supplier/labor | seed | bound | plan backlog | monolith status | verdict |
|---|---|---|---|---|---|
| 0.75/0.8 | 100003 | 323265.859 | 323265.859 | Optimal | holds |
| 0.75/0.8 | 200006 | 393892.632 | 393892.632 | Optimal | holds |
| 0.75/0.8 | 400012 | 510.812 | 510.812 | time limit (incumbent) | holds |
| 0.75/0.8 | 500015 | 0.000 | 0.000 | time limit (incumbent) | holds_vacuous_bound_0 |
| 0.9/0.9 | 100003 | 134175.336 | 134175.336 | Optimal | holds |
| 0.9/0.9 | 200006 | 152744.682 | 152744.682 | Optimal | holds |
| 0.9/0.9 | 400012 | 0.000 | 0.000 | time limit (incumbent) | holds_vacuous_bound_0 |
| 0.9/0.9 | 500015 | 0.000 | 0.000 | time limit (incumbent) | holds_vacuous_bound_0 |
| 1.0/1.0 | 100003 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |
| 1.0/1.0 | 200006 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |
| 1.0/1.0 | 400012 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |
| 1.0/1.0 | 500015 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |
| 1.1/1.1 | 100003 | 0.000 | 0.000 | time limit (incumbent) | holds_vacuous_bound_0 |
| 1.1/1.1 | 200006 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |
| 1.1/1.1 | 400012 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |
| 1.1/1.1 | 500015 | 0.000 | 0.000 | Optimal | holds_vacuous_bound_0 |

Result: 5 non-vacuous holds of 16 rows, 11 vacuous (bound 0, cannot fail), 0 violated. This is NOT "tested on 16 rows". Not measured: classes beyond pools 0.75/0.8, 0.9/0.9, 1.0/1.0, 1.1/1.1; n>2; other linking-M. Seeds 300009 and 600018 are not in the table: the local runs were cut by my time budget before reaching them (seeds tested: 100003, 200006, 400012, 500015). Only 5 rows are non-vacuous, all in the binding classes.

## Where the CG-LP vs monolith difference sits (gap_decomp, run 46177418331, code SHA b919149, same-seed guard)
Class: pools 0.9/0.9, n=2, 7 d, linking-M v2, weights 50/1000/0.001. Each pair passed the guard first: weights_comparable and pools_same (hash equal to the cmp row of the same seed). Monolith 600 s, one job per 4-vCPU runner (NOT the same concurrency as run 46174161341, so incumbents differ: 500015 was Optimal at 589.4 s there and hit the limit with gap 2.49% here, same objective 2353.37).

| seed | monolith LP relaxation | CG converged LP | monolith integer (status, gap) | setups x50 | late | early | uncoupled sum |
|---|---|---|---|---|---|---|---|
| 300009 | 1863.90 | 2295.41 | 2735.76 (time limit, incumbent, gap 12.37%) | 34 = 1700 | 0 | 1035.76 | 2041.01 |
| 400012 | 1863.97 | 1980.45 | 2439.93 (time limit, incumbent, gap 3.91%) | 29 = 1450 | 0 | 989.93 | 1690.16 |
| 500015 | 1667.49 | 1945.13 | 2353.37 (time limit, incumbent, gap 2.49%) | 33 = 1650 | 0 | 703.37 | 1721.71 |
| 600018 | 1793.92 | 2043.06 | 2452.77 (time limit, incumbent, gap 12.11%) | 31 = 1550 | 0 | 902.77 | 1798.42 |
| 800024 | 1993.81 | 2268.58 | 2669.81 (time limit, incumbent, gap 7.74%) | 33 = 1650 | 0 | 1019.81 | 2030.41 |
| 900027 | 1980.96 | 2175.05 | 2605.35 (time limit, incumbent, gap 7.32%) | 30 = 1500 | 0 | 1105.35 | 1913.45 |

Reading (measured ordering, every seed): monolith LP relaxation < CG converged LP < monolith integer value. A relaxation value below the integer value is the expected ordering (that difference is an integrality gap); a CG value ABOVE the monolith value would be the error, and it did not occur in 0 of 12 comparisons (6 here, 6 in run 46174161341). The CG bound is tighter than the plain LP relaxation on all 6 seeds. In every incumbent the late term is 0 and the cost is setups (29-34 setups x 50) plus early production, so these instances are setup/early dominated, not lateness dominated.
Not measured: the CG integer master value on the same columns (it needs the CG run to export its columns; not done), so "the remaining difference is integrality of setups" is a hypothesis consistent with the decomposition, not confirmed. The monolith values are time-limited incumbents (gap > 0) so they overstate the optimum by an unknown amount up to the gap; a 3300 s monolith run on 300009, 600018, 400012 is separate (see below when recorded).
Scope: the 4e-6 CG-vs-monolith agreement holds only on the 3 lateness-dominated instances (100003, 200006, 700021, pools 0.9/0.9). CG is not claimed to converge to the integer optimum anywhere else; the weight question is not closed outside those 3.

## Monolith at 3300 s vs the 600 s incumbents (run 46178759926, SHA 43ef3dd) - CROSS-RUN
Class: pools 0.9/0.9, n=2, 7 d, linking-M v2, weights 50/1000/0.001 (in rows), pools_hash per row equal to the earlier rows of the same seed. One job per 4-vCPU runner, 1 solver thread. The 600 s incumbents come from different runs (46174161341 and 46177418331, different concurrency and machine load), so this is a cross-run comparison, not a trajectory of one solve (the same-row trajectory run, MONO_TRAJECTORY=1, is separate).

| seed | 3300 s status | objective | gap at 3300 s | nodes | wall s | 600 s incumbent (run 46174161341, gap) | 600 s incumbent (run 46177418331, gap) | proven distance of the 600 s incumbent to the optimum | CG converged LP | optimum vs CG LP |
|---|---|---|---|---|---|---|---|---|---|---|
| 300009 | time limit, incumbent | 2728.06 | solver gap 8.26% at the limit (not a distance to the optimum) | 1224175 | 3300.2 | 2735.76 (12.39%) | 2735.76 (12.37%) | optimum unknown, between 2502.78 and 2728.06, so the 600 s incumbent is 7.70 to 232.98 above it | 2295.41 | optimum unknown, between 2502.78 and 2728.06; CG LP 2295.41 is below that whole range |
| 400012 | Optimal | 2436.63 | 0.00% | 352168 | 1437.0 | 2439.93 (4.49%) | 2439.93 (3.91%) | exactly 3.30 (0.14% of the optimum) for run 46174161341; 3.30 for run 46177418331 | 1980.45 | optimum 2436.63 vs CG 1980.45: CG LP is 18.7% below a PROVEN optimum |
| 600018 | time limit, incumbent | 2429.53 | solver gap 9.48% at the limit (not a distance to the optimum) | 660092 | 3300.1 | 2452.77 (12.11%) | 2452.77 (12.11%) | optimum unknown, between 2199.32 and 2429.53, so the 600 s incumbent is 23.24 to 253.45 above it | 2043.06 | optimum unknown, between 2199.32 and 2429.53; CG LP 2043.06 is below that whole range |

Reading: 400012 is the only seed where the monolith is proven optimal within 3300 s (1437 s, 352,168 nodes). Its 600 s incumbent was within 0.1% of the optimum, so on this seed the 15-19% CG-vs-monolith difference is NOT incumbent slack: the CG converged LP sits 18.7% below a proven optimum, a measured integrality gap of the CG bound. On 300009 and 600018 the monolith is still not optimal at 3300 s ; the optimum is unknown and only bracketed (300009: between 2502.78 and 2728.06; 600018: between 2199.32 and 2429.53), and part of the 600 s difference is incumbent slack of unknown size within those brackets. No single percentage is written for these two seeds: the optimum is unknown, so the distance of the incumbents and of the CG LP to it is only bracketed. Not measured: the optimum on 300009 and 600018; the cause of the integrality gap on 400012 (setup integrality remains a hypothesis; the deciding measurement, the CG integer master on the same columns, is not built).
Scope: n=3 seeds, one class. The 4e-6 agreement stays scoped to 100003/200006/700021.

## Monolith trajectory, same row (run 46184113438, SHA 1ccd270, MONO_TRAJECTORY=1, limit 3300 s) - a NEW run, cross-run to 46178759926
Incumbent and bound read from the HiGHS log of the same solve (values as printed by HiGHS). Pools 0.9/0.9, n=2, v2, weights 50/1000/0.001, pools_hash equal to earlier rows.

| seed | status at end | t=60 s: bound / incumbent | 600 s | 1800 s | 3300 s (or end) | nodes |
|---|---|---|---|---|---|---|
| 300009 | time limit, incumbent | 2269.53 / 2798.01 (t=58.3) | 2397.10 / 2735.76 (t=589.3) | 2445.64 / 2735.76 (t=1799.3) | 2478.53 / 2735.76 (t=3300.0) | 775160 |
| 400012 | Optimal | 2180.45 / 2495.92 (t=54.0) | 2330.44 / 2439.93 (t=598.8) | 2436.63 / 2436.63 (t=1642.3) | 2436.63 / 2436.63 (t=1642.3) | 352168 |
| 600018 | time limit, incumbent | 2073.18 / 2452.77 (t=59.0) | 2155.75 / 2452.77 (t=599.5) | 2158.65 / 2429.53 (t=1798.3) | 2199.32 / 2429.53 (t=3300.0) | 660092 |

Reading: on 300009 and 600018 the bound is still rising at 3300 s (300009: 2269.53 -> 2397.10 -> 2445.64 -> 2478.53; 600018: 2073.18 -> 2155.75 -> 2158.65 -> 2199.32), so it has not flattened; the incumbent of 300009 did not change after 589 s (2735.76), while the incumbent of 600018 improved between 600 and 1800 s (2452.77 to 2429.53) and was then flat; no general statement about incumbents being flat is made. 400012 was solved to optimality at 1642 s in this run (1437 s in run 46178759926). This run's 300009 incumbent at 3300 s (2735.76) differs from run 46178759926 (2728.06): different runs, different machine load (775,160 vs 1,224,175 nodes), so wall times and node counts are not comparable. Across both runs of the same instance (same pools_hash), the optimum of 300009 is unknown, between 2502.78 (best bound seen) and 2728.06 (best incumbent seen); of 600018, between 2199.32 and 2429.53. No single percentage is written.


## CG integer master on the same columns (cg_integer_master, run 46189485505, SHA 03eb58e)
Guard per pair FIRST: all 6 pairs weights_comparable and pools_same (pools_hash equal to the reference monolith row of the same seed). Pools 0.9/0.9, n=2, 7 d, v2, weights 50/1000/0.001. CG 900 s limit, integer master 600 s limit, one job per runner. All 6 CG runs: converged (certified: exact pricing), final master artificial usage 0.

| seed | CG LP | reference (source, status) | integer master UB over the generated columns | columns per plant | final master: support / fractional lambdas per plant |
|---|---|---|---|---|---|
| 400012 | 1980.45 | 2436.63 (monolong, Optimal) | 7.60753e+08 | [91, 89] | 13/13 (max 0.47) ; 16/16 (max 0.25) |
| 300009 | 2295.41 | 2728.06 (monolong, incumbent, not optimum) | 1.33672e+09 | [80, 86] | 14/14 (max 0.31) ; 13/13 (max 0.28) |
| 600018 | 2043.06 | 2429.53 (monolong, incumbent, not optimum) | 1.61809e+09 | [53, 49] | 14/14 (max 0.54) ; 11/11 (max 0.26) |
| 500015 | 1945.13 | 2353.37 (wfix2, Optimal) | 1.72495e+09 | [87, 89] | 15/15 (max 0.32) ; 16/16 (max 0.45) |
| 800024 | 2268.58 | 2669.81 (wfix2, incumbent, not optimum) | 1.76609e+09 | [86, 91] | 15/15 (max 0.23) ; 18/18 (max 0.37) |
| 900027 | 2175.05 | 2605.35 (wfix2, incumbent, not optimum) | 1.05326e+09 | [77, 71] | 16/16 (max 0.18) ; 13/13 (max 0.19) |

What the numbers show: (a) CG LP is below the reference on all 6 (never above; 0 of 6 errors). (b) In every final master all supported lambdas are fractional (11-18 columns per plant, max lambda 0.18-0.54): the LP optimum is a genuine fractional combination of many plant plans. (c) The best one-column-per-plant integer combination of the generated columns costs 1.05e9 to 1.77e9 on 5 seeds and 7.6e8 on 400012 (760,752,988.9), i.e. 3.1e5 to 6.6e5 times the REFERENCE monolith objective of the same seed (the ratio is to that reference, which is the proven optimum only on 400012 and 500015, not to a bound): no cheap feasible integer combination exists inside the generated column set.
What it does NOT show: the integer master is only an upper bound over plans buildable from those columns. Its failure to reproduce the proven optimum 2436.63 on 400012 shows that the generated column set lacks the optimal combination; by itself it neither confirms nor refutes any cause of the CG-LP gap. Not measured in run 46189485505: the integer master solver status (integer_master did not return it then; fixed in the next commit, re-run pending), whether adding columns around the optimum changes the result, a branch-and-price or cut result. v3/cuts stay parked.
Hypotheses, kept separate: (H1, earlier wording) "setup integrality" as the cause: not tested by this; the CG columns come from plant MIP pricing (exact pricing), so integrality of each plant's setups is already inside the CG LP and H1 as worded is doubtful. (H2, the working hypothesis, labelled as such) convexification across the shared pool rows: consistent with (b) and (c), not confirmed. 4e-6 agreement stays scoped to 100003/200006/700021.

### Integer master solve record (run 46191027864, SHA 5d530b6)
Guard per pair first: all 6 weights_comparable and pools_same; CG certified in all 6. The integer master was solved to proven optimality over the generated columns on every seed (status Optimal, gap 0, 0 nodes, 0.001-0.002 s, limit 600 s), so the UB below is the exact minimum over plans buildable from these columns, not a time-limited incumbent.

| seed | CG LP | IM over generated columns (Optimal, gap 0) | reference objective (status) |
|---|---|---|---|
| 400012 | 1980.45 | 7.60753e+08 | 2436.63 (Optimal) |
| 300009 | 2295.41 | 1.33672e+09 | 2728.06 (incumbent, not optimum) |
| 600018 | 2043.06 | 1.61809e+09 | 2429.53 (incumbent, not optimum) |
| 500015 | 1945.13 | 1.72495e+09 | 2353.37 (Optimal) |
| 800024 | 2268.58 | 1.76609e+09 | 2669.81 (incumbent, not optimum) |
| 900027 | 2175.05 | 1.05326e+09 | 2605.35 (incumbent, not optimum) |

Reading: on these seeds the set of columns CG generated contains no integer combination (one column per plant) that is feasible and cheap; the best one costs 1.05e9 to 1.77e9 (7.6e8 on 400012), proven optimal over the set. So the non-reproduction of 2436.63 on 400012 is now "the generated column set contains no cheap feasible combination", an exact statement about the set. It still does not identify the cause of the CG-LP gap, and it does not show that no column set could reproduce the optimum. H2 (convexification across the shared pool rows) remains the working hypothesis, unconfirmed; H1 is dropped as a stated cause.

## Integer master with extra columns (cg_im_extra_columns, run 46191244291, SHA 3d6b039) - LABELLED TEST
Guard per pair first: 400012 and 500015 both weights_comparable and pools_same; CG certified (400012: 91+89 columns, LP 1980.45; 500015: 87+89 columns, LP 1945.13). Reference objective: 400012 2436.63 (Optimal, 3300 s run), 500015 2353.37 (Optimal, run 46174161341). Class: pools 0.9/0.9, n=2, 7 d, v2, weights 50/1000/0.001. Every row below: integer master status Optimal, gap 0 over the columns in that row (exact minimum over the set). Ratio = UB / reference objective.

| seed | configuration | columns added per plant | IM UB | ratio to reference |
|---|---|---|---|---|
| 400012 | CG columns only | 0 | 7.60753e+08 | 312216 |
| 400012 | (b) monolith incumbent alone, limit 10s | 1 | 2546.62 | 1.04514 |
| 400012 | (b) monolith incumbent alone, limit 60s | 1 | 2495.92 | 1.02433 |
| 400012 | (b) monolith incumbent alone, limit 120s | 1 | 2439.93 | 1.00136 |
| 400012 | (b) monolith incumbent alone, limit 300s | 1 | 2439.93 | 1.00136 |
| 400012 | (c) cumulative, first 1 incumbents (10,60,120,300 s order) | 1 | 2546.62 | 1.04514 |
| 400012 | (c) cumulative, first 2 incumbents (10,60,120,300 s order) | 2 | 2495.92 | 1.02433 |
| 400012 | (c) cumulative, first 3 incumbents (10,60,120,300 s order) | 3 | 2439.93 | 1.00136 |
| 400012 | (c) cumulative, first 4 incumbents (10,60,120,300 s order) | 4 | 2439.93 | 1.00136 |
| 400012 | (a) TRIVIAL: proven-optimal plan added | 1 | 2436.63 | 1 |
| 500015 | CG columns only | 0 | 1.72495e+09 | 732967 |
| 500015 | (b) monolith incumbent alone, limit 10s | 1 | 2429.36 | 1.03229 |
| 500015 | (b) monolith incumbent alone, limit 60s | 1 | 2362.1 | 1.00371 |
| 500015 | (b) monolith incumbent alone, limit 120s | 1 | 2362.1 | 1.00371 |
| 500015 | (b) monolith incumbent alone, limit 300s | 1 | 2362.1 | 1.00371 |
| 500015 | (c) cumulative, first 1 incumbents (10,60,120,300 s order) | 1 | 2429.36 | 1.03229 |
| 500015 | (c) cumulative, first 2 incumbents (10,60,120,300 s order) | 2 | 2362.1 | 1.00371 |
| 500015 | (c) cumulative, first 3 incumbents (10,60,120,300 s order) | 3 | 2362.1 | 1.00371 |
| 500015 | (c) cumulative, first 4 incumbents (10,60,120,300 s order) | 4 | 2362.1 | 1.00371 |
| 500015 | (a) TRIVIAL: proven-optimal plan added | 1 | 2353.37 | 1 |

Each added column is a whole feasible plan from an independent monolith solve (incumbents at 10/60/120/300 s, all time-limited, not optimal; the 2400 s solve ended Optimal on both seeds: 400012 in 1577.6 s, 500015 in 667.9 s). Adding a complete feasible plan makes the master's UB at most that plan's cost by construction, so rows (b) and (c) reproduce the added incumbent's own cost: the UB equals it, and (c) is a step function of which incumbents are added and in what order. Row (a) is trivial: it shows only that the master selects the optimum when the optimum is in the set (UB equals the reference up to 3e-9 relative, solver tolerance).
What each row shows: the UB reached, with IM status, per added column. What it does NOT show: it does not show that CG generates such columns or would with more iterations; it is not a measure of CG's distance from a sufficient column set (the count depends on which independent columns are added and in what order; with 2 seeds and one class there is no spread); and it does not identify a cause. In particular "few columns suffice" is not read as "CG is close", and "many" would not be read as "the generation gap is large". H2 (convexification across the shared pool rows) remains the working hypothesis, unconfirmed; H1 dropped.

## Warm-start CG (cg_warmstart, run 46195976312, SHA d3bc672) - LABELLED TEST
Guard per job first: all 4 weights_comparable and pools_same. Class: pools 0.9/0.9, n=2, 7 d, v2, weights 50/1000/0.001. Seed columns = the plant projections of an independent monolith incumbent (10 s or 60 s limit, time-limited, NOT optimal, NOT a CG result), the ONLY starting columns of CG. References: 400012 2436.63 (Optimal), 500015 2353.37 (Optimal).

| seed | seed plan (monolith limit) | seed plan cost | CG status (iterations, columns per plant) | CG LP | CG LP minus unseeded LP | IM over all columns incl. seed (Optimal, gap 0) | IM over CG-generated columns only (seed removed) |
|---|---|---|---|---|---|---|---|
| 400012 | 10 s | 2546.62 | converged (certified: exact pricing) (82 it, [79, 82]) | 1980.454619 | 1.73e-08 | 2546.62 (ratio 1.0451) | integer master INFEASIBLE |
| 400012 | 60 s | 2495.92 | converged (certified: exact pricing) (75 it, [75, 73]) | 1980.454619 | -9.65e-09 | 2495.92 (ratio 1.0243) | integer master INFEASIBLE |
| 500015 | 10 s | 2429.36 | converged (certified: exact pricing) (79 it, [79, 77]) | 1945.130592 | 2.41e-08 | 2429.36 (ratio 1.0323) | integer master INFEASIBLE |
| 500015 | 60 s | 2362.10 | stalled: bound flat (progress guard) (172 it, [173, 171]) | 1945.130593 | 1.96e-07 | 2362.10 (ratio 1.0037) | integer master INFEASIBLE |

What each number shows. (1) The converged CG LP is the same as the unseeded LP to within 2e-7 on all 4 runs (the LP optimum does not depend on the starting columns), as expected; on 500015 with the 60 s seed CG ended "stalled: bound flat (progress guard)", NOT certified, after 172 iterations, so that LP is a measured number, not a certified bound. (2) The integer master over ALL columns returns exactly the seed plan's cost on all 4 runs: the columns CG generated, in combination with the seed, never gave a feasible plan cheaper than the seed plan; the master (Optimal, gap 0) is the exact minimum over that set. So seeding did not suffice, in this sense only: the integer master over the generated columns (plus the seed) did not reach the reference; the UB stayed at 1.0451/1.0243 (400012) and 1.0323/1.0037 (500015) times the reference, i.e. at the seed plan's own cost. (3) Over the CG-generated columns alone (seed removed), the integer master is infeasible. This is true only for the master over the CG columns present, not for all possible columns. The LP over the same columns is feasible with zero artificial (see the next section), so it is the 0-1 selection (one column per plant), not the LP, that fails; the cause is NOT proven.
What it does NOT show: it does not show that pricing can never produce the columns of an optimal plan, nor the cause of the CG-LP gap; two seeds, one class, two seed plans each. Reading rule: seeding an incumbent shows only that the master can use a plan that is planted, not that pricing generates it; here the planted plan was never improved. H2 is unconfirmed (consistent with, not tested here) (convexification across the shared pool rows): the LP optimum is a fractional combination, and the integer combinations of the priced columns are no better than the planted plan or infeasible. H1 dropped. Open: whether branch-and-price (branching on the master) closes the gap; not built.

## Diagnosis of the integer-master infeasibility (cg_im_diag, runs 46198207468 SHA 75a7740 and 46199050414 SHA b10e153) - LABELLED TEST
Guard per job first: weights_comparable, pools_same (400012: 36 pool rows; 500015: 34). Full-length CG, seed = monolith incumbent (10 s), seeds 400012 and 500015 only. Raw: monolith-results codespace-results/cgdiag/. The 14-iteration smoke values (3.33, 0.145) are NOT problem bounds and are not used.

Master structure: pool rows (material,day / labor,day: usage <= cap) plus one convexity row per plant; there is no demand-cover row (unmet demand is paid as lateness inside each column's cost).

| seed | column set | CG master (CG code's own solve) objective | artificial after last iteration | fractional weights / nonzero | plain integer master | elastic integer master (min normalised pool violation, violated rows) |
|---|---|---|---|---|---|---|
| 400012 | unseeded, all | 1980.454619 | 0.0 | 29 / 29 | 760,752,988.93 (late 760,751,112 of it) | 0, 0 |
| 400012 | seeded, all | 1980.454619 | 0.0 | 29 / 29 | 2546.62 (= seed plan) | 0, 0 |
| 400012 | seeded, seed column removed | 1980.454619 | 0.0 | 29 / 29 | INFEASIBLE (HiGHS status 8) | 1.702, 17 rows |
| 500015 | unseeded, all | 1945.130592 | 0.0 | 31 / 31 | 1,724,945,692.32 | 0, 0 |
| 500015 | seeded, all | 1945.130592 | 0.0 | 31 / 31 | 2429.36 (= seed plan) | 0, 0 |
| 500015 | seeded, seed column removed | 1945.130592 | 0.0 | 31 / 31 | INFEASIBLE (HiGHS status 8) | 1.632, 12 rows |

The second run (b10e153) reproduced the first (75a7740) for the elastic values (1.702 / 1.632) and the pools. No pool row has slack > 0 in the LP of any of the 6 sets, so no rows to name there. Largest violations in the elastic integer pick (supplier pool, cap, usage), 400012: (RAW-04, day 6) 30,008.7 / 33,343.0; (RAW-00, 5) 33,466.9 / 37,185.5; (RAW-01, 5) 137,171.2 / 152,412.5; (RAW-01, 4) 21,772.8 / 24,192.0; (RAW-02, 4) 21,772.8 / 24,192.0. 500015: (RAW-03, 5) 69,429.2 / 97,912.5; (RAW-01, 4) 74,163.6 / 82,404.0; (RAW-00, 6) 69,325.2 / 77,028.0; (RAW-03, 4) 45,501.8 / 50,557.5; (RAW-05, 3) 70,686.0 / 78,540.0. This is the pick that minimises total normalised violation, not the only violated set.

Unseeded integer master (~7.6e8 and ~1.7e9): real plan cost, no penalty. 400012 = plant-0 column 13 + plant-1 column 1; plant-1 column 1 makes 104,436 units against 464,920 normal; late term 760,751,112 of 760,752,989 (validator problems 0). These are columns priced while the first master still used artificial pool borrowing ("iter 0: master used artificial columns"); seeded CG never generates such columns on 400012.

What this shows: over the generated columns the LP is feasible with zero artificial and the 0-1 selection is not (seed removed). What it does not show: the cause. H2 remains unconfirmed and untested; H1 doubtful. Not shown for any other seed.

## Branch-and-price: tiny-instance gate FAILED (branch feat/bp SHA 34b2f1a, WIP, NOT merged) - LABELLED TEST
Decision (user, 29 Nov 2026): stop. 400012 and 500015 were NOT run, nothing is tuned further, and the code stays unmerged on feat/bp. The cause of the failure is unmeasured.

What was built: branching on the setup binary of the most fractional plant (fixed before the first result); a child fixes y=0 (no production of that sku-day) or y=1 (at least 1 unit) in the plant's pricing MIP; node column generation with exact pricing; a leaf is an integral setup pattern, aggregated and gated by the independent validator. Two node orders: depth first (the design) and best bound first (allowed by the user, search change only).

Gate rule: B&P must equal the monolith (Optimal) on a tiny instance, at factors 0.98, 0.95 and 0.9, with the same limits. Instance: 2 plants, 8 SKUs, 7 days, caps = factor x uncoupled usage; B&P wall 300 s, rel_gap 0, pricing 30 s, root CG max 60 iterations; two jobs on 2 cores at the same time (wall times not comparable across rows). The instances are lateness-dominated (costs 1e6 to 1e7), unlike 400012.

| factor | monolith (Optimal) | root LP | node order | nodes | incumbent (ratio to monolith) | LB | gap | status |
|---|---|---|---|---|---|---|---|---|
| 0.98 | 3,057,190.74 | 3,056,907.21 | depth first | 1891 | 6,250,639.90 (2.044) | 3,056,907.21 | 51.1% | incumbent found, not proven within limit |
| 0.98 | 3,057,190.74 | 3,056,907.21 | best bound | 1061 | 3,626,588.71 (1.186) | 3,057,189.88 | 15.7% | incumbent found, not proven within limit |
| 0.95 | 7,641,339.74 | 7,641,080.93 | depth first | 428 (68 s, stopped by a node that did not converge; run before the duplicate-column fix, not repeated) | 22,011,037 (2.88) | 7,641,080.93 | 65.3% | incumbent found, not proven; not at the same limits |
| 0.95 | 7,641,339.74 | 7,641,080.93 | best bound | 1169 | none | 7,641,335.97 | n/a | no solution found within limit |
| 0.9 | 15,814,087.55 | 15,813,856.50 | depth first | not finished (stopped for time) | no number | no number | no number | not measured |
| 0.9 | 15,814,087.55 | 15,813,856.50 | best bound | 1236 | 15,814,087.553 (1.0000, equal to 1e-9 relative) | 15,814,087.553 | 0.0000% | incumbent found, not proven within limit (wall limit 300 s) |
| 1.0 (non-binding) | 791.4 | 791.4 | depth first | 1 | 791.4 | 791.4 | 0 | tree exhausted, certified (trivial, no coupling) |

Result: B&P does not match the monolith on the gate under either node order (0.98 and 0.95 fail with both; 0.9 matches in value only and is not closed within the limit). Time-limit exits are written "no solution found within limit" or "not proven within limit", never "infeasible".

Not measured: the cause of the failure (pricing time per node, branching rule quality, nodes needed, node order effects are all unmeasured); depth first at 0.9; 400012 and 500015 (stopped by the user's rule). Known defects: a pricing duplicate-column loop was found and fixed in the WIP code (a column already in the master is no longer re-added; counted per node); the gap-0 prune tolerance is NOT fixed (at 0.9 the incumbent equals the bound but open nodes with equal bound were not pruned; why is unconfirmed) and is not to be addressed without a new decision.


## Branch-and-price: tiny-instance gate RERUN (feat/bp2 SHA 9a83087, WIP, NOT merged) - LABELLED TEST
Decision (user, 29 Nov 2026): one rerun after fixing the gap-0 defect only; stop and write up if it fails; 400012 only if the gate passes at all three factors. It did not pass. 400012 and 500015 were NOT run. Nothing further is tuned. Cause of the failures: unmeasured.

The defect, MEASURED (not the guessed tolerance): on the 0.9 best-bound row of the first gate (feat/bp 34b2f1a) the tree ended with 162 open nodes, all with an inherited bound above the incumbent (incumbent minus bound between -1.63e7 and -6.3e5). The code pruned a node only after solving its LP, never when popping it by the bound inherited from its parent, so the wall limit was spent on nodes that could not improve the incumbent. Fix: close a node at pop when its inherited bound reaches the incumbent (within the gap). Fail-before test: tests/test_branch_price.py::test_open_node_with_inherited_bound_above_incumbent_is_not_solved (fails with the old code, passes with the fix). Branching variable, model, weights, pools and guard unchanged.

Gate rule (unchanged): B&P equals the monolith (Optimal) on the tiny instance at factors 0.98, 0.95 and 0.9, same limits. Instance: 2 plants, 8 SKUs, 7 days, caps = factor x uncoupled usage; B&P wall 300 s, rel_gap 0, pricing 30 s, root CG max 60 iterations; two jobs at a time on 2 cores. Ratio is to the monolith objective (Optimal each time), not a bound. A first launch of this rerun was discarded: the sandbox was suspended between tool calls (3:59 CPU minutes in 10 wall minutes), so the 300 s wall clock was not comparable; the rows below come from a second launch kept active throughout. Raw rows: monolith-results 4a9e0c1, codespace-results/bpgate2/ (this also holds the first gate's 0.9 best-bound diagnostic row).

| factor | monolith | node order | nodes | incumbent (ratio to monolith) | LB | gap | status | open nodes at end | uncertified nodes | first incumbent |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.98 | 3,057,190.74 | best bound | 1029 | 3,626,588.71 (1.186249) | 3,057,189.54 | 15.70% | incumbent found, not proven within limit (wall limit inside node); gap 15.7007% | 889 | 1 | node 362, 153.75 s |
| 0.98 | 3,057,190.74 | depth first | 1867 | 6,250,639.90 (2.044570) | 3,056,907.21 | 51.09% | incumbent found, not proven within limit (wall limit 300s); gap 51.0945% | 30 | 0 | node 73, 25.99 s |
| 0.95 | 7,641,339.74 | best bound | 1150 | none | 7,641,334.36 | n/a | no solution found within limit (wall limit 300s) | 1151 | 0 | none |
| 0.95 | 7,641,339.74 | depth first | 1833 | 7,641,388.94 (1.000006) | 6,660,952.16 | 12.83% | incumbent found, not proven within limit (wall limit inside node); gap 12.8306% | 13 | 1 | node 63, 13.7 s |
| 0.9 | 15,814,087.55 | best bound | 1373 | 15,814,087.55 (1.000000) | 15,814,087.55 | 0.00% | tree exhausted: incumbent proven within the 0% gap | 0 | 0 | node 419, 140.35 s |
| 0.9 | 15,814,087.55 | depth first | 2490 | 39,808,133.61 (2.517258) | 15,813,856.50 | 60.27% | incumbent found, not proven within limit (wall limit 300s); gap 60.2748% | 35 | 0 | node 82, 28.82 s |

Result: the gate FAILS. Only one of six rows closes: 0.9 with best bound first (tree exhausted, incumbent equals the monolith to 1e-13 relative, 1373 nodes, first incumbent at node 419, 140 s). 0.98 and 0.95 fail with best bound first (0.98: ratio 1.186, gap 15.7%; 0.95: no solution found within limit). Depth first fails on all three (0.98 ratio 2.045; 0.95 ratio 1.0000064 but gap 12.8% and not proven; 0.9 ratio 2.517). Limit exits are written "no solution found within limit" or "not proven within limit", never "infeasible". The 0.98 best-bound row and the 0.95 depth-first row each had one node cut by the wall inside its column generation (counted in "uncertified nodes").

Not measured: the cause of the failures at 0.98 and 0.95 (pricing time per node, branching rule quality, nodes needed, interaction of the node order are all unmeasured); how the 0.9 best-bound result depends on the 300 s limit; 400012 and 500015. Fully independent of this gate: nothing here says anything about 400012.

Decision (user, 29 Nov 2026, 11:33): stop B&P here, no more tuning. Only the 0.9 best-bound row closes (ratio 1.0000000000000113 to the monolith, tree exhausted, proven). The other five rows do not close within the limits; cause unmeasured. The prune-at-pop fix is measured only on the 0.9 row and is not evidence that B&P solves the gate. feat/bp2 stays WIP and unmerged. Reopening B&P is the user's decision and needs new evidence.

## B&P branching-variable measurement (instrumentation only, 29 Nov 2026)

Decision (user, 29 Nov 2026, 11:48): one measurement, no code behaviour change, no rule switch and no gate rerun before his next word. Code: feat/bp2-instr aeb4bff (feat/bp2 9a83087 plus probes; NOT merged). Raw rows: monolith-results 9e26b61, codespace-results/bpinstr/. Class: tiny gate instance (2 plants, 8 SKUs, 7 days), factors 0.98 and 0.95, best-bound order, search wall 300 s, rel_gap 0, pricing 30 s, root CG 60 it, setup-binary branching unchanged, 2 jobs at a time on 2 cores. Scope: these two instances only.

Method. At each of the first 30 solved nodes, up to 8 candidate setup binaries (5 most fractional plus 3 spread over the rest) were each branched both ways and the child master was solved by exact column generation on a COPY of the column pool. Move = child converged LP minus node LP. The probes do not touch the search state; their time is added to the search deadline (reported wall of ~580-610 s = 300 s search + ~280-310 s probes). Non-alteration check: 25 nodes, 0.98 best-bound, probes on for 8 nodes vs off: node-by-node identical branch labels and LP values (25 of 25; files bpinstr/gate_offt_* and gate_onT_*). It was not checked at 300 s wall (wall-limited runs depend on timing). All 460 (0.98) and 470 (0.95) probed child LPs converged; all certified.

Rows (search part identical in rule to the failed gate; not comparable with the earlier gate rows, the node counts differ slightly: timing):
| factor | monolith | status | nodes | UB ratio to monolith | first incumbent | root LP below monolith by |
|---|---|---|---|---|---|---|
| 0.98 | 3,057,190.74 | incumbent found, not proven within limit | 1061 | 1.18625 | node 362 (search time about 150 s; 460 s recorded includes probe time) | 283.53 |
| 0.95 | 7,641,339.74 | no solution found within limit | 1171 | none | none | 258.81 |
The 0.98 row reports gap 162.3% with LB -2,260,719.54: the LB is the minimum over open nodes and the node cut by the wall carries a weak Farley bound. It is not comparable with the 15.7% of the earlier row; cause of the difference not investigated.

Results (probed nodes only, 30 per instance; tables below):
- Rank of the rule's variable among the 8 probed candidates by the smaller child move (1 = best): 0.98: rank 1 at 13 of 30 nodes, rank 2 at 7, rank 3-8 at 10. 0.95: rank 1 at 14, rank 2 at 4, rank 3-8 at 12.
- At 11 (0.98) and 9 (0.95) of 30 nodes, the chosen variable has a child that moves the LP by less than 1 (value in the LP units of the objective), while a probed alternative moves both children more.
- Scale: root LP is 283.53 (0.98) and 258.81 (0.95) below the monolith. The smaller child move is mostly 0 to about 47 at the probed nodes for both the chosen and the best probed variable, with the other child large (10^5 to 10^6) or also small. The largest smaller-child move over all probed candidates is about 47.
- Over all real children solved in the search (0.98: 1059, 0.95: 1169): median LP move vs the parent 40.7 (0.98) and 35.2 (0.95); 160 (0.98) and 123 (0.95) moved by less than 1.

NOT measured: any search with another rule (so "another rule closes the gate" is a hypothesis, untested); candidates beyond the 8 probed per node; nodes after the 30th; the effect of node order; the cause of the 0.98/0.95 failures. The measurement shows only how much the LP moves for the probed candidates, on these two instances.

#### Factor 0.98 (monolith 3057190.74, root LP 3056907.21, root LP below monolith by 283.53)

Per probed node (first 30 solved nodes). Move = child LP minus node LP (certified converged LP). Chosen = rule's variable (most fractional). Rank = rank of the chosen variable among the probed candidates (8 per node) by the smaller of its two child moves (1 = largest).

| node | node LP | chosen (plant,sku,day) zbar | chosen move y=0 / y=1 | best probed (plant,sku,day) zbar | best move y=0 / y=1 | rank of chosen |
|---|---|---|---|---|---|---|
| 1 | 3056907.21 | (1,SKU-0005,2) 0.229 | 832488.92 / 38.54 | (1,SKU-0005,2) 0.229 | 832488.92 / 38.54 | 1 |
| 2 | 3056945.75 | (1,SKU-0000,1) 0.924 | 1320789.51 / 0.76 | (1,SKU-0000,2) 0.076 | 1.07 / 45.97 | 2 |
| 3 | 3889396.13 | (1,SKU-0000,1) 0.897 | 488311.43 / 0.22 | (1,SKU-0000,1) 0.897 | 488311.43 / 0.22 | 1 |
| 4 | 3056946.51 | (0,SKU-0000,1) 0.750 | 8.43 / 1.94 | (1,SKU-0006,2) 0.095 | 3.06 / 44.82 | 3 |
| 5 | 4377735.26 | (1,SKU-0005,1) 0.550 | 1994755.30 / 16.65 | (1,SKU-0000,2) 0.126 | 1420894.78 / 43.69 | 5 |
| 6 | 3056948.45 | (1,SKU-0003,2) 0.066 | 12.15 / 46.69 | (1,SKU-0003,2) 0.066 | 12.15 / 46.69 | 1 |
| 7 | 3056954.94 | (0,SKU-0000,0) 0.718 | 2047289.68 / 3.31 | (1,SKU-0003,1) 0.176 | 15.93 / 39.62 | 3 |
| 8 | 3056960.59 | (0,SKU-0000,2) 0.282 | 802683.96 / 35.91 | (0,SKU-0000,2) 0.282 | 802683.96 / 35.91 | 1 |
| 9 | 3056995.14 | (1,SKU-0000,2) 0.053 | 1.52 / 47.30 | (1,SKU-0000,2) 0.053 | 1.52 / 47.30 | 1 |
| 10 | 3056958.25 | (1,SKU-0003,1) 0.176 | 15.93 / 39.62 | (1,SKU-0003,1) 0.176 | 15.93 / 39.62 | 1 |
| 11 | 5104244.62 | (0,SKU-0005,1) 0.889 | 125.49 / 0.00 | (1,SKU-0003,1) 0.100 | 1.36 / 44.29 | 2 |
| 12 | 3056974.17 | (0,SKU-0001,1) 0.326 | 15.30 / 33.70 | (1,SKU-0006,1) 0.162 | 797799.51 / 40.00 | 2 |
| 13 | 3056997.87 | (1,SKU-0000,2) 0.076 | 2.10 / 46.18 | (1,SKU-0003,2) 0.066 | 10.78 / 46.69 | 2 |
| 14 | 3859644.56 | (1,SKU-0006,2) 0.075 | 2.16 / 45.60 | (1,SKU-0006,2) 0.075 | 2.16 / 45.60 | 1 |
| 15 | 3056996.51 | (1,SKU-0006,2) 0.095 | 3.06 / 44.83 | (1,SKU-0006,2) 0.095 | 3.06 / 44.83 | 1 |
| 16 | 3056989.47 | (1,SKU-0005,1) 0.589 | 1069269.34 / 20.54 | (1,SKU-0006,1) 0.162 | 797799.51 / 40.00 | 2 |
| 17 | 3057007.87 | (0,SKU-0007,0) 0.210 | -0.00 / 39.51 | (1,SKU-0006,1) 0.162 | 797799.51 / 40.00 | 5 |
| 18 | 3057010.01 | (0,SKU-0007,0) 0.347 | -0.00 / 31.21 | (1,SKU-0006,1) 0.162 | 797799.51 / 40.00 | 8 |
| 19 | 4126258.81 | (0,SKU-0007,0) 0.210 | -0.00 / 39.51 | (1,SKU-0006,1) 0.162 | 797794.54 / 41.49 | 6 |
| 20 | 3056996.66 | (1,SKU-0006,2) 0.114 | 1345892.95 / 44.30 | (1,SKU-0006,2) 0.114 | 1345892.95 / 44.30 | 1 |
| 21 | 3057042.44 | (0,SKU-0003,0) 0.058 | 3.06 / 47.08 | (0,SKU-0003,0) 0.058 | 3.06 / 47.08 | 1 |
| 22 | 3056999.57 | (1,SKU-0003,1) 0.100 | 0.84 / 44.99 | (1,SKU-0000,2) 0.076 | 1345895.05 / 46.18 | 2 |
| 23 | 3057041.33 | (1,SKU-0001,0) 0.064 | 0.00 / 46.71 | (0,SKU-0004,1) 0.983 | 63.71 / 0.41 | 5 |
| 24 | 4402889.61 | (1,SKU-0004,1) 0.883 | 114.36 / -0.00 | (1,SKU-0002,1) 0.931 | 105.58 / 0.71 | 4 |
| 25 | 3057040.96 | (1,SKU-0004,1) 0.928 | 294327.38 / -0.00 | (1,SKU-0002,1) 0.947 | 121.93 / 0.71 | 7 |
| 26 | 3056999.97 | (1,SKU-0004,1) 0.885 | 294300.14 / -0.00 | (1,SKU-0006,2) 0.114 | 1345890.21 / 44.30 | 6 |
| 27 | 3057044.04 | (1,SKU-0003,2) 0.066 | 10.78 / 46.69 | (1,SKU-0003,2) 0.066 | 10.78 / 46.69 | 1 |
| 28 | 3057000.41 | (1,SKU-0006,1) 0.103 | 969196.57 / 44.85 | (1,SKU-0000,2) 0.076 | 1345895.57 / 46.18 | 2 |
| 29 | 3057044.56 | (1,SKU-0000,2) 0.076 | 1345895.05 / 46.18 | (1,SKU-0000,2) 0.076 | 1345895.05 / 46.18 | 1 |
| 30 | 3056999.97 | (1,SKU-0006,2) 0.114 | 1345890.21 / 44.30 | (1,SKU-0006,2) 0.114 | 1345890.21 / 44.30 | 1 |

#### Factor 0.95 (monolith 7641339.74, root LP 7641080.93, root LP below monolith by 258.81)

Per probed node (first 30 solved nodes). Move = child LP minus node LP (certified converged LP). Chosen = rule's variable (most fractional). Rank = rank of the chosen variable among the probed candidates (8 per node) by the smaller of its two child moves (1 = largest).

| node | node LP | chosen (plant,sku,day) zbar | chosen move y=0 / y=1 | best probed (plant,sku,day) zbar | best move y=0 / y=1 | rank of chosen |
|---|---|---|---|---|---|---|
| 1 | 7641080.93 | (1,SKU-0005,2) 0.573 | 2081222.30 / 21.33 | (1,SKU-0005,2) 0.573 | 2081222.30 / 21.33 | 1 |
| 2 | 9722303.23 | (1,SKU-0003,2) 0.190 | 0.00 / 40.49 | (1,SKU-0000,1) 0.858 | 71.21 / 0.55 | 3 |
| 3 | 7641102.26 | (1,SKU-0000,2) 0.191 | 2.68 / 39.91 | (1,SKU-0000,2) 0.191 | 2.68 / 39.91 | 1 |
| 4 | 7641142.17 | (0,SKU-0000,1) 0.350 | 3.47 / -0.00 | (1,SKU-0000,1) 0.798 | 46832.26 / 10.09 | 8 |
| 5 | 7641104.94 | (0,SKU-0000,1) 0.296 | 3.47 / 7.32 | (1,SKU-0006,2) 0.285 | 3364744.51 / 35.74 | 3 |
| 6 | 7641112.27 | (1,SKU-0006,2) 0.285 | 3364737.18 / 35.74 | (1,SKU-0006,2) 0.285 | 3364737.18 / 35.74 | 1 |
| 7 | 7641108.41 | (0,SKU-0000,0) 0.296 | 843243.86 / 8.26 | (1,SKU-0006,2) 0.285 | 3364741.04 / 35.74 | 2 |
| 8 | 7641116.68 | (1,SKU-0006,2) 0.285 | 3364744.51 / 35.74 | (1,SKU-0006,2) 0.285 | 3364744.51 / 35.74 | 1 |
| 9 | 8484352.27 | (1,SKU-0006,2) 0.214 | 2521497.18 / 37.70 | (1,SKU-0006,2) 0.214 | 2521497.18 / 37.70 | 1 |
| 10 | 11005849.45 | (1,SKU-0003,2) 0.250 | 0.79 / 36.93 | (1,SKU-0002,2) 0.132 | 1.78 / 33.78 | 3 |
| 11 | 7641148.01 | (1,SKU-0003,2) 0.165 | 27.89 / 41.74 | (1,SKU-0003,2) 0.165 | 27.89 / 41.74 | 1 |
| 12 | 11005861.19 | (1,SKU-0003,2) 0.343 | 0.79 / 27.88 | (1,SKU-0003,2) 0.343 | 0.79 / 27.88 | 1 |
| 13 | 7641152.42 | (1,SKU-0003,2) 0.165 | 26.95 / 41.74 | (1,SKU-0003,2) 0.165 | 26.95 / 41.74 | 1 |
| 14 | 7641145.65 | (1,SKU-0003,1) 0.320 | 8.63 / 34.01 | (1,SKU-0000,1) 0.798 | 46832.45 / 10.09 | 2 |
| 15 | 7641142.17 | (1,SKU-0000,1) 0.798 | 46832.25 / 10.09 | (1,SKU-0003,2) 0.165 | 35.22 / 41.73 | 2 |
| 16 | 7687974.43 | (1,SKU-0005,1) 0.414 | 750973.33 / 29.10 | (0,SKU-0006,1) 0.085 | 174334.73 / 39.63 | 5 |
| 17 | 7641152.26 | (1,SKU-0003,2) 0.165 | 35.22 / 41.73 | (1,SKU-0003,2) 0.165 | 35.22 / 41.73 | 1 |
| 18 | 7641154.28 | (1,SKU-0006,1) 0.329 | 10.29 / 33.55 | (1,SKU-0006,1) 0.329 | 10.29 / 33.55 | 1 |
| 19 | 7641179.65 | (0,SKU-0000,0) 0.296 | 843247.30 / 8.27 | (0,SKU-0003,0) 0.146 | 11.91 / 29.47 | 3 |
| 20 | 7641175.90 | (0,SKU-0000,2) 0.704 | 2006711.83 / 14.78 | (0,SKU-0000,2) 0.704 | 2006711.83 / 14.78 | 1 |
| 21 | 7641189.74 | (1,SKU-0004,1) 0.866 | 95858.82 / 0.00 | (1,SKU-0000,1) 0.969 | 3599051.96 / 0.55 | 4 |
| 22 | 7641187.48 | (0,SKU-0000,2) 0.704 | 2006708.52 / 14.78 | (0,SKU-0000,2) 0.704 | 2006708.52 / 14.78 | 1 |
| 23 | 7641194.00 | (0,SKU-0003,0) 0.146 | 7.66 / 42.70 | (0,SKU-0003,0) 0.146 | 7.66 / 42.70 | 1 |
| 24 | 7641179.37 | (0,SKU-0000,2) 0.704 | 2006713.69 / 14.78 | (0,SKU-0000,2) 0.704 | 2006713.69 / 14.78 | 1 |
| 25 | 7641194.16 | (1,SKU-0001,0) 0.124 | 0.00 / 42.33 | (1,SKU-0003,1) 0.088 | 5.15 / 45.58 | 4 |
| 26 | 7641164.57 | (0,SKU-0000,0) 0.296 | 843236.74 / 8.26 | (0,SKU-0006,1) 0.085 | 165248.94 / 45.57 | 3 |
| 27 | 7641187.82 | (1,SKU-0000,0) 0.417 | -0.00 / 27.51 | (1,SKU-0000,1) 0.381 | 3432746.66 / 10.09 | 8 |
| 28 | 8484401.31 | (0,SKU-0007,0) 0.211 | -0.00 / 38.20 | (1,SKU-0006,2) 0.205 | 2422981.70 / 37.86 | 4 |
| 29 | 7641172.83 | (1,SKU-0006,2) 0.277 | 3266221.51 / 35.29 | (0,SKU-0006,1) 0.085 | 165249.62 / 45.57 | 2 |
| 30 | 7641208.13 | (0,SKU-0007,0) 0.251 | -0.00 / 37.46 | (0,SKU-0006,1) 0.045 | 165248.57 / 46.44 | 7 |

### B&P gap 162% versus 15.7% at 0.98 best-bound: a bound-reporting question (user decision 29 Nov 2026, 12:07)

This is a REPORTING question. No search change, no code change, no rerun. Source: the node logs in monolith-results codespace-results/bpinstr/ (this run) and the summary rows of codespace-results/bpgate2/ (earlier run; it did not store a node log).

Measured, 0.98 best-bound instrumented row (UB 3,626,588.71, monolith 3,057,190.74 proven optimal):
- The wall limit fell inside node 1061 (status wall after 2 CG iterations, 0.3 s of node time). That node was popped with inherited bound 3,057,189.88 (its parent's bound). The code set its stored bound to the Farley value of the unfinished node, -2,260,719.54, instead of keeping the inherited bound. The global LB is the minimum over open nodes, so it became -2,260,719.54 and the gap 162.3%.
- A bound below the inherited bound is not usable: the inherited bound 3,057,189.88 is a valid lower bound (it is below the proven optimum by 0.86).
- Reconstruction, labelled as derived and not re-run: in best-bound order the popped node has the smallest inherited bound among open nodes, so with the wall node kept at its inherited bound the global LB is 3,057,189.88 and the gap (UB - LB)/UB = 15.70%. This agrees with the earlier row (LB 3,057,189.54, gap 15.7007%, 1029 nodes), where the wall-cut node had no usable Farley value and kept its inherited bound.
- The 0.95 row shows the Farley value of a wall-cut node can also be invalid on the other side: node 1171 got 11,013,956.48, above the proven optimum 7,641,339.74, so it is not a lower bound at all. It did not change the reported LB (7,641,335.99, valid, below the optimum) only because the global LB is a minimum.
- Conclusion (measured): the 162% is a bound-reporting artefact of using an unfinished node's Farley value as its bound. The search itself (nodes, incumbent 3,626,588.71, ratio 1.18625) is unchanged by it. With the artefact removed the 0.98 best-bound row is still not proven: gap 15.70%.

Not measured: why the Farley value of the unfinished node is invalid (0.98: far below, 0.95: above the optimum); whether the other earlier gate rows (0.98 dfs, 0.95 dfs, 0.9 rows) had the same artefact (their node logs were not stored; their reported LB values were not re-derived); a fix is not implemented (a proposed reporting rule, not applied: a node cut by the wall keeps its inherited bound).

Decision (user, 29 Nov 2026, 12:09): B&P is closed. The gap reported for unfinished (cut) nodes had a reporting defect; the correct gap for the 0.98 best-bound row is 15.70% (derived, not re-run). The fix is not applied unless B&P is reopened.

## H2 ladder: where the CG-vs-monolith gap appears (cg_h2_ladder, run 46254615446, SHA 384cf98) - LABELLED TEST

Decision (user, 29 Nov 2026, 12:52): measure which pool rows carry the CG-LP gap; H2 (convexification across the shared pool rows) is the working hypothesis and was not confirmed before this. Code: feat/h2-ladder 384cf98 (benchmarks/cg_h2_ladder.py, workflow cg-h2; no solver code changed). Raw rows: monolith-results 41594ff, codespace-results/h2ladder/ (10 files). Class: n=2, 7 d, linking-M v2, weights 50/1000/0.001, seeds 400012 and 500015 only; one job per 4-vCPU ubuntu-latest runner (runnervm3lb7s family), 1 solver thread; CG limit 900 s (all 10 CG runs converged, certified, final artificial 0); monolith limit 600 s, gap target 0, LP relaxation on the same model. Guard per row first: weights_comparable on all 10 rows. pools_hash equals the reference row only for the base class (0.9/0.9, pools_same true on both seeds); the other 8 rows use different pools on purpose (not a refusal; each row names its pools).

Pool configuration is set by the supplier and labor factors (factor 1e6 = the rows exist but never bind). U = sum of the plants priced alone (pool rows ignored). D = converged CG LP. M = monolith integer at 600 s.

| seed | pools (supplier/labor factor) | U (plants alone) | CG LP D (certified, it) | monolith LP relax | monolith integer M (status, gap) | monolith bound | (M-D)/M | IM over CG columns |
|---|---|---|---|---|---|---|---|---|
| 400012 | none binding (1e6/1e6) | 1690.16 | 1690.16 (certified, 1) | 1344.01 | 1690.16 (Optimal, gap 0.00%) | 1690.16 | -0.00% | 1690.16 |
| 400012 | 1.0/1.0 | 1690.16 | 1690.16 (certified, 1) | 1585.69 | 1690.16 (Optimal, gap 0.00%) | 1690.16 | -0.00% | 1690.16 |
| 400012 | labor 0.9 only (1e6/0.9) | 1690.16 | 1924.49 (certified, 29) | 1702.29 | 2003.99 (Optimal, gap 0.00%) | 2003.99 | 3.97% | 6.26541e+08 |
| 400012 | supplier 0.9 only (0.9/1e6) | 1690.16 | 1922.76 (certified, 84) | 1801.48 | 2353.92 (Optimal, gap 0.00%) | 2353.92 | 18.32% | 1.11491e+09 |
| 400012 | 0.9/0.9 (base class) | 1690.16 | 1980.45 (certified, 92) | 1863.97 | 2439.93 (time limit, gap 4.11%) | 2339.69 | 18.83% | 7.60753e+08 |
| 500015 | none binding (1e6/1e6) | 1721.71 | 1721.71 (certified, 1) | 1195.13 | 1721.71 (Optimal, gap 0.00%) | 1721.71 | -0.00% | 1721.71 |
| 500015 | 1.0/1.0 | 1721.71 | 1721.71 (certified, 1) | 1442.60 | 1721.71 (Optimal, gap 0.00%) | 1721.71 | -0.00% | 1721.71 |
| 500015 | labor 0.9 only (1e6/0.9) | 1721.71 | 1877.73 (certified, 20) | 1604.16 | 1976.88 (Optimal, gap 0.00%) | 1976.88 | 5.02% | 8.54481e+08 |
| 500015 | supplier 0.9 only (0.9/1e6) | 1721.71 | 1914.41 (certified, 94) | 1570.52 | 2321.23 (time limit, gap 4.87%) | 2208.26 | 17.53% | 1.25423e+09 |
| 500015 | 0.9/0.9 (base class) | 1721.71 | 1945.13 (certified, 90) | 1667.49 | 2353.37 (time limit, gap 2.33%) | 2298.52 | 17.35% | 1.72495e+09 |

(M-D)/M uses the monolith incumbent M. Where the monolith was cut by the limit (base class both seeds, supplier-only 500015) M is an incumbent with gap > 0, so the true optimum lies in [monolith bound, M]. Measured lower side: D is below the monolith bound in every such row (400012 base: D 1980.45 < bound 2339.69; 500015 base: D 1945.13 < bound 2298.52; 500015 supplier-only: D 1914.41 < bound 2208.26), so D is strictly below the optimum by at least 15.3%, 15.4% and 13.3% of the bound respectively. The 1.0/1.0 class is vacuous (D = U exactly: the plants' uncoupled optima already fit the caps, so no row binds); it is not a coupled test.

What was measured:
1. With no binding pool row (1e6/1e6 and 1.0/1.0) D = M = U on both seeds (Optimal, gap 0) and the integer master over the CG columns equals D: there is no gap and the CG column set contains the optimum. The gap needs binding pool rows.
2. With only the labor rows at 0.9: D is 3.97% (400012, M Optimal) and 5.02% (500015, M Optimal) below M.
3. With only the supplier rows at 0.9: D is 18.32% (400012, M Optimal 2353.92) and 17.53% (500015, M incumbent, gap 4.87%) below M. These are about the size of the base-class gap (18.83% and 17.35% on incumbents). So in these two instances the supplier rows carry most of the gap and the labor rows a small part; the two sets of rows together are not additive in an obvious way (not tested beyond these configurations).
4. In every configuration with a binding row the integer master over the CG columns is 6e8 to 1.7e9 (real plan cost from junk first-round columns, as in the earlier diagnosis), i.e. no cheap one-column-per-plant combination exists in the generated set; with no binding row it equals D.
5. Rows with a positive dual in the final CG master: base 30 of 36 (400012) and 30 of 34 (500015); supplier-only 26 and 24; labor-only 6 and 6; none 0.

What this shows and does not show. It shows that the gap is created by the shared pool rows (no binding row: gap 0, with exact CG columns) and that on these two seeds the supplier-material rows carry most of it. That is consistent with H2 and rules out the gap being a property of the plants alone (the "none" rows reproduce D = M = U). It does NOT show the mechanism: that the LP optimum is a fractional combination that time-shares pool capacity (convexification) is consistent with the earlier measured fractional weights and the infeasible integer master, but this ladder does not isolate it; by construction any gap between the DW bound and the integer optimum can only come from the linking rows, so the ladder narrows WHERE, not WHY. Not measured, with reasons: other pool factors than 0.9 and 1.0 (no run was made; each row costs a 900 s CG plus a 600 s monolith); other seeds and n > 2 (the class is fixed to the existing reference rows); the true optimum for the base and supplier-only 500015 rows (the 600 s monolith is not proven); the split of the supplier-row effect by material or day (no per-row relaxation run); whether branch-and-price or cuts close it (B&P was closed by the user; cuts are item 4).
