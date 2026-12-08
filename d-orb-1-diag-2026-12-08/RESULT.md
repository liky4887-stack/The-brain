# D-ORB-1 result: orb07 crash diagnostic

Date: 2026-12-08. Spec: docs/d-orb-1-spec.md (owner-approved 18:19). Run: https://github.com/liky4887-stack/The-brain/actions/runs/48110484863 on feat/d-orb-1-diag @ dc390c8, 2026-12-08, all 20 matrix jobs completed. Raw JSONs: private monolith-results repo, main fae405e, folder d-orb-1/.

## Verdict (as written before the numbers)

REPRODUCED-SAME, per the pre-stated class rule: the orb07 crash is live on the CI runner with the same signature as the original B1 D-family failure, and it is worker-count-dependent. Next step per the spec: an engine defect report with traceback and rate; fix on a feature branch.

## Numbers (from the 20 artifact JSONs, relayed by the repos agent)

- orb07, workers=8: 5/20 crashes (25%), reps 1, 3, 6, 10, 15. Each: ValueError('overlap on machine M0') raised in validate_schedule (cpsat_solver.py:97) via solve_jobshop:70 - the same signature as the original B1 crash.
- orb07, workers=1: 0/20 crashes.
- The other 18 jobs (orb01-orb06, orb08-orb10, each at workers 1 and 8): 0/20 crashes each.
- Non-crashed reps: no internal-validation failures, no independent-validator mismatches, no objective mismatches.
- Total: 5 crashes in 400 solves, all on one cell (orb07 x workers=8).

## Consistency with prior evidence

- Original B1 D-family CI run: orb07 crashed with the same signature at workers=8 (measured).
- Local workstation: 34/34 clean orb07 solves at the proven optimum 397 including 15 at workers=8, plus 2/2 in the package smoke test (measured). The crash did not reproduce locally.

## What is NOT claimed

- No cause is asserted. The measured facts are: same-signature crashes only on orb07, only at workers=8, on the CI runner, at a 5/20 rate; orb07 is the smallest instance in the set (10x10, proven optimum 397). Anything beyond these facts would be a guess and is excluded per the spec's rule.

## Next step (per spec class REPRODUCED-SAME)

Engine defect report with the traceback and rate (the orb07-w8 artifact JSON carries the tracebacks; one file requested for the record), then diagnosis and a fix on a feature branch. No default, solver, or limit changes; any fix merge needs the owner's explicit line.
