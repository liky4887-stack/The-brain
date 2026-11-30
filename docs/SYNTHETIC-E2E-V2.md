# Synthetic end-to-end test v2: "Nordvik Metalworks" (INVENTED)

Everything here is synthetic. The company, products, orders, BOMs, capacities, costs and results are invented. None of it is real or customer data and none of it says anything about real performance.

Branch `feat/synth-e2e-v2`, NOT merged, main untouched. Final measured code: see the SHA in each `run.json` (`sha`). CI `synth-e2e-v2` runs, all kept: 46491626490 (e4adcfa), 46492126676 (330e247), 46492899077 (2bc06dd), 46495004826 (6c68d62), 46496103420 (5a7f19b). Two `ci` runs failed on lint (unused imports in new files, fixed without ignores): 46491615550, 46491839709. Tables below are from run3 unless stated. Tables below are from the last one (2bc06dd): Python 3.11.18, numpy 2.2.6, scipy 1.15.3 (HiGHS via scipy.optimize.milp; `highspy` absent), ortools 9.12.4544, 4-vCPU ubuntu runner, linking M v2, weights 50/1000/0.001, bucket limit 60 s, sequencing limit 10 s per day, one job per runner.

## What is new compared with the Fiktiva test
- A seeded generator (`benchmarks/synth_v2_gen.py`): 5 lines, 16 SKUs, 55 order lines, multi-level BOM, 9 setup classes with an asymmetric matrix, a cross-eligible SKU. Data dictionary: `docs/SYNTHETIC-E2E-V2-DATA-DICTIONARY.md`.
- An audit that imports nothing from the repo (`benchmarks/synth_v2_audit.py`): capacity incl. changeovers, eligibility, cumulative lateness, setups, and the proxy objective recomputed from `plan.csv` and the CSVs, then compared with the engine KPIs.
- Solver statuses recorded per call (HiGHS bucket MIP and every CP-SAT day model) by wrapping the calls; nothing changed.
- Other CP-SAT/HiGHS paths: job-shop, single-machine vs exhaustive search, lot sizing vs DP, roster, coupled monolith HiGHS + column generation (P1-P5, base-u80-s11-w14 only).
- Probes of declared inputs the planner may not read (calendar, on-hand, BOM).
- Raw artifacts with sha256 (`SHA256SUMS.json` per scenario), seeds 11 and 12, util 0.8/1.0/1.15.
Already covered by Fiktiva: ingest, fault injection, data report, manifest, rolling plan, cockpit, explain, copilot, reschedule, serving queue (the queue path takes a generator spec, not a CSV company; not re-run here).

## Guard verdict first
weights_comparable (50/1000/0.001 on both sides). Rows are compared only inside a class. Pools hash of the coupled run: 69f6470c7651b290.

## Results (rolling plan, 14 days, window = freeze)
| scenario | util before changeovers (per family) | HiGHS bucket status | CP-SAT day models | late order lines (CSV-only audit) | backlog units at end | plan-level proxy objective | input dir sha256 | plan.csv sha256 |
|---|---|---|---|---|---|---|---|---|
| base-u80-s11-w14 | 0.8 | FEASIBLE x1 (max gap 0.00054) | 14 calls, OPTIMAL x14 | 1 | 0 | 540659 | 6daf154f5fd9 | 78fe026c57e4 |
| base-u80-s11-w7 | 0.8 | OPTIMAL x2 (max gap 0) | 14 calls, OPTIMAL x14 | 14 | 31331 | 80901428 | 6daf154f5fd9 | d5934529d7b4 |
| base-u80-s12-w14 | 0.8 | FEASIBLE x1 (max gap 0.0006) | 14 calls, OPTIMAL x14 | 1 | 0 | 484747 | 60bba802aff6 | 129b6e712a01 |
| calprobe-u80-s11-w14 | 0.8 | FEASIBLE x1 (max gap 0.00054) | 14 calls, OPTIMAL x14 | 1 | 0 | 540659 | d3fab445a291 | 78fe026c57e4 |
| onhandprobe-u80-s11-w14 | 0.8 | FEASIBLE x1 (max gap 0.00054) | 14 calls, OPTIMAL x14 | 1 | 0 | 540659 | 51e1ee77ba57 | 78fe026c57e4 |
| over-u115-s11-w14 | 1.1499 | OPTIMAL x1 (max gap 0) | 14 calls, OPTIMAL x14 | 31 | 182785 | 591656605 | 651e2e361d5c | 1c8057d700db |
| tight-u100-s11-w14 | 1.0 | OPTIMAL x1 (max gap 0) | 14 calls, OPTIMAL x14 | 20 | 62233 | 148443450 | acd99a93b205 | c8d3d5899d9e |

Reading the statuses: OPTIMAL is proven. FEASIBLE means an incumbent at the 60 s limit with a gap above 0; it is NOT proven optimal (the w14 base rows: gap about 5e-4). No UNKNOWN, INFEASIBLE or TIME_LIMIT occurred in the plan runs. The w7 rows see only 7 days per window and are late by design of the rolling horizon (same effect as in the Fiktiva test); never compare w7 and w14 rows.
In every scenario the audit and the engine agree on proxy cost, setups, changeover minutes, backlog and early unit-days, and there are 0 capacity violations and 0 ineligible lots. The bucket MIP objective is a different quantity than the plan-level proxy and is never compared with it.

## Gaps measured (declared inputs the system does not use)
- Calendars/downtime: with weekend closures declared (`calprobe`), the plan is byte-identical to the 24x7 plan (same plan.csv sha), and 38 lots / 21,173 line-minutes fall on declared-closed days. The planner uses one constant capacity.
- On-hand stock: with 8,000 units of finished goods declared (`onhandprobe`), the plan is identical to the one without stock and overproduces by exactly 8,000 units. The planner does not read buffers.
- Multi-level BOM: planned parents consume 113,520 child units; the plan enforces no availability: 16 child-day buckets show a cumulative shortage (max 10,683 units) in the base w14 run. Children are produced only for their own demand.
- Not supported by the schema or planner, not generated: release dates, procurement/supplier lead times and MOQs, labor (CSV), shifts, per-line rates, initial line setup and carry-over across days, parallel capacity above 1. The roster module ran on synthetic employees but is not linked to the plan. Supplier and labor caps exist only as code parameters of the coupled solvers.

## Other solver paths (base-u80-s11-w14)
- Job-shop CP-SAT (8 demand lines, BOM routes, no changeovers): OPTIMAL, makespan recomputed and validated.
- Single-machine CP-SAT (8 assembly orders, tardiness, no changeovers): optimal, equals exhaustive search (0.0), validator ok.
- Lot sizing CP-SAT vs exact DP (SHAFT-20, illustrative costs): both OPTIMAL, equal cost.
- Roster CP-SAT: OPTIMAL, independent validator clean.
- Coupled monolith HiGHS (2 plants, first 7 days, invented shared pools): OPTIMAL, gap 0; independent validator clean.
- Coupled column generation (30 iterations): NOT converged; the restricted master still used artificial columns, so the "upper bound" (2.69e9) is an artificial-penalty value, not a plan, and the lower bound (-2.44e6) is a weak certified Farley bound. Inconclusive; not tuned, no scaling runs.
Not run: `solvers/commercial.py` (paid), ordering solver, full DW integer plans.

## Why a new company (Nordvik Metalworks) and not Fiktiva Foods
The brief said to build on the Fiktiva Foods test "where useful". Fiktiva is a fixed, hand-written company (4 lines, 10 SKUs, single-level BOM, no seed). This test needed a seeded generator (reproducible, several seeds), a multi-level BOM, an asymmetric setup matrix, a cross-eligible SKU, and calendar and on-hand probes, none of which Fiktiva has. The worker therefore built a new invented company instead of extending Fiktiva. This departs from "build on Fiktiva"; Fiktiva's earlier files, results and docs are untouched.

## explain_late: proposed fix, NOT closed, NOT approved, NOT merged
`explain_late` (behind the copilot's lateness answers) compared each order alone with the SKU's total production, so later orders of a multi-order SKU looked on time (explain 1-2 lines vs 14 in the audit on this company). Reproducing test written first and failing: `tests/test_synth_v2.py::test_explain_late_matches_independent_cumulative_audit`; failing output saved in `docs/synth-v2-evidence/explain_late_failing_before_fix.txt`. The proposed fix (commit 330e247) counts cumulative demand due by the order's due day. It reopens the FIFO topic that was reverted earlier (1446304); it must not be merged or activated without the user's decision.
Strict comparison against the CSV-only audit (rule: equal line count and |total units difference| < 1), strict rerun run5 (46496103420, 5a7f19b): 5 of 7 scenarios PASS, 2 FAIL (tight-u100 +1.855 units, over-u115 -1.896 units). In both, the line sets are identical and every line equals the audit after whole-unit rounding, but explain prints whole units, so totals differ; under the strict rule this is a mismatch. In base-u80-s11-w7, 2 of 14 lines differ by 1 printed unit (audit values at .5 ties) while the total passes. Table: `docs/synth-v2-evidence/MATRIX-SUMMARY.md`. A relaxed 0.5-per-line rule was tried in an earlier commit (2bc06dd) and has been reverted (restored to strict in 6c68d62). The strict xfail on `test_explain_late_multi_order_sku_known_limit` was removed in the fix commit; that removal is not accepted until all 7 scenarios match under the strict rule, which they do not yet. Making explain print exact fractions would change its output format; not done.

### Solver unchanged?
- No brain_core module outside explain/ and copilot/ imports them (AST check `benchmarks/synth_v2_imports.py`, output in each scenario's artifact `imports.txt`). The only production file changed is `explain/why.py`.
- Solution digests d06d0d5 vs head, 7 scenarios (run5): assignments identical in 6 of 7; bucket statuses, objectives and gaps identical in 7 of 7; KPIs equal to 1e-9 in 7 of 7. The exception is base-u80-s12-w14 (60 s wall-limited HiGHS, FEASIBLE), whose assignments also differ between two runs of the same head code. In base-u80-s11-w7 two runs of the same head code also differ in assignments once (head vs head again) although base == head. So the solve is not bit-reproducible run to run in those rows (CP-SAT ties / wall limit); this predates the change and explains the earlier "2 of 8" digest differences.

## Evidence kept on the branch
`docs/synth-v2-evidence/`: failing-before-fix output, pre-fix audit, MATRIX-SUMMARY.md, `sha256sums/` (per-scenario SHA256SUMS.json for run1 to run5 and the run5 digest comparisons), and `raw-ci-artifacts-run1-to-run5.tar.gz` (all CI artifacts: run.json with solver statuses/bounds/gaps, logs, plans, audits, inputs). CI artifacts expire after 30 days; this tarball is the durable copy.

## Reproduce
`python benchmarks/synth_v2_run.py OUT LABEL SEED UTIL [--window 7|14] [--calendar weekday] [--onhand N] [--paths]`; matrix: `benchmarks/synth_v2_matrix.sh OUT`; CI: push to `synth-e2e-v2/run*`.

## Strict explain rule: two scenarios still FAIL (measured, SYNTHETIC data)

Rule: explain_late line count equals the audit AND |total lateness difference| < 1. The explain_late fix (330e247) is NOT approved and nothing is merged; the xfail is not restored.
- PASS (5/7): base-u80-s11-w7 (+0.467), base-u80-s11-w14 (+0.133), base-u80-s12-w14 (-0.143), calprobe (+0.133), onhandprobe (+0.133).
- FAIL (2/7): tight-u100-s11-w14 total diff +1.855 (20/20 lines); over-u115-s11-w14 total diff -1.896 (31/31 lines). Line sets are identical and each line is equal after whole-unit rounding; explain prints whole units (about 1.9 units total). Merge is allowed only after all 7 pass the strict rule.

## Solve repeatability finding (measured, SYNTHETIC, base-u80-s11-w7)

Same code, same inputs, fresh process per run; no solver, seed or thread change. Harness: `benchmarks/synth_v2_repeat.py`, workflow `synth-e2e-v2-repeat.yml`. Raw: `docs/synth-v2-evidence/repeat-w7-*`.
- Local, 5 runs: 1 distinct assignments digest (e8e82c4d9d80...); window status/objective/gap identical; KPIs differ in `backlog_units_end` only (float string, runs 2-4).
- CI (py 3.11.18, scipy 1.15.3, 4 vCPU), run 46497714885 at cda5452, two batches of 5: assignments digest differs in 1 of 5 in each batch (7c3d404a55e1..., 25 lots differ from the majority e8e82c4d9d80...). Window status, objective and gap identical in all 10 runs. Full digest has 2-3 distinct values.
- Finding: assignments are NOT bit-reproducible run to run on identical code (2 of 10 CI runs, 0 of 5 local). Objective and statuses did not differ. Cause not confirmed. Whether to fix seed/threads or treat HiGHS as nondeterministic is the user's decision; nothing changed.

## Pinned repeatability measurement (measured, SYNTHETIC, base-u80-s11-w7)

Measurement only, opt-in via `SYNTH_PIN=1` in `benchmarks/synth_v2_digest.py`: `seq_num_workers=1` (CP-SAT single worker, library default seed) and `BUCKET_NODE_LIMIT=10000000` (non-binding, buckets OPTIMAL). No default changed. HiGHS threads and seed are not exposed by scipy.optimize.milp and are NOT pinned.
- Pinned, local 5 runs: assignments digest e8e82c4d9d80 in 5 of 5.
- Pinned, CI run 46499368081 (SHA 1222029), 10 runs: e8e82c4d9d80 in 10 of 10. Window status, objective, gap identical. `backlog_units_end` string differs by float last digit in 3 of 10 (same as unpinned).
- Unpinned control in the same CI job, 5 runs: e8e82c4d9d80 in 5 of 5. So this job did not reproduce the earlier unpinned deviation (2 of 10 in run 46497714885), and the measurement does not show that pinning caused the stability. Not proven either way. Raw: `docs/synth-v2-evidence/pinned/`; also on branch monolith-results under synth-v2-results/repeat-pinned-w7/.

## Divergence rate and stage attribution (measured, SYNTHETIC, base-u80-s11-w7, unpinned)

CI run 46501138952 (SHA 1575e36), 20 fresh-process runs, library defaults, no solver change.
- Assignment digest: e8e82c4d9d80 in 19 of 20; 7c3d404a55e1 in 1 of 20 (run 18). Divergence 1/20 here; with the earlier run 46497714885 (2/10), 3 of 30 unpinned CI runs measured (this is a measured count, not a stable rate estimate).
- Bucket stage (HiGHS, `bucket.qty`) per-window digests: identical in 20 of 20, both windows. Window status, objective and gap identical in 20 of 20.
- The two assignment variants have the same 143 lots and the same bucket output. They differ in the day stage (CP-SAT, default workers): CLIP-HV on day 6 has bucket qty 53,100 on PRS2; variant A runs 36,000 on PRS1 + 17,100 on PRS2, variant B runs 53,100 on PRS1. 25 lots differ in total (line, sequence position).
- Attribution: in this scenario, the measured divergence is in the CP-SAT day stage, not in HiGHS. HiGHS output did not vary in 20 runs. Cause inside CP-SAT (multi-worker scheduling vs time-limit stop) is not measured. Earlier pinned runs (seq_num_workers=1, 15 of 15 equal) are inconclusive because the unpinned control also matched. The earlier w14 FEASIBLE case (60 s HiGHS limit) is a separate HiGHS wall-limit matter, not measured here.

## Verification gate for tied / time-limit cases (owner decision 2026-11-30 22:11, narrow; SYNTHETIC)

Reason (measured): on base-u80-s11-w7 the day stage (CP-SAT, default multi-worker) produced a different assignment digest in 3 of 30 unpinned CI runs (runs 46497714885 and 46501138952), with identical HiGHS bucket output and identical window status, objective and gap. Bit-identical assignments are therefore not a valid gate on that class. Cause inside CP-SAT (workers vs time-limit stop) is not measured.

Rule (`benchmarks/synth_v2_gate.py`, tests `tests/test_synth_v2_gate.py`), NARROWED on 2026-11-30 22:23 by the owner:
- Hard on every comparison: per-window bucket status, objective, gap, seq status, KPIs (1e-9 relative), and the HiGHS bucket output (`bucket.qty` digest per window).
- Assignment digest: information only ONLY for the CP-SAT class (label base-u80-s11-w7, or a window whose CP-SAT sequencing status is not "ok") AND only if the HiGHS bucket output is identical. HiGHS windows (including the 60 s wall-limited w14 FEASIBLE rows) get no exception: an assignment change there is recorded as a FAILURE.
- Not changed: any solver, default, weight, tolerance. No pinning adopted. Guard tests prove objective/gap/status/KPI errors fail, a changed HiGHS output fails even on the tied label, and a HiGHS time-limit window with a changed assignment fails.
- Nothing merges; explain_late stays unapproved on its branch, synth-e2e-v2 stays unmerged. tight-u100 and over-u115 remain recorded explain strict failures.

(An earlier, wider version of this rule treated any non-OPTIMAL bucket as information-only; it was withdrawn.)

Gate measured on CI: matrix run 46503537161 (SHA dc0ba99): all 7 scenarios gate ok=true (base vs head and head vs head-again). Assignment digest differed (information only) in base-u80-s11-w7 (both comparisons) and base-u80-s11-w14 (one comparison); no hard failure. Files: docs/synth-v2-evidence/gate-run6/. The explain strict rule is separate: tight and over still FAIL it.

### Matrix run 46505720502 (SHA 7806b9d), narrowed gate: 3 of 7 FAIL (measured, SYNTHETIC)

ok=true: base-u80-s11-w14, base-u80-s11-w7 (assignment digest differs, information only: CP-SAT class, HiGHS bucket output identical), calprobe, over-u115.
FAIL (hard gate): 
- tight-u100-s11-w14: assignment digest differs, base d06d0d5 185ce95b73 vs head 6b3d190c37 (head = head-again). Window status/objective/gap and the HiGHS bucket output are identical.
- base-u80-s12-w14: assignment digest differs, base d70b709c12 vs head 4ec4efd783 (head = head-again). Bucket stage hit the 60 s limit, same objective, same gap, same bucket output.
- onhandprobe-u80-s11-w14: window record differs: reported MIP gap 0.00058006 (base) vs 0.00055996 (head, head-again); status (time limit), objective and bucket output identical; assignments identical.
In all three, the HiGHS bucket output digest is identical across base and head, so the differing assignments are not explained by a differing HiGHS bucket output; the stage producing them (CP-SAT day stage) is a hypothesis from the digests, not isolated. Production code differs between base and head only in explain/why.py (import check). Cause not established. Recorded as failures per the rule; nothing was loosened. Files: docs/synth-v2-evidence/gate-run7/.

### Base d06d0d5 run twice (measurement, SYNTHETIC; CI run 46507744450, SHA d727b7b)

Fresh process each, same job, per-stage digests. tight-u100-s11-w14, base-u80-s12-w14, onhandprobe-u80-s11-w14: base vs base identical in all stages (HiGHS bucket output, window status/objective/gap, assignments, KPIs). So within one job, base was stable (1 pair per scenario).
Across jobs, base values differ from the earlier matrix run 46505720502 (base column) in all three:
- tight: base 185ce95b73 there; 6b3d190c37 here (equal to that run's head).
- onhandprobe: gap 0.00058006 there; 0.00055996 here (equal to that run's head).
- s12-w14: base d70b709c12, objective 484746.82 there; 34ae9676c7, objective 484748.28 here (a third value, neither is that run's head 4ec4efd783).
HiGHS bucket output digests were identical in the earlier run, so the earlier base/head difference is not isolated to a stage and is NOT attributed to the explain change: base differs from its own earlier-run values across jobs. Stability within a job does not show that the difference comes from changed code. No second round run without owner approval. Evidence: docs/synth-v2-evidence/base-twice/ and monolith-results synth-v2-results/base-twice-stage-compare/.

### Same-job base vs head, and node-cap probe (measurement only, SYNTHETIC; CI run 46509731788, SHA cb4ea4a; no gate change adopted)

Same job, base d06d0d5 and head interleaved x4 each (assignment digest prefixes; HiGHS bucket output identical in every run of every scenario):
- tight-u100-s11-w14: base 6b3d190c37, ee3e0cac1a, ee3e0cac1a, 6b3d190c37; head 6b3d190c37, 4bcfbf68a8, 6b3d190c37, 6b3d190c37. Base differs from itself in the same job; head too.
- base-u80-s12-w14: base d70b709c12 x3 and 4ec4efd783 x1; head d70b709c12 x4. Objective 484746.82, gap 0.00060458 identical in all 8.
- onhandprobe-u80-s11-w14: all 8 runs c8fc406dbf; gap 0.00054384 in all 8 (this job). The gap differs across jobs (0.00058006, 0.00055996, 0.00054384), i.e. wall-limit gap varies by job; assignments did not vary in the 8 runs.
Reading: the base/head assignment differences seen in matrix run 46505720502 are within the base's own same-job variation, so not attributed to the explain change. The varying stage is downstream of the identical HiGHS output (CP-SAT day stage is the hypothesis; not isolated).

Node cap: the harness has an existing opt-in `BUCKET_NODE_LIMIT` (default None; node_limit option passed to HiGHS). Harness-only `SYNTH_NODE_CAP=2000`, head code, 3 separate jobs x 2 runs per scenario:
- base-u80-s12-w14: one digest 9a18125e78 in 6 of 6 runs across 3 jobs; objective 484753.98, gap 0.00066188, HiGHS reports a solution/node limit stop.
- onhandprobe: one digest c8fc406dbf in 6 of 6; objective 540659.33, gap 0.00077007.
- tight-u100-s11-w14: c28bd06984 in 5 of 6, d2c12a6a8f in 1 of 6 (job 1); node cap also changes the result from Optimal (148443450.49) to a limit stop (148443455.23), so it is not proven optimal within the cap.
Reading: with cap 2000 the two HiGHS time-limited rows gave stable digests in 6 of 6 each, but the capped solution differs from the uncapped one (objective and gap differ; not comparable with uncapped rows), and tight still varied once, so the cap does not remove the day-stage variation. One cap value, 3 jobs; no more is claimed.

## Solver and stage classification (measured, SYNTHETIC; CI run 46512851778, SHA d284756; supersedes the label-based gate rule above)

Observation wrappers (`benchmarks/synth_v2_trace.py`, `SYNTH_TRACE=1`) record every solve call; they return the original result unchanged (w7 digest identical with and without tracing, local check). Per scenario, base d06d0d5 and head x4 each, same job:
- Stage 1, bucket: HiGHS via scipy.optimize.milp (`solve_mip`), 1 call per window. tight: Optimal, gap 0.0. base-u80-s12-w14: Time limit (HiGHS status 13), gap 0.00060458, 9563 nodes. onhandprobe: Time limit, gap 0.00054384, 9300 nodes.
- Stage 2, day models: CP-SAT (`solve_day_exact`), 14 solves per scenario, default workers (num_workers param 0). All 112 of 112 CP-SAT solves (8 runs x 14) per scenario were OPTIMAL. None was TIME_LIMIT.
- HiGHS bucket output (qty) identical in all 24 runs. In every run pair, each CP-SAT solve had the same status and the same objective even where the assignment digest differed. So the measured assignment differences are CP-SAT ties (alternative optima), not HiGHS and not objective changes.
- Assignment digests this job: tight base 6b3d190c37 x4; head 6b3d190c37 x3, 4bcfbf68a8 x1. s12 base d70b709c12 x3, 4ec4efd783 x1; head d70b709c12 x1, 4ec4efd783 x3. onhand c8fc406dbf x8.
- HiGHS time-limit rows (s12, onhand) are HiGHS wall-limit stops: gap and (for s12) objective vary across jobs (s12 objective 484746.82 vs 484748.28; onhand gap 0.00058006, 0.00055996, 0.00054384). A HiGHS record difference is a failure under the HiGHS bit gate.

Gate rule now (`benchmarks/synth_v2_gate.py`, `tests/test_synth_v2_gate.py`, 12 guard tests): HiGHS output (bucket qty, window status/objective/gap), KPIs: hard. Assignment digest difference: information only iff the solver trace shows the same CP-SAT call count, same status per solve, equal objective in every OPTIMAL solve (tied) or FEASIBLE (time limit), and HiGHS output identical; otherwise a FAILURE. No label allowlist; no trace means no exception. No solver, default, weight or tolerance changed. Nothing merges.

Gate on CI, matrix run 46514795182 (SHA 8a734cc): 7 of 7 ok. In that run no comparison differed at all (assignments, gaps and HiGHS output identical base vs head and head vs head-again), so the information-only branch was not exercised on CI; it is exercised only by the guard tests. A HiGHS wall-limit gap difference in a future run would fail the gate (HiGHS bit gate). Files: docs/synth-v2-evidence/gate-run8/.

## Phase 1: HiGHS time-limit variation across separate CI jobs (measured, SYNTHETIC; CI run 46517103237, SHA 5ffc15a)

Head code, defaults (60 s HiGHS limit), 8 jobs x 2 runs per scenario = 16 runs each. All 32 runs ended at the time limit (HiGHS status 13); the node count at the stop varied (8,480 to 14,176).
- base-u80-s12-w14: 2 distinct incumbents. Objective 484746.8226 (8 runs) or 484748.2787 (8 runs); relative range 3.0e-6. Gap 6.046e-4 to 6.076e-4. Dual bound constant 484453.75. Bucket-qty digests: 2; assignment digests: 3 (34ae9676c7, 4ec4efd783, d70b709c12).
- onhandprobe-u80-s11-w14: 3 distinct incumbents. Objective 540654.3605, 540654.6027 or 540659.3333; relative range 9.2e-6. Gap 5.295e-4 to 5.600e-4 (earlier jobs also showed 5.438e-4 and 5.801e-4, so the observed gap range over all measured jobs is 5.295e-4 to 5.801e-4). Dual bound 540356.59 or 540368.10 (relative spread 2.1e-5). Bucket-qty digests: 3; assignment digests: 5.
- Within one job, the 2 runs also differed (onhandprobe jobs 3 and 4: objective and bucket output; onhandprobe job 5 and s12 job 2: assignments only). So the variation is not only runner to runner. Cause is not measured (wall-limit stop with different search progress is a hypothesis).
- Not measured here: KPI ranges across these runs.
Reading: the earlier statement "HiGHS bucket output identical" held only within the earlier jobs; across jobs the HiGHS incumbent at the time limit does vary. Phase 2 (a separate gate with declared bounds) is NOT applied; it changes the failure condition and needs the owner's approval first. The gate on this branch is unchanged. The information-only branch of the gate was exercised only by unit tests, not on CI, because matrix run 46514795182 showed no difference.

## KPI variation across the same time-limit configuration (measured, SYNTHETIC; CI run 46519332142, SHA e250f2e; nothing applied)

Second batch: head code, defaults, 8 jobs x 2 runs per scenario, all 32 runs at the HiGHS time limit ("best incumbent observed within limits", not optimal, not proven). KPIs recorded this time.
- base-u80-s12-w14 (16 runs, both incumbents seen: objective 484746.8226 and 484748.2787): constant: assignments 139, setups 55, changeover_minutes 285, production_minutes and energy_proxy 80638.686. Varying: early_unit_days 853942.19 to 855398.23 (abs 1456.04, rel 1.7e-3), proxy_cost 484746.82 to 484748.28 (abs 1.456, rel 3.0e-6, tracks the incumbent objective), backlog_unit_days 481.14288044445 to 481.14288044536 (abs 9.1e-10, float noise), backlog_units_end 0.0 to 9.3e-11 (float noise).
- onhandprobe-u80-s11-w14 (16 runs): in this batch only ONE incumbent appeared (objective 540659.3333), and every KPI was constant. Gap 5.387e-4 to 5.600e-4; dual bound 540356.59, 540365.30 or 540368.10. The three incumbents of the first batch (540654.36, 540654.60, 540659.33) did not all appear, so onhand KPIs under a differing incumbent are NOT measured.
- Union of both batches (32 runs per scenario): s12 objective relative range 3.0e-6, gap 6.046e-4 to 6.076e-4; onhand objective relative range 9.2e-6, gap 5.295e-4 to 5.600e-4 (5.801e-4 in an earlier separate job).

## Separate gate for the s12 HiGHS time-limit window (APPLIED on this branch, owner approval 2026-11-30 23:53; SYNTHETIC)

Applies to label base-u80-s12-w14 only. The window result is "best incumbent observed within limits": never optimal, never proven. Rule (`benchmarks/synth_v2_gate.py`, `TIME_LIMIT_BOUNDS`; guard tests in `tests/test_synth_v2_gate.py`, one pair per bound):
- HiGHS status must stay time limit; seq_status ok.
- Objective within 2e-5 relative; gap <= 7e-4; dual bound within 5e-5 relative (closeness only, no optimality inference).
- KPIs: exact equality for assignments, setups, changeover_minutes, production_minutes, energy_proxy; proxy_cost within 2e-5; early_unit_days within 3e-3; the existing 1e-9 rule for backlog_unit_days and backlog_units_end and any other key.
- Bucket qty and assignment digests: information only in this class.
Caveats (stated plainly): these are PROVISIONAL OBSERVED BOUNDS from a small sample: 16 runs per scenario in the KPI batch, 32 in the union of two batches. A value outside them fails and opens an investigation. Differing incumbents appear at a low rate (3 incumbents in one batch, 1 in the next for onhand). The bounds are NOT adjusted without a new measurement.
KNOWN LIMIT: onhandprobe-u80-s11-w14 stays on the FULL existing gate with no KPI bounds. It may fail intermittently when a differing incumbent appears. It is not loosened until measured under a differing incumbent.
Unchanged: tight and over stay recorded explain strict failures; explain_late unapproved; nothing merges; no solver, default, weight or tolerance change.

Matrix run 46521554249 (SHA 616e896): 7 of 7 gate ok, no hard failure. Information-only branches exercised on CI in this run: base-u80-s11-w7 (CP-SAT tied, 1 comparison), over-u115 (CP-SAT tied, 2 comparisons), base-u80-s12-w14 (time-limit bounds gate, assignment digest differed within bounds, 1 comparison). onhandprobe showed no difference in this run (full gate), so its known limit was not exercised. One matrix run is a small sample. Files: docs/synth-v2-evidence/gate-run9/.
