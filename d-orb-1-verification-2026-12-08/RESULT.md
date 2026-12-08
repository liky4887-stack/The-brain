# D-ORB-1 verification result: orb07 overlap fix

Date: 2026-12-08. Fix: fix/orb07-overlap (validator-only), merged to main @ 1d871a8. Run: https://github.com/liky4887-stack/The-brain/actions/runs/48147810660 on main @ 1d871a8, 2026-12-08. Owner approval (موافق): 2026-12-08 21:55 EET, for this exact verification run (orb07, workers=8, 20 reps, tier 60, seed 42). Criteria pre-stated before the run: CONFIRM if 0/20 crashes with all makespans 397; INCONCLUSIVE if any crash. Raw JSON: private monolith-results repo (folder d-orb-1-verification/), verified entry-by-entry before this doc was written.

## Verdict (as written before the numbers)

CONFIRM, per the pre-stated criteria: 0/20 crashes, all makespans 397. The orb07 workers=8 "overlap on machine M0" defect is fixed on main.

## Numbers (from the artifact JSON, verified entry by entry)

- orb07, workers=8, seed 42, tier 60: 0/20 crashes (was 5/20 before the fix, same spec).
- All 20 reps: status OPTIMAL, makespan 397 (the proven optimum), internal validation passed, independent validator (validate_jsp) valid, objective match true.
- Wall time per rep: 0.788s - 2.503s.
- Statistical note: at the pre-fix crash rate (5/20), a clean 0/20 has probability about 0.3% if the defect were still live, so 0/20 is strong evidence, consistent with the proven mechanism.

## Root cause (proven during diagnosis, for the record)

- orb07 contains exactly one zero-duration operation (job 9, last route position, machine M0, op index 99 - the highest index, so it always sorted last on start-time ties).
- CP-SAT no_overlap legally places a zero-length interval at the same time point as another operation; workers=8 portfolio search returned such solutions, workers=1 deterministically did not.
- validate_schedule's adjacent-pair overlap check flagged the pair (positive op, zero op) at equal start as an overlap -> ValueError('overlap on machine M0') on feasible, independently valid solutions.
- Proof during diagnosis: a real OPTIMAL 397 solution with the zero op moved to a coincident point raised on the old code with the identical message; the independent validator accepted the same vector (valid, 397).

## Fix (validator-only; no solver, default, or limit changes)

- cpsat_solver.py: the overlap check drops zero-duration ops from the sorted list before the adjacent-pair check (pair condition unchanged: s1 + dur1 > s2). Zero-duration ops occupy no time (half-open [s, s+d)), so they can neither overlap nor be overlapped - and out of the list they cannot sit between two genuinely overlapping positive ops and hide a real overlap (v1 flaw caught by the repos agent, fixed in v2).
- Regression tests (tests/test_jobshop.py): zero-duration op sharing a start point validates; zero op at a point inside another op's window validates; zero op between two genuinely overlapping positive ops still raises; genuine overlap still raises.
- Local tests: tests/test_jobshop.py (8) + tests/test_stage4.py (19) = 27 passed.

## What is NOT claimed

- No claim beyond the pre-stated criterion: one 20-rep CI run at the approved spec. The mechanism proof stands on the deterministic reproduction, not on the 0/20 alone.
- No solver, default, or limit behavior changed; the fix only stops the validator from rejecting feasible schedules and from missing genuine overlaps hidden behind zero-duration ops.

## Next step

None for this defect. Open items from the 2026-12-08 stream are tracked separately (feat/inv-state @ f8afa37 awaits the owner's merge line).
