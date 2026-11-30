# Synthetic end-to-end test v2: "Nordvik Metalworks" (INVENTED)

Everything here is synthetic. The company, products, orders, BOMs, capacities, costs and results are invented. None of it is real or customer data and none of it says anything about real performance.

Branch `feat/synth-e2e-v2`, NOT merged, main untouched. Final measured code: see the SHA in each `run.json` (`sha`). Runs: CI `synth-e2e-v2` runs 46491626490 (e4adcfa), 46492126676 (330e247), 46492899077 (2bc06dd). Tables below are from the last one (2bc06dd): Python 3.11.18, numpy 2.2.6, scipy 1.15.3 (HiGHS via scipy.optimize.milp; `highspy` absent), ortools 9.12.4544, 4-vCPU ubuntu runner, linking M v2, weights 50/1000/0.001, bucket limit 60 s, sequencing limit 10 s per day, one job per runner.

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

## Defect found and fixed (branch only)
`explain_late` (used by the copilot) compared each order alone with the SKU's total production, so later orders of a multi-order SKU looked on time. Reproduced on this company: before the fix explain reported 1-2 lines against 14 in the CSV-only audit (saved failing output: `docs/synth-v2-evidence/explain_late_failing_before_fix.txt`; test `tests/test_synth_v2.py::test_explain_late_matches_independent_cumulative_audit` failed first). Fix: cumulative demand due by the order's due day (the audit's definition). After the fix explain and the audit agree on all 7 scenarios (line counts equal; unit totals equal within whole-unit rounding). Solve paths untouched: no solve module imports explain, and `plan.csv` of base-u80-s11-w7 is identical before and after the fix (sha d5934529d7b4..., also identical on local and CI machines). This replaces the earlier reverted FIFO change and removes the strict xfail pin in `tests/test_copilot_full_plan.py`. It needs the user's decision before any merge.

## Reproduce
`python benchmarks/synth_v2_run.py OUT LABEL SEED UTIL [--window 7|14] [--calendar weekday] [--onhand N] [--paths]`; matrix: `benchmarks/synth_v2_matrix.sh OUT`; CI: push to `synth-e2e-v2/run*`.
