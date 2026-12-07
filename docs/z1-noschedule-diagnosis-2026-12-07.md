# Z1 no-schedule failures - measured diagnosis (2026-12-07)

Diagnostic only, ordered by the owner 2:58 PM Dec 7 ("find the cause"). No default changes, no solver/weight/limit changes. Subject: the 19-22% engine failures in Z1 verdict run 1 (https://github.com/liky4887-stack/The-brain/actions/runs/47815588479, head 5c3b505): 39/44/44 of 204 epoch-scope runs per repeat returned no schedule.

## Measured (from the 9 run artifacts z1-{4M,7M,16M}-r{1,2,3} of run 47815588479, plus local re-execution of the harness at 5c3b505)

- 127 failed run-cells of 612; 44 distinct (scope, period, epoch) cells; 39 failed in all 3 repeats (deterministic), 5 only in some repeats (the UNKNOWNs).
- Failure statuses: 117 INFEASIBLE, 10 UNKNOWN. Failures concentrate in 16M Oct (8 cells) + 16M Nov (most epochs) + 7M Oct (8 cells, all epochs >= day 20); zero failures in 4M.
- Failed cells have no engine result recorded, zero unproducible components, and baseline B1 produces a schedule for every one of them - so the data is schedulable.

## Cause 1 (23 of 39 stable cells): over-horizon component makes the model INFEASIBLE

`bench/z1/z1_run.py` constrained `start[c] + dur[c] <= H` unconditionally, even for a dropped component. In 23 cells one component (Lp0099, cycle 65 s, qty 13,780-25,552 units -> duration 895,700-1,660,880 s) exceeds H = 864,000 s, so no start value satisfies the constraint and the whole model is INFEASIBLE instead of the component being dropped. Verified cell-by-cell: every one of the 23 cells has exactly this component over horizon.

## Cause 2 (16 of 39 stable cells): circuit forces every machine to produce

The per-machine CP-SAT circuit had no self-loop on the source node, so the circuit had to pass through the source, forcing >= 1 distinct component on every machine that has any eligible component. In all 16 remaining cells (16M Oct day 20+, 7M Oct day 20+) the max bipartite matching machines -> distinct producible components is 15 < 16 machines (16M) or 6 < 7 (7M), so the constraint is unsatisfiable. Verified: bipartite matching computed per cell explains all 16; and a single-machine model with all components dropped is INFEASIBLE at 5c3b505 while the same machine with one component is feasible.

## Cause 3 (5 cells, the UNKNOWNs): 30 s time limit vs model size

5 cells (16M only, 84-93 jobs, matching feasible) returned UNKNOWN = time limit reached with no solution found. Measured: at a 100 s limit a feasible solution exists (FEASIBLE, wall 100.8 s) - so these are time-limit failures, not infeasibility. The forced-all-machines-active coupling (cause 2) makes the search needlessly hard even when satisfiable.

## Fix (branch fix/z1-circuit-drop, head 28beb58; NOT merged to main)

1. `start + dur <= H` enforced only when the component is produced (dropped components have no interval).
2. Source node self-loop: a machine may legitimately produce nothing.
No time limits, seeds, workers, weights or defaults changed. Regression tests tests/test_z1_harness.py (3 tests, all pass) + .github/workflows/z1-harness-tests.yml.

## Post-fix verification (local, harness at 28beb58, same data md5)

- 7M Oct 1728000 (was INFEASIBLE): OPTIMAL in 1.4 s, 0 violations.
- 16M Nov 0 (was INFEASIBLE): FEASIBLE dropped=14 at the 30 s limit, 0 violations.
- 16M Aug 1728000 (was UNKNOWN): FEASIBLE dropped=33 at the 30 s limit, 0 violations.

## Interpretation (labelled interpretation, not a verdict)

All 44 failure cells were harness encoding bugs, not data infeasibility and not engine-weakness evidence. The Z1-RUN-1 KILL stands as recorded (criteria applied as frozen to the harness as run); the harness bugs are fixed under a new spec (docs/z1-run-2-spec.md) before any re-run.

Not tested: whether the fix changes the verdict (that is what Z1-RUN-2 measures); food sequencing; processing-time variability; lead-time variability; executed-schedule comparison; real stock-outs; BOM change over time.
