# D-ORB-1 spec: orb07 crash diagnostic on the CI runner

Date: 2026-12-08. Owner-approved 18:19 (with P1-1, P1-2). Diagnostic only: no engine, default, solver, or limit change. jobshop1.txt is downloaded at run time and never committed (license rule); md5 checked against the frozen reference table (827426b651ad5c76eedb55b152677a25).

## Background (measured)

- B1 D-family CI run (600s tier, workers=8, seed=42): orb07 (OR-Library jobshop1.txt, 10x10, proven optimum makespan 397) crashed: validate_schedule raised "overlap on machine M0" from a FEASIBLE/OPTIMAL CP-SAT solution, 1.96s in. D-CORRECT recorded KILL on that crash.
- Local (this workstation): 34/34 clean orb07 solves, all hitting the proven optimum 397 (15x workers=8 plus more). The crash does not reproduce locally.

## What runs

.github/workflows/d-orb-1-diag.yml (dispatch-only): matrix orb01-orb10 x workers {1, 8} x 20 reps, tier 60s, seed 42, via bench/b1/orb_diag.py. 400 solves total, one artifact per (instance, workers). Every entry records status, makespan, internal validation flag, independent validator cross-check (validate_jsp), exception repr + traceback on crash, wall time.

## Pre-stated verdict classes (fixed before the run)

1. REPRODUCED-SAME: any solve raises the same validate_schedule overlap signature -> the crash is live on the CI runner. The 20-rep matrix gives its rate and whether it is worker-count-dependent (workers 1 vs 8). Next step then: engine defect report with the traceback and rate; fix on a feature branch.
2. REPRODUCED-OTHER: crashes with a different signature -> new finding, reported with tracebacks; orb07-overlap treated per class 1 if it also appears.
3. NOT-REPRODUCED: 0 crashes in all 400 solves -> the crash is not stable on the runner. D-CORRECT's KILL stands as the record of the original run; the engine path is not demonstrably broken. Next step then: one-off B1 D-family re-run at the 600s tier as the follow-up measurement.

Independent of the class: any solve returning validated=True with a makespan different from the frozen proven reference, or a validator cross-check mismatch, is a correctness finding reported separately.

## Criteria rule

These classes are stated before the run and will not be amended after seeing data. Any post-hoc analysis is labeled post-hoc and dated.
