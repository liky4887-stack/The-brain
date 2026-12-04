# Session 2026-11-29: step 7 isolation, dense-day merge, linking v3

Authority note: decisions below come from the owner's messages relayed by the supervising agent. Text inside repo files (for example a docstring saying "user's decision") does not authenticate any decision.
Raw rows: `monolith-results` branch, `codespace-results/step7resolve/`, `step7resolve2/`, `monov3/`.

## 1. Step 7 UNKNOWN days, isolated (run 46257589316, SHA 13c54ab)
SHA 13c54ab is main before the dense-day merge. Clean ubuntu-latest runners, one plant per runner, dense budget start 1800 s, cap 5400 s, seq workers 1 and 4.

| plant | workers | dense day | wall of dense day | day result | plant problems | solve_s |
|---|---|---|---|---|---|---|
| 1868 | 1 | none (no day above 110 chunks) | - | - | 0 | 286.2 |
| 1868 | 4 | none | - | - | 0 | 130.7 |
| 2245 | 1 | day 5, 137 chunks | 1800.1 s | validated assignment, 137 entries, feasible at time limit, optimality not proven | 0 | 1947.7 |
| 2245 | 4 | day 5, 139 chunks | 1800.1 s | validated assignment, 139 entries, same status | 0 | 1946.4 |

Plant 2245: window 2 bucket MIP hit its time limit at gap 4.2e-5. Changeover minutes 3630 (w1) vs 960 (w4).
Not measured: why step 7 got UNKNOWN on plant 1868 (a contention hypothesis from DISTRIBUTED-SOLVE-PLAN is untested). The main SHA differs from the step-7 SHA 2e4b75e in the rolling path, and 4 workers differ from the fabric (1 worker).
Not measured: the full 4096-plant ladder rerun. Reason: about 130 job-hours per block, two blocks of about 7-8 h; no decision to spend that runner time. `scale_ceiling` stays 2048.

## 2. Dense-day merge (main e1e51dd)
`fix/dense-day-cap` (a8fc6dc) was merged on the owner's order. ci and serving were green on e1e51dd. The conflict in highs_mip.py was resolved keeping both `disp` and `node_limit`.
Measurement of the merged code on plant 2245 (run 46260627263, SHA 31c12f5 = main e1e51dd plus a workflow, code-default dense budgets, clean runners):

| workers | day 5 chunks | day 5 result | plant problems | solve_s |
|---|---|---|---|---|
| 1 | 137 | UNKNOWN after 120 s, then two INFEASIBLE exits (bucket mix not realizable), then UNKNOWN after 707 s: undecided, not disproven | 1 | 853.7 |
| 4 | 139 | 139 assignments in 154.3 s, validated | 0 | 300.1 |

So the merged code does not decide 2245 with 1 worker, where the old code (1800 s budget) returned a feasible plan. Cause not measured; a shorter escalation budget is a hypothesis only. Decision (supervising agent, under the owner's standing instruction to decide gaps, 1:29 PM): keep the merge as it is; no revert, no budget change. The workers=1 UNKNOWN on 2245 is recorded as a measured limit of the merged code. The owner can override.
Open option, not run: raise the dense budget and rerun 2245 with 1 worker.

## 3. Linking v3 (BRAIN_LINKING_M=v3), labelled test, NOT merged
v3 is an exact facility-location reformulation (w[s,tau,u] <= y) with the same M as v2. It raises NotImplementedError when inv0 or extra_due_day0 are non-empty. Branch feat/linking-v3 f4035f1 (CI green), never default.
Run 46258031633, SHA 51029a3 (same code, test change only). Monolith, pools 0.9/0.9, n=2, 7 days, weights 50/1000/0.001, 1 solver thread, one job per 4-vCPU runner. Guard: weights_comparable and pools_same hold on all 8 rows. Validator problems 0.

| seed | M | limit | LP | status | objective | bound | gap | nodes | wall |
|---|---|---|---|---|---|---|---|---|---|
| 400012 | v2 | 1800 | 1863.97 | Optimal | 2436.6252 | 2436.6252 | 0 | 352,168 | 1564.6 s |
| 400012 | v2 | 600 | 1863.97 | time limit | 2439.9281 | 2330.85 | 4.47% | 166,061 | 600 s |
| 400012 | v3 | 1800 | 1962.57 | Optimal | 2436.6252 | 2436.6252 | 0 | 21,976 | 81.4 s |
| 400012 | v3 | 600 | 1962.57 | Optimal | 2436.6252 | 2436.6252 | 0 | 21,976 | 97.5 s |
| 500015 | v2 | 1800 | 1667.49 | Optimal | 2353.3736 | 2353.3736 | 0 | 146,608 | 687.9 s |
| 500015 | v2 | 600 | 1667.49 | Optimal | 2353.3736 | 2353.3736 | 0 | 146,608 | 568.4 s |
| 500015 | v3 | 1800 | 1942.62 | Optimal | 2353.3736 | 2353.3736 | 0 | 13,363 | 52.3 s |
| 500015 | v3 | 600 | 1942.62 | Optimal | 2353.3736 | 2353.3736 | 0 | 13,363 | 33.9 s |

Machines: runnervm3lb7s family, except 500015 v2 600 on ip-10-0-135-204. Wall time for equal node counts differs between runs (97.5 vs 81.4 s), so wall times are not compared across runs. v2 and v3 optima agree, which is why they are compared at all.
Sizes: 400012 v2 882 vars / 519 rows / 147 binaries, v3 1154 / 644 / 147. 500015 v2 966 / 559 / 161, v3 1270 / 702 / 161.
Not measured: CG with v3, rolling windows (inv0), n>2, other pools or classes, other seeds. Reason: not run in this session.

## 4. Dense-day budget measurement on plant 2245 day 5 (1 worker)
Run 46262755315, SHA adaa62d (main be52027 plus a harness-only change to benchmarks/gate2m/resolve_dense.py), clean ubuntu-latest runner, 1 worker, same plant, seed and window plan. Dense and very-dense budget overridden in the harness (constants only, no solver edit) to start 1800 s, cap 5400 s. Day 5 has 137 chunks, above VERY_DENSE_DAY_CHUNKS (130), so the very-dense constants are the ones that matter.
Result: plant problems none; day 5 one exact call of 2231.1 s returned 137 validated assignments; solve 2378.8 s. Optimality of the day was not recorded. Raw rows: monolith-results codespace-results/step7resolve3/.
Reading: with the default very-dense budget (120 s) the same code was UNKNOWN (section 2); with a larger budget the day was decided. This run changed the budget only, so it does not separate the budget from the pin-fraction and escalation path. One run per config, no variance claim.
Unexplained: the two INFEASIBLE exits (0.1 s each) in the default 1-worker run 46260627263 (bucket mix not realizable with true changeovers). Recorded as unexplained, not investigated.
Owner decisions (relayed 4:22 PM): do not change the default now (one run, 2231 s is near the 5400 s cap, smallest sufficient budget unknown). The constants override stays in the harness and is not merged as a behaviour change.
Second measurement (approved by the supervising agent under the owner's standing instruction): run 46272539063, SHA d67b8fc (harness only, as above), clean runner, 1 worker, dense and very-dense budget start 900 s and cap 900 s, one run. Result: plant problems none; day 5 returned 139 validated assignments in 1089.5 s (one record, max_limit 900 s); solve 1235.4 s. Raw rows: monolith-results codespace-results/step7resolve4/.
Reading: day 5 was decided at a 900 s budget, so the smallest sufficient budget for the default-code failure lies somewhere between 120 s and 900 s of the budget setting; not narrowed further. The call's wall (1089.5 s) is above the 900 s setting, so the setting is not a hard wall-clock cap; why is not measured. Chunk count on day 5 was 139 here, against 137 in runs 46260627263 and 46262755315 (1 worker) and 139 in the 4-worker runs, so the day input is not identical across these 1-worker runs; why is not measured. One run per setting, no variance claim; optimality of the day not recorded.

## 5. Why day 5 has 137 or 139 chunks on plant 2245 (from stored artefacts, no new run)
Same seed (3245) and same window model sizes (window 1 bucket MIP 43,778 vars / 15,281 rows / 5,054 binaries) in all six runs. The window 1 bucket MIP ends at a HiGHS time limit (status 13) in every run, with a gap that differs between two values. The gap value lines up with the day 5 chunk count in all six runs:

| run | workers | budget setting | window 1 bucket gap | day 5 chunks | changeover minutes |
|---|---|---|---|---|---|
| 46257589316 | 1 | 1800 s | 4.169e-5 | 137 | 3630 |
| 46257589316 | 4 | 1800 s | 4.077e-5 | 139 | 960 |
| 46260627263 | 1 | default | 4.169e-5 | 137 | 3480 |
| 46260627263 | 4 | default | 4.077e-5 | 139 | 960 |
| 46262755315 | 1 | 1800 s | 4.169e-5 | 137 | 3630 |
| 46272539063 | 1 | 900 s | 4.077e-5 | 139 | 2970 |

Finding (measured): the difference is in the input to the day 5 exact call, not in the dense budget or the worker count. Run 46272539063 used 1 worker and got the 139-chunk, 4.077e-5 variant, so workers do not decide it. The budget setting only reaches the day 5 call and cannot change the bucket MIP result that came before it. The bucket MIP is a time-limited solve, so it returned two different incumbents across runs.
Not measured: why the bucket MIP returns different incumbents (a wall-clock limit on runners of different speed or load is a hypothesis only; the runner CPU and load were not compared per run). Not measured: the day 5 input itself (the chunk lists were not stored, only counts). A new job was not run: it is not needed to state the finding, and a repeat would show variance only, not the cause.
Correction: the 900 s row in section 4 (139 chunks) and the 1800 s row (137 chunks) are NOT like-for-like inputs. The 900 s run decided a 139-chunk day, the 1800 s run decided a 137-chunk day. The two default-budget 1-worker UNKNOWN (137 chunks) and the 900 s result (139 chunks) are likewise different inputs. What stands: the same 137-chunk input was UNKNOWN at the default budget (run 46260627263) and decided at 1800 s (run 46262755315). What does not stand as a budget comparison: the 900 s result, because its input had 139 chunks; the 139-chunk input was decided at the default budget with 4 workers (run 46260627263 w4, 154 s) so it was not shown to be UNKNOWN at the default with 1 worker. The smallest sufficient budget for the 137-chunk input is unknown (owner decision 5:17 PM: default stays; 900 s suffices for the 139-chunk day 5 on this plant).

## 6. Budget series closed (owner decision 5:50 PM)
- The window 1 bucket MIP ends at the HiGHS time limit in every run (gaps 4.169e-5 and 4.077e-5, never 0). So neither day 5 input (137 or 139 chunks) comes from a proven-optimal bucket solution.
- The 137 vs 139 comparison is two different inputs.
- 900 s suffices for the 139-chunk input only. The 137-chunk input was never tried at 900 s. The smallest sufficient budget for either input is unknown.
- Default unchanged. No further run on plant 2245 until the owner decides.

## 7. Linking v3 in rolling windows and CG (G6), labelled test, opt-in only
Code: v3 now accepts opening stock (inv0) and backlog (extra_due_day0): opening stock serves the earliest demand first, and the demand left over is what production covers. Tests (tests/test_linking_v3.py) show the same optimum as v2 on 4 plants (v2 objective = v3 objective + the constant holding charge of the opening stock, computed in the test), a rolling run (valid, covered, no wild overproduction) and CG (same converged bound as v2 on the test plants). v3 refuses priority_weighting, enforce_maxlateness and safety_weight (not modelled); it is never the default (BRAIN_LINKING_M=v3).

Benchmarks, run 46296592733, SHA 7fc13e1, runner family runnervm3lb7s, one job per runner, 1 solver thread. Weights 50/1000/0.001 (the guard accepted the reference rows), pools_same on all CG rows.

CG, n=2, pools 0.9/0.9, 7 days, wall limit 1500 s, pricing limit 30 s, max_iter 400:

| seed | M | status | certified | iterations | lower bound | wall |
|---|---|---|---|---|---|---|
| 400012 | v2 | converged (exact pricing) | yes | 92 | 1980.4546195 | 108.9 s |
| 400012 | v3 | STALLED, bound flat (progress guard) | NO | 182 | 1980.4545307 (not a certified bound) | 107.6 s |
| 500015 | v2 | converged (exact pricing) | yes | 90 | 1945.1305924 | 155.0 s |
| 500015 | v3 | converged (exact pricing) | yes | 86 | 1945.1305925 | 57.0 s |

Reading (measured): on 500015 both are certified and agree to 7e-8 relative; v3 took 57.0 s against 155.0 s. On 400012 v3 did NOT converge: the progress guard stopped it with the master value 4.5e-8 relative below v2's certified value; that number is not a certified bound. So CG with v3 is MIXED (1 of 2 seeds stalled). Cause not isolated (hypothesis only: not tested). Wall times of different runs are not compared as proof of speed (two seeds, one run each).

Rolling, synthetic plant 3 lines / 30 SKUs / 14 days, window 7, freeze 3, 4 windows, chg allowance 0.3, bucket limit 60 s, seq limit 10 s (class differs from the CG rows; not compared with them):

| seed | M | wall | problems | proxy cost | note |
|---|---|---|---|---|---|
| 101 | v2 | 63.1 s | 0 | 2135.168 | at least one window ended at the 60 s bucket limit |
| 101 | v3 | 60.5 s | 0 | 2122.820 | same; plans differ, so the cost difference is NOT a claim |
| 202 | v2 | 7.1 s | 0 | 2029.5628306881 | |
| 202 | v3 | 2.1 s | 0 | 2029.5628307209 | equal to 1.6e-8 relative |

Reading (measured): v3 ran every rolling window with inv0 and backlog, 0 problems, backlog at end about 1e-11. n=2 seeds only; on 202 same cost and shorter wall.
Not measured: more seeds, larger rolling classes, CG classes beyond n=2, 900 s limit. Reason: not run in this session.
Status: monolith supported (section 3), rolling supported at this size, CG mixed. v3 stays opt-in and labelled.


## 8. G5 diagnostic: one supplier material binding at a time (no solver change)
Run 46297034928, SHA c700715 (benchmarks/cg_h2_material.py, workflow cg-h2-material). Class: n=2, 7 days, linking-M v2, weights 50/1000/0.001 (guard accepted), supplier factor 0.9 on the named material only, every other material row and all labor rows relaxed to 1e6 x their loose cap (present, never binding), CG wall limit 900 s, monolith limit 600 s with gap target 0, 1 solver thread, one job per 4-vCPU runner (runnervm3lb7s family). The pools differ from the reference class on purpose (pools_hash recorded, not a refusal). All 12 CG runs converged and were certified; all 12 monolith integer solves ended Optimal with gap 0, so M is a proven optimum in every row.

| seed | material | U | CG D | monolith M (Optimal) | (M-D)/M | D-U | M-U |
|---|---|---|---|---|---|---|---|
| 400012 | RAW-00 | 1690.16 | 1774.67 | 1866.38 | 4.91% | 84.51 | 176.22 |
| 400012 | RAW-01 | 1690.16 | 1830.60 | 1934.29 | 5.36% | 140.44 | 244.12 |
| 400012 | RAW-02 | 1690.16 | 1710.45 | 1777.43 | 3.77% | 20.28 | 87.26 |
| 400012 | RAW-03 | 1690.16 | 1855.90 | 1963.91 | 5.50% | 165.73 | 273.75 |
| 400012 | RAW-04 | 1690.16 | 1778.69 | 1901.63 | 6.46% | 88.53 | 211.46 |
| 400012 | RAW-05 | 1690.16 | 1697.20 | 1750.78 | 3.06% | 7.03 | 60.62 |
| 500015 | RAW-00 | 1721.71 | 1735.36 | 1770.88 | 2.01% | 13.65 | 49.17 |
| 500015 | RAW-01 | 1721.71 | 1828.32 | 1990.10 | 8.13% | 106.61 | 268.39 |
| 500015 | RAW-02 | 1721.71 | 1730.35 | 1754.21 | 1.36% | 8.64 | 32.50 |
| 500015 | RAW-03 | 1721.71 | 1813.33 | 1953.14 | 7.16% | 91.62 | 231.43 |
| 500015 | RAW-04 | 1721.71 | 1764.18 | 1842.84 | 4.27% | 42.47 | 121.13 |
| 500015 | RAW-05 | 1721.71 | 1779.32 | 1905.61 | 6.63% | 57.61 | 183.90 |

Measured reading:
1. Each single material alone gives (M-D)/M between 1.36% and 8.13%. The H2 ladder with ALL supplier rows at 0.9 gave 18.32% (400012, M Optimal) and 17.53% (500015, M incumbent, gap 4.87%, so not a proven optimum). No single material reproduces that.
2. The cost increase is not additive: the six single-material M-U values sum to 1053.4 (400012) and 886.5 (500015), against 663.8 (400012, all rows, Optimal) and 599.5 (500015, all rows, incumbent) when all supplier rows bind together. The same holds for D-U (506.5 and 320.6 summed against 232.6 and 192.7 together).
3. Materials differ in weight: RAW-01 and RAW-03 carry the largest D-U and M-U on both seeds, RAW-02 and RAW-05 (400012) or RAW-00 and RAW-02 (500015) the smallest. The ranking is not the same on the two seeds in every place.
Not shown: why. This does not isolate the mechanism (H2 convexification across the shared rows stays a hypothesis; the measured facts are only that a gap needs a binding pool row, it is carried by the supplier rows, no single material carries it and the effects are not additive). Not measured, with reasons: per-day splits (not run), pair or leave-one-out combinations (not run), other pool factors, other seeds, n > 2 (each row costs up to 900 s CG plus 600 s monolith; no run made).
Consequence: a solver change for G5 (cuts, reformulation) has no isolated target, so it is NOT SUPPORTED by this measurement. A cut would be a guess. Supported next measurements, if the owner wants to continue: leave-one-out and pair runs on these two seeds (free CI, about 25 minutes per job).


## 9. G5 leave-one-out and pair runs (measurement only, no solver change)
Run 46300123981, SHA aae24f1, code on feat/g5-loo (same script as section 8, CMP_ONLY_MATERIAL now a list of the materials that bind). Class, weights (guard accepted), limits and machine family as in section 8 (n=2, 7 days, M v2, supplier factor 0.9 on the listed materials, others and all labor rows relaxed to 1e6 x loose cap, CG limit 900 s, monolith limit 600 s, gap target 0, 1 thread). "All but X" means the other five materials bind. All 14 jobs finished. The pools differ from the reference class on purpose.

| seed | config | CG D (status, certified, iterations) | monolith M (status, gap) | (M-D)/M | note |
|---|---|---|---|---|---|
| 400012 | all but RAW-05 | 1922.76 (converged, true, 68) | 2314.89 (Optimal, gap 0) | 16.94% |  |
| 400012 | all but RAW-04 | 1907.50 (converged, true, 68) | 2312.60 (time limit, gap 8.27%) | 17.52% | M is an incumbent (gap 8.27%, bound 2121.32); true optimum in [bound, M] |
| 400012 | all but RAW-03 | 1862.34 (converged, true, 56) | 2249.92 (Optimal, gap 0) | 17.23% |  |
| 400012 | all but RAW-02 | 1898.37 (STALLED, false, 156) | 2235.80 (Optimal, gap 0) | 15.09% | CG stalled, D is NOT a certified bound |
| 400012 | all but RAW-01 | 1902.41 (converged, true, 57) | 2308.53 (time limit, gap 3.27%) | 17.59% | M is an incumbent (gap 3.27%, bound 2233.08); true optimum in [bound, M] |
| 400012 | all but RAW-00 | 1918.63 (converged, true, 68) | 2340.72 (Optimal, gap 0) | 18.03% |  |
| 400012 | pair RAW-01+RAW-03 bind | 1862.38 (converged, true, 31) | 2076.48 (Optimal, gap 0) | 10.31% |  |
| 500015 | all but RAW-05 | 1888.42 (STALLED, false, 140) | 2257.07 (Optimal, gap 0) | 16.33% | CG stalled, D is NOT a certified bound |
| 500015 | all but RAW-04 | 1914.06 (converged, true, 56) | 2321.15 (time limit, gap 5.47%) | 17.54% | M is an incumbent (gap 5.47%, bound 2194.30); true optimum in [bound, M] |
| 500015 | all but RAW-03 | 1878.89 (converged, true, 43) | 2231.99 (time limit, gap 4.15%) | 15.82% | M is an incumbent (gap 4.15%, bound 2139.43); true optimum in [bound, M] |
| 500015 | all but RAW-02 | 1913.79 (converged, true, 71) | 2312.76 (time limit, gap 4.83%) | 17.25% | M is an incumbent (gap 4.83%, bound 2201.08); true optimum in [bound, M] |
| 500015 | all but RAW-01 | 1869.39 (converged, true, 51) | 2195.03 (time limit, gap 7.13%) | 14.84% | M is an incumbent (gap 7.13%, bound 2038.55); true optimum in [bound, M] |
| 500015 | all but RAW-00 | 1899.26 (converged, true, 60) | 2256.88 (Optimal, gap 0) | 15.85% |  |
| 500015 | pair RAW-01+RAW-03 bind | 1860.60 (converged, true, 37) | 2165.66 (Optimal, gap 0) | 14.09% |  |

Reference rows (H2 ladder, all six supplier materials binding, same class): 400012 D 1922.76, M 2353.92 Optimal, 18.32%; 500015 D 1914.41, M 2321.23 incumbent (gap 4.87%), 17.53%.

Measured reading:
1. The pair RAW-01+RAW-03, the two heaviest single materials in section 8, gives 10.31% (400012) and 14.09% (500015), both with M Optimal. That is above either alone (400012: 5.36% and 5.50%; 500015: 8.13% and 7.16%) and below all six (18.32%, 17.53%).
2. Dropping one material from the six lowers D and M, but the gap stays between 14.84% and 18.03% on all 12 "all but X" rows. Rows with a certified D and a proven-Optimal M: 16.94%, 17.23%, 18.03% (400012) and 15.85% (500015). The other rows carry the caveats in their notes (stalled CG or an incumbent M). No single removal brings the gap near the single-material values of section 8.
3. Taken with section 8: single material 1.4 to 8.1%, the heaviest pair 10.3% and 14.1%, five materials 14.8 to 18.0%, all six 17.5 and 18.3%. So the gap rises as more materials bind together on these two seeds. Not claimed: monotonicity in general (pairs other than RAW-01+RAW-03 and triples were not run), or anything at other pool factors, seeds or n.
4. Two CG runs stalled (400012 without RAW-02, 500015 without RAW-05): their D is a measured number, not a certified bound; their gap is shown for completeness only and is not used above.
Hypothesis, not tested: the gap needs several binding rows at once because each plant can time-share a pool across days and the integer plans cannot (the convexification idea, H2). These runs do not isolate it.
Not measured, with reasons: other pairs and triples (15 pairs per seed, not run: each job costs up to 900 s CG plus 600 s monolith); per-day splits; other seeds, factors and n > 2 (class fixed to the reference rows); proven optima where M is an incumbent (600 s limit).
Consequence: still no isolated target for a cut or reformulation; G5 solver change stays NOT SUPPORTED by measurement.

## 10. Linking v3 status statement (user decision, 2026-11-29 9:59 PM)
- v3 is merged as opt-in only (BRAIN_LINKING_M=v3, labelled test). The default stays v2. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]
- v3 with column generation is MIXED: on seed 400012 v3 stalled on the progress guard (182 iterations, bound not certified) while v2 converged and was certified; on seed 500015 both were certified and v3 was faster (57.0 s against 155.0 s). See section 7. Cause not isolated.
- The default does not change until the 400012 stall is resolved. No claim that v3 is better for CG is made anywhere in this repo.

## 11. v3 with CG, seed 400012: repeat of the stall (user decision, 2026-11-29 10:34 PM)
- Repeat (measured): job "cg (400012, v3)" of run 46296592733 was re-run once (run attempt 2, job 141484019992), same SHA 7fc13e1, same workflow file and packages, progress guard and budget unchanged, free GitHub runner (family runnervm3lb7s, 1 solver thread). Guard: weights_comparable, pools_same (hash 5535f5a3209663d0). Class: n=2, pools 0.9/0.9, 7 days, wall limit 1500 s, pricing limit 30 s, max_iter 400.
- Result: "stalled: bound flat (progress guard)", not converged, bound not certified, 182 iterations, lower bound 1980.4545306543 (uncertified), master 1980.4546267. Attempt 1 gave 182 iterations and 1980.4545307. Wall 131.8 s against 107.6 s (runner load; not compared).
- Status: the stall was seen in 2 of 2 runs of this configuration with identical iteration count and bound, so it is deterministic in this configuration, not a one-off. Cause not isolated; no hypothesis was tested. Only one repeat was run.
- Decision: the v3-with-CG line on 400012 is closed here. The default stays v2. v3 with CG stays MIXED. Investigating the cause needs a new hypothesis and a guard or solver change, which is a separate decision. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]

## 12. Seed 400012 CG with v3: what the stall was (user decision 10:35 PM; hypotheses labelled)
Class for every row: seed 400012, n=2, pools 0.9/0.9, 7 days, wall limit 1500 s, pricing limit 30 s, max_iter 400, tol_rel 0 unless stated, 1 solver thread, runner family runnervm3lb7s, weights_comparable, pools_same (hash 5535f5a3209663d0). Diagnostic runs: SHA 085a35c (run 46307756511), 5eb723e/20ffca7/a1d2a66 (runs 46308218483, 46308509867, 46308793557) and 80752ed (run 46309068093). Opt-in fix and test: SHA ff6617e (run 46309559569).

Measured:
1. Progress guard OFF (diagnostic only, progress_window=None): v3 does not converge. 400 iterations, master flat at 1980.4546267283, 401 columns on plant 0 of which 84 distinct. v2 converged in 92 iterations to 1980.4546194699 (certified). So the guard is not the cause; it stops a loop that cannot end.
2. At the stall, a column already in the master has reduced cost -9.6e-5 at the master's own final duals (plant 0). Pricing returns that same plan again every iteration (pricing objective equals recomputed cost plus dual surcharge to 4e-8). For an optimal LP no column can have a negative reduced cost of that size.
3. Re-solving that same final master: HiGHS default, highs-ds and highs-ipm all return 1980.4546267283 (min reduced cost -9.6e-5). The same master with presolve off returns 1980.4546195690 (min reduced cost -9.5e-8), equal to v2's certified 1980.4546194699 to 5e-11 relative.
4. tol_rel=1e-7 (existing parameter, guard unchanged): v3 converged, 83 iterations, certified under that tolerance, 1980.4546254. tol_rel=1e-9: stalled as before (182 iterations).

Hypothesis (supported by item 3 on this one master; NOT shown for other seeds or masters): HiGHS presolve returns status optimal for a master that is not optimal by about 7e-6, so the plan that would improve it is priced again and again.

Opt-in change (default OFF, BRAIN_CG_MASTER_CHECK=1, merged at ff6617e): after the master LP, measure the minimum reduced cost over the master's own columns. If it is below -1e-6 (original cost units), re-solve once with presolve off, use the result only if its minimum reduced cost is better, and record the event in the iteration status. Tests: default path unchanged (a master with bad duals gives status "optimal" and the same objective), a healthy master gives identical results with the check on, a violation is re-solved. Full test suite and ci green on ff6617e.

Result with the check ON (one run each, same class, certified bounds, guard unchanged):
| seed | M | status | certified | iterations | lower bound |
|---|---|---|---|---|---|
| 400012 | v3 | converged (exact pricing) | yes | 84 | 1980.4546195918 |
| 400012 | v2 | converged (exact pricing) | yes | 92 | 1980.4546194699 |
| 500015 | v3 | converged (exact pricing) | yes | 86 | 1945.1305924520 |
| 500015 | v2 | converged (exact pricing) | yes | 90 | 1945.1305924114 |
Bounds agree between v2 and v3 to 6e-11 (400012) and 2e-10 (500015) relative. Judged by certified bound, not by silencing the guard. Wall times are not compared (different runner load, one run each).

Open: (a) 1 run per cell, not repeated; (b) the check also fires at iteration 0 on masters full of artificial columns and logs a retry there; harmless to the results but noisy; (c) only seeds 400012 and 500015 were tested, so v3 with CG is no longer shown as MIXED on these two seeds but no wider claim is made; (d) the default stays v2 and the check stays OFF by default, and changing either is the user's decision; (e) the cause of the presolve error inside HiGHS is not investigated. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]

## 13. Dual check on two more seeds (user decision 11:20 PM): 300009 certifies, 600018 does NOT match v2. STOPPED, no "fixes the stall on three seeds" claim
Seed choice (fixed before running): the seeds with a reference row in monolith-results (monolong or wfix2) other than 400012 and 500015 are 300009, 600018, 800024 and 900027. The two lowest-numbered were taken: 300009 and 600018. Not chosen for stalling or for any result; whether either stalled with v3 was unknown beforehand.
Class: n=2, pools 0.9/0.9, 7 days, wall limit 1500 s, pricing limit 30 s, max_iter 400, tol_rel 0, 1 solver thread, runner family runnervm3lb7s, weights_comparable, pools_same on every row. SHA b5dae9d (workflow-only change over main, code identical to ff6617e), run 46311678057, one run per cell.

| seed | M | check | status | certified | iterations | lower bound | rel. diff to v2 (check on) |
|---|---|---|---|---|---|---|---|
| 300009 | v2 | on | converged | yes | 86 | 2295.4116323346 | |
| 300009 | v3 | off | STALLED (progress guard) | NO | 183 | 2295.4116303067 (not certified) | |
| 300009 | v3 | on | converged | yes | 85 | 2295.4116324418 | 4.7e-11 |
| 600018 | v2 | on | converged | yes | 54 | 2043.0566714892 | |
| 600018 | v3 | off | converged | yes | 62 | 2043.0566715367 | |
| 600018 | v3 | on | converged | yes | 62 | 2043.0532992371 | 1.65e-6 (3.4e-3 absolute, v3 lower) |

Measured:
- 300009: v3 with the check off stalls (a second seed with the stall); with the check on it certifies at v2's value. The check fired at iterations 6, 8, 9, 11 and the re-solve without presolve was NOT used (its minimum reduced cost was equal to the one with presolve).
- 600018: v3 with the check on certifies at 2043.0532992, which differs from v2 with the check on (2043.0566715) and from v3 with the check off (2043.0566715). The difference is 3.4e-3, much larger than the 6e-11 and 2e-10 of the earlier seeds. The re-solve without presolve was used once, at iteration 51 (minimum reduced cost -7.03e-6 with presolve, -1.6e-12 without). The check was off in the rows that agree with v2.
- So the check does not "give v2's value" on all tested seeds. It changes a certified bound on 600018 by 1.65e-6 relative.

NOT established (hypotheses, untested): (a) the v2 and v3-check-off values on 600018 could be too high because presolve left the final master suboptimal (the check-on value would then be the right one); (b) the check-on value could be wrong. No measurement here separates the two. A test would be re-solving the final 600018 master with and without presolve, which was not run because the user's rule was to stop on a failure.
Status: the check stays opt-in, the default stays v2. The claim "the check fixes the stall on three seeds" is NOT made. Seeds 800024 and 900027 were not run. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]

## 14. Seed 600018: final master solved with and without presolve (read-only test, user approval 11:33 PM)
Class and guard as in section 13 (seed 600018, n=2, pools 0.9/0.9, 7 days, 1500 s, 1 thread, runner family runnervm3lb7s, weights_comparable, pools_same). SHA 1333e6a (diagnostic script and workflow only; solver code identical to main at ff6617e), run 46312879677, one run per cell. For each run the FINAL restricted master (its own columns) was re-solved with HiGHS default, ds, ipm and presolve off. Objective and minimum reduced cost over the master's columns are reported.

Measured difference to state first: the check-on v3 bound on 600018 (2043.0532992371) differs from v2 (2043.0566714892) by 1.65e-6 relative (3.4e-3 absolute). The differences recorded on the other seeds were at most 2e-10 relative. This is a measured difference ABOVE the tolerance recorded so far, not "fine".

| run | final master solved | objective | min reduced cost (plant 0 / plant 1) |
|---|---|---|---|
| v2, check off | default / ds | 2043.0566714892 | -1.3e-7 / -2.3e-7 |
| v2, check off | ipm | 2043.0566715021 | -6.0e-7 / -2.3e-7 |
| v2, check off | presolve off | 2043.0566714892 | -1.3e-7 / -2.3e-7 |
| v3, check off | default / ds | 2043.0566715367 | -3.0e-7 / -3.7e-7 |
| v3, check off | ipm | 2043.0566715349 | -2.9e-7 / -2.3e-7 |
| v3, check off | presolve off | 2043.0566715442 | -4.4e-7 / -3.7e-7 |
| v3, check ON | default / ds / ipm | 2043.0532992371 | -4.8e-7 / -1.9e-7 |
| v3, check ON | presolve off | 2043.0613898133 | -7.8e-7 / -2.1e-11 |

Measured:
- Hypothesis (a) (the v2 and v3-check-off values are too high because presolve left their final master suboptimal) is NOT supported: for both of those masters the four solves agree to 1e-8 or better, with presolve on or off.
- The check-on run ended on a different column pool. For that pool, presolve-on solves (three methods) give 2043.0532992 and the presolve-off solve gives 2043.0613898, 8.1e-3 higher. Both have a minimum reduced cost of -1e-6 or smaller. Two solves of the same LP that differ by 8.1e-3 cannot both be optimal. This test did not check primal feasibility or which of the two is the LP optimum, so it does not say which is right.
- Hypothesis (b) (the check-on value is wrong) is therefore neither shown nor ruled out: its converged bound 2043.0532992 is the presolve-on value and the presolve-off solve of the same master is higher than both it and v2's value.
- The check re-solved without presolve once at iteration 51 in the check-on run (section 13) and took that result; the later iterations then went a different way (different columns), ending at a pool whose two solves disagree.

Status: the check is NOT said to fix 600018. It stays opt-in, the default stays v2. The claim "the check fixes the stall on three seeds" is not made. For 600018 the certified bound of the check-on run is not confirmed as correct: open. A next test (not run, needs a decision): check primal feasibility and objective of both solutions of the check-on final master (for example exact rational or tightened tolerances). 800024 and 900027 were not run. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]

## 15. Seed 600018: which solution of the check-on final master is right (read-only test, user approval 11:42 PM)
Class and guards as in section 13 (seed 600018, n=2, pools 0.9/0.9, 7 days, 1500 s, 1 thread, runner family runnervm3lb7s, weights_comparable, pools_same). v3, check on and check off, one run each. SHAs 25873e1 (run 46313732648), d2b5138 (run 46313902684), 0b365ea (run 46314043740); the solver code is identical to main at ff6617e, only a diagnostic script (benchmarks/cg_master_lpcheck.py) and workflows were added. Both runs reproduced the bounds of section 13 (check off 2043.0566715367, check on 2043.0532992371, 62 iterations each). The FINAL restricted master (38 rows, 152 or 154 columns, 36 pool rows, 2 convexity rows, cost scale 1.03e-9 because of the large artificial-column cost) was captured and solved with 8 HiGHS settings (default, no presolve, ds, ipm, scaling off, tolerances 1e-10 and 1e-12). For every returned solution the script computes in EXACT rational arithmetic from the returned floats: primal violation, objective of the returned x, dual objective, and the identity c.x - D = sum rc_j x_j + sum mi_i (A x - b)_i + sum me_k (A_eq x - b_eq)_k.

Measured, check-on final master:
- Presolve-on solves (default, ds, ipm; all three identical): objective 2043.0532992371, max primal violation 1.3e-11, all x >= 0, every dual for a <= row is <= 0 (largest 0), exact dual objective 2043.0532992371, exact lower bound over the real columns (each weight <= 1, artificial columns have reduced cost +9.7e11) 2043.0532976827. So the LP optimum of this master lies in [2043.0532976827, 2043.0532992371].
- Presolve-off solves: objective 2043.0613898133 (8.1e-3 higher). Primal feasible (violation 6e-10 or less), but the duals have positive entries on <= rows (largest 1.15e-5), i.e. they are dual infeasible, and the objective is above the interval above. This solution is feasible and NOT optimal.
- Scaling-off solves (2 settings per run) give objectives 2054.17 and 2056.14 on the same LP (check-on master; 2043.55 and 2055.28 on the check-off master), with positive duals on <= rows (up to 8.2e-3) as well: HiGHS with scaling off returned non-optimal points. HiGHS reported status 0 (optimal) for all of them.
- Identity parts: for every solution each of the three sums is at most about 1e-7 in original cost units, so complementary slackness alone does not separate good from bad solutions here; the dual sign does.

Conclusions that follow from the measurements (the first two are measured, the third is an inference and labelled):
1. For the check-on final master, the presolve-on value 2043.0532992 is the LP optimum of that master (interval above). Hypothesis (b) (the check-on value is wrong FOR ITS MASTER) is not supported. The presolve-off solve of that master is suboptimal.
2. Every column in that master is a plant plan with its cost recomputed by the same function used in all runs, and the solution is primal feasible. So the full coupled convexification LP has a feasible point of value 2043.0532992 (plant plans from the pool, weights from the solution).
3. INFERENCE (not separately tested): the "certified" bound of v2 and v3-check-off on 600018 (2043.0566715) is then ABOVE a feasible value of the full LP, by 3.4e-3 (1.65e-6 relative), so it cannot be the exact LP optimum. Possible explanation (hypothesis, untested): in those runs the final pricing found no column below -1e-6 although a column existed that improves the master; the final masters of those runs themselves solve consistently (section 14). Which of the two runs' pricing missed which columns was not examined.
Effect on earlier statements: the sentence in section 13 that v2's value is the reference is withdrawn for 600018. On 400012, 500015 and 300009 the check-on and v2 bounds agree to 2e-10 or better; those agreements are unchanged but say nothing about whether those v2 bounds are exact LP optima.
Status: check stays opt-in, default v2. 600018 stays OPEN: the exact LP optimum is not established (it is at most 2043.0532992). Not run: 800024, 900027, and a pricing check (re-pricing the v2 final duals against the columns of the check-on pool).

## 16. 600018 re-pricing test (read-only, no solver or model change)

Class: seed 600018, n=2, pools 0.9/0.9, 7 days, 1500 s limit, weights 50/1000/0.001 (weights_comparable, pools_hash ae9d0c72262ef285), GitHub Actions runner runnervm3lb7s, one job per 4-vCPU runner, 1 solver thread. Script `benchmarks/cg_reprice.py`, bench SHA 1032c5caa8bd9a652ff09caee7932ebc503f209c, run 46317642716.

Precision point (measured from the columns themselves, not a hypothesis): a valid solution on real columns proves the full optimum is <= 2043.0532992, so v2's 2043.0566715 cannot be a valid lower bound on this instance. "v2 pricing missed a column" was a hypothesis until this test.

Method: each CG run in its own process (A: v2, check off; B: v3, check on). An earlier attempt that ran A and B in one process (run 46317252484, SHA fc84762) did NOT reproduce B (56 iterations, 2043.0566716 instead of 62 iterations, 2043.0532992). That is a finding: check-on results depend on process state, and the cause is untested. The separate-process run reproduced B exactly. Each final pool was dumped, its master re-solved, and every column of the other pool priced at those duals in exact rational arithmetic (reduced cost = cost - u.usage - sigma).

Measured, separate processes:
- A (v2, check off): 54 iterations, certified, 2043.0566714892, columns [53, 49]. Re-solved master 2043.0566714892.
- B (v3, check on): 62 iterations, certified, 2043.0532992371, columns [61, 55]. Re-solved master 2043.0532992371.
- B's 116 columns priced at A's final duals: min reduced cost -1.82e-7, 0 below -tolerance (1e-6).
- A's 102 columns priced at B's final duals: min reduced cost -5.82e-7, 0 below -tolerance.
- Sanity, each pool at its own duals: A min -2.26e-7, B min -4.84e-7, 0 below -tolerance.

Result: no column of the check-on pool has reduced cost below -tolerance at v2's final duals. The test did not find a missed column. "v2 pricing missed a column" is NOT supported by this test (within the pool B generated). Limits of this test: it prices only the columns B generated, not the full column space, and the reduced costs of up to -1.8e-7 are within the tolerance, so a larger-scale miss would show only if B's pool contained it. The cause of v2's too-high bound on this instance therefore remains OPEN, with the master solve (HiGHS suboptimal "optimal", sections 12 to 15) as the measured candidate, not a proven cause.

Status: check opt-in (BRAIN_CG_MASTER_CHECK, default off), default linking M v2, 600018 OPEN, seeds 800024 and 900027 not run. [CORRECTION 2026-12-04: the code default of linking M is v1, packages/brain-core/brain_core/rolling/two_level.py line 203 `os.environ.get("BRAIN_LINKING_M", "v1")`; v2 is used only when BRAIN_LINKING_M=v2 is set. Text above kept as originally written. Changing the default is the owner's call.]

## 13. CG gap diagnosis, Hn: does the gap need 2 or more plants? (user go-ahead 2026-11-30 3:49 PM; measurement only, no solver change)
Hypothesis Hn: the 17-19% gap needs at least 2 plants competing for the shared pools. Prediction that would support it: at one plant the monolith-vs-CG gap is near 0. Prediction that would refute it: the gap persists at one plant.
Run 46432744985, SHA ddc9aa4 (workflow cg-n1, script benchmarks/cg_h2_material.py unchanged, CMP_SIZE=1). Class: n=1 (not the n=2 class of sections 8-9, no comparison across classes is made), 7 days, M v2, weights 50/1000/0.001 (guard accepted), all six supplier materials at 0.9; CORRECTION (4:25 PM): the class label I first wrote here said "labor 0.9", which was wrong. cg_h2_material.py relaxes every labor row to 1e6 x its cap unless CMP_LABOR_BIND=1, so this run was SUPPLIER ROWS ONLY (the JSON class field shows labor 0.9 only because it echoes the env factor). CG limit 900 s, monolith limit 600 s, gap target 0, 1 solver thread, one job per 4-vCPU runner.
| seed | U | CG D (certified, iterations) | monolith LP relaxation | monolith M (status, gap) | (M-D)/M |
|---|---|---|---|---|---|
| 400012 | 847.51 | 883.10 (converged, true, 33) | 691.47 | 1027.05 (Optimal, 0) | 14.02% |
| 500015 | 796.35 | 886.51 (converged, true, 54) | 718.34 | 1227.87 (Optimal, 0) | 27.80% |
Result: Hn is REFUTED on these two seeds. With one plant the gap is not near 0: 14.0% and 27.8%, with D certified and M proven optimal. So cross-plant competition is not required. Ordering monolith LP < D < M holds in both rows, as in the n=2 data.
Not shown: the cause. What remains consistent with the data is a hypothesis only, not tested here: the pool rows (shared across days within one plant) let the LP combine several plans fractionally, which one integer plan cannot. The n=1 case is the smallest instance where the gap is reproducible (about 33 to 54 CG iterations), which makes it the cheaper place for the next test. Next falsifiable test, not run: the same n=1 class with only the labor rows binding, and only the supplier rows binding, to see which family carries it (section 8 did this per material at n=2).
Stopped at this evidence by the user's rule (one cycle). Two seeds, one class. No solver change; none is supported.

## 14. CG gap at n=1: which row family carries it (user approval 2026-11-30 4:23 PM, one cycle, no solver change)
Run 46438424728 (labor only), SHA 0f77ed0 (workflow cg-n1b). The script gained an opt-in switch, default off: CMP_LABOR_BIND=1 keeps the labor rows at 0.9 and all supplier rows are relaxed to 1e6 x (CMP_ONLY_MATERIAL=NONE). Without the switch the script behaves as before. Class: n=1, 7 days, M v2, weights 50/1000/0.001 (guard accepted), CG limit 900 s, monolith limit 600 s, gap target 0, 1 thread, one job per 4-vCPU runner. Supplier-only rows are run 46432744985 (section 13, SHA ddc9aa4, same class; not re-run, the code path is identical and the CG is deterministic here).
| seed | binding rows | U | CG D (certified, it.) | monolith LP | monolith M (Optimal, gap 0) | (M-D)/M |
|---|---|---|---|---|---|---|
| 400012 | supplier only | 847.51 | 883.10 (true, 33) | 691.47 | 1027.05 | 14.02% |
| 400012 | labor only | 847.51 | 976.50 (true, 21) | 864.03 | 1105.42 | 11.66% |
| 500015 | supplier only | 796.35 | 886.51 (true, 54) | 718.34 | 1227.87 | 27.80% |
| 500015 | labor only | 796.35 | 901.25 (true, 29) | 787.13 | 1003.15 | 10.16% |
Measured: each family alone leaves a gap at one plant: labor only 11.7% and 10.2%, supplier only 14.0% and 27.8%. Every CG run is certified and every M is a proven optimum (gap 0). The gap is therefore not carried by one family. Supplier rows give the larger gap on both seeds, by 2.4 points (400012) and 17.6 points (500015). Labor-only runs have 6 pool rows with a positive dual at the end, the supplier-only run on 500015 has 15.
Not measured: both families together at n=1 (never run), other seeds, factors, n > 1 for labor only. Not shown: why a single plant has a gap. The monolith LP relaxation is below D in all four rows, as at n=2. Hypothesis only, untested: the shared rows let the master mix plans in fractions that one integer plan cannot (convexification). Stopped here by the user's rule. No solver change is supported by this measurement.

## 15. CG gap at n=1, round 2: is D the true Dantzig-Wolfe LP value? (measurement only, no solver change)
Plan correction first (user, 4:37 PM Nov 30): round 1 asked whether the CG LP equals the monolith LP. It should not: CG is Dantzig-Wolfe over each plant's integer-feasible plans, so monolith LP <= CG LP <= integer optimum, and equality would need the plant subproblem to have the integrality property. A clear D minus LP difference (111 to 192 in the four rows of section 14) is expected and is no evidence of a pricing fault. Round 1 tested nothing useful.
Question written before the run: if D is not the true LP value of the final master (HiGHS returns an optimal status for a non-optimal master, as seen on v3 in section 12), then re-solving the same columns by other methods moves D by more than 1e-6 relative, or a master column has a reduced cost below -1e-6. Otherwise the pricing/master-solve hypothesis is rejected.
Run 46440863192, SHA e37bcad (benchmarks/cg_round2.py, workflow cg-r2). Class as section 14 (n=1, 7 days, M v2, weights 50/1000/0.001, guard accepted, CG limit 900 s, 1 thread, free runner). All four CG runs: converged, certified (exact pricing in the last round, as the repo reports it), no artificial column in the final master. The final master was re-solved on the same columns with HiGHS dual simplex (presolve on and off) and interior point, plus the default repo solve.
| seed | rows | CG D | largest relative difference over the 4 re-solves | min reduced cost over master columns (worst of the 4) | columns | support (lambda > 1e-9) | largest lambda |
|---|---|---|---|---|---|---|---|
| 400012 | supplier | 883.103015 | 2.3e-12 | -1.2e-7 | 33 | 10 | 0.332 |
| 400012 | labor | 976.504051 | 5.8e-16 | -1.1e-12 | 21 | 7 | 0.371 |
| 500015 | supplier | 886.513790 | 1.5e-12 | -1.2e-7 | 54 | 15 | 0.718 |
| 500015 | labor | 901.253621 | 2.5e-16 | -7.4e-13 | 29 | 7 | 0.344 |
Result: the pricing / master-solve hypothesis is REJECTED on these four rows. D reproduces to 1e-11 relative or better by every method, and no master column has a reduced cost below -1.2e-7 (the tolerance was -1e-6). The default presolve fault of section 12 did not occur here.
Measured on the structure: the optimal master is a mix of 7 to 15 different plans (no weight above 0.72). One integer plan can use only one of them, which is consistent with the integrality hypothesis: D is a fractional mix, M is the best single plan.
Not done: a separate re-pricing of the plant MIPs at the final duals (I rely on the repo's certified final pricing round, not an independent one). Not shown: that integrality is the whole cause (it is the remaining hypothesis, untested), and anything beyond these two seeds and this class. Round 3 (cuts or longer solve) was NOT run: the user did not approve it.

## 16. CG gap: closed as "open, cause not isolated" (user decision 2026-11-30 4:43 PM)
The diagnosis rounds stop here. Round 3 (cuts or longer solve) was not approved and was not run. No solver change was made; the gates are unchanged.
Status words: OPEN, CAUSE NOT ISOLATED. Not fixed, not explained.

MEASURED (sections 8, 9, 13, 14, 15; classes as stated in each):
1. The CG LP and the master solve are not at fault (n=1, 4 rows, section 15): D reproduces to 2.3e-12 relative under four re-solves, and no master column has a reduced cost below -1.2e-7.
2. The gap persists at ONE plant (n=1, section 13-14): supplier rows only 14.0% (400012) and 27.8% (500015), labor rows only 11.7% and 10.2%; every CG certified, every M Optimal. It does not need two plants and is not carried by one row family.
3. At n=2 (section 8-9) the gap rises as more materials bind together (1.4-8.1% for one, 10.3% and 14.1% for the heaviest pair, 14.8-18.0% for five, 17.5-18.3% for all six). The n=1 and n=2 values are different classes and are not compared.
4. The optimal master is a mix of 7 to 15 plans at n=1 (largest weight 0.33-0.72), so no single integer plan matches it.
5. Monolith LP < CG D < M in every row, as theory expects (CG is Dantzig-Wolfe over integer plans; section 15 explains why D equal to the monolith LP was never the expected result).

PRIOR RESULT CHECKED AGAINST THE REPO (the user cited it on 11-30): the integer master over the CG-generated columns is Optimal with gap 0 and does not reproduce the reference. Found in docs/WEIGHTS-AUDIT.md, runs 46189485505 / 46191027864 (SHA 5d530b6), CLASS n=2 (not n=1), pools 0.9/0.9, 7 days, v2: on 400012 the integer master over the CG columns is 7.60753e+08 against the proven optimum 2436.63; on all six seeds it is 1.05e9 to 1.77e9. That means the generated column set contains no cheap feasible one-column-per-plant combination (an exact statement about that set). It is not a near-miss. Adding known plans (section "Integer master with extra columns", run 46191244291, labelled test, n=2) gives 2436.63 with the proven-optimal plan and 1.00136-1.045 times the reference with monolith incumbents. It was NOT measured at n=1 and the n=1 rows of sections 13-15 did not run an integer master over the CG columns.

NOT MEASURED, with reasons: both row families together at n=1 (not run); other seeds, factors, sizes at n=1 (not run); an independent re-pricing of the plant MIPs at the final duals (the repo's certified final pricing round was relied on); the integer master over CG columns at n=1 (not run); cuts or a longer solve time (round 3, not approved).
HYPOTHESIS, untested: the gap is the difference between a fractional mix of plans and the best single integer plan, together with a generated column set that does not cover the good integer plans. Whether more column coverage closes it is a setup-changing experiment, not a diagnosis. It is NOT run and needs the owner's later decision.

SOURCE OF THE 400012 REFERENCE (checked in the repo 4:46 PM, not repeated from memory): 2436.63 is the monolith integer objective, status Optimal, gap 0.00%, 352,168 nodes, 1437.0 s, 3300 s limit. Recorded in docs/WEIGHTS-AUDIT.md, section "Monolith at 3300 s vs the 600 s incumbents", table row seed 400012 (run 46178759926, SHA 43ef3dd, class n=2, pools 0.9/0.9, 7 days, M v2, weights 50/1000/0.001); first committed as 3cfbdf7 (2026-11-28), same value repeated in the integer-master tables (e3c0fc0, 2026-11-28). It is a proven optimum only for the n=2 class; no n=1 reference is cited from it.
