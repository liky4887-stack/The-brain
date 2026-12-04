# SPEC: bucket-model changeover fix for small-instance lateness (NOT RUN, awaiting owner "موافق"; revision 2)

Status: spec only. Nothing in this document has been executed. No default changes, no merge.

## 1. Problem (measured, from benchmarks/headtohead/REPORT.md on main c3dda1e)
- MEASURED: default config lost 30/30 small-instance (S) pairs against the comparison solver.
- MEASURED: seeds 106, 107, 109, 110 leave lots 1 to 2 days late.
- MEASURED: on 106, 107, 109 (and 104 at margin 0) the day-repair loop moves a chunk to the next day because that day's exact model is INFEASIBLE. 110 was not stage-diagnosed. 103 is void.
- MEASURED: the bucket model (rolling/two_level.py ~lines 363-373) charges a flat 15% changeover allowance and no per-state changeover.
- MEASURED: missing capacity is 30-300 min on 1440-min lines (Spec C, C2 confirmed 4/6, WEAK). Margin-0 ablation was KILLED.
- MEASURED: linking v2 gave 0/10 late on seeds 111-120 vs 3/10 under v1; untested on 106/107/109/110.
- HYPOTHESIS (cause NOT established): the bucket day mix is infeasible once true sequence-dependent changeovers are charged, so the flat 15% allowance under-reserves on small instances.

## 2. Candidate change (on a feature branch, flag OFF by default)
Add an opt-in flag `bucket_changeover="state"` : in the bucket model, replace the flat 15% allowance by a lower bound on changeover time derived from the setup matrix and the number of distinct states assigned to a line-day (e.g. (distinct_states - 1) x min off-diagonal setup). Default stays the current behaviour. No change to any default.

## 3. Experiment design (to run ONLY after "موافق"; revision 2, after owner review)
Arms: A = current default; B = flag on. Same code, same limits, same machine, paired per seed.
Seeds, two roles:
- DECISIVE seeds: 121 to 130 (class S), never seen. Check done for this revision (no run, no generation): benchmarks/headtohead/gen_instances.py pins S to seeds 101-110; the diagnostic used 111-120; a search of benchmarks/headtohead on every remote branch found no use of 121-130. The generator `make_instance("S", seed)` takes any integer seed, so 121-130 are valid. Scope of the check: headtohead code and reports on all remote branches as of 2026-12-04; a run done off-repo would not appear. If any of 121-130 is found to have been run, it is replaced by the next unused seed and this is disclosed.
- REVIEW-ONLY seeds: the 4 losing seeds (106, 107, 109, 110) and 111-120. Reported in full, but they do NOT decide the verdict (they were seen before the criteria, and 106-110 shaped the hypothesis).
Instance digests for 121-130 are recorded before any solve, as was done for 111-120.
Linking version fixed at the code default (v1) in both arms. A v2 pass is a separate, labelled run.
Metrics per seed: lots late, max lateness days, total tardiness, day-repair moves, wall time, status. A time-limit stop is written "no solution found within the limit", never "infeasible".

## 4. Criteria, fixed BEFORE any run, computed on seeds 121-130 only
Primary, all must hold for CONFIRM:
 P1. Total late lots over 121-130 under B is lower than under A.
 P2. B is worse than A (more late lots) on at most 1 of the 10 seeds, and on none by more than 1 lot.
 P3. Day-repair moves under B are lower than A on at least 6 of the 10 seeds.
Secondary (reported, cannot decide the verdict alone, in either direction):
 S1. Median wall time under B is at most 1.5x A.
 S2. Review-only seeds: direction on the 4 losing seeds and on 111-120, reported as a table.
KILL: P1 fails (B not lower in total late lots), OR B is worse than A on 3 or more seeds.
INCONCLUSIVE: anything else; reported as inconclusive, not relabelled.
Explicit and intentional: if B is worse than A on exactly 2 of the 10 seeds, the verdict is INCONCLUSIVE (P2 fails, so not CONFIRM; the KILL rule needs 3 or more worse seeds, so not KILL), provided P1 holds. It is a deliberate gap between the two rules, not an oversight, and it is reported as inconclusive without relabelling.
If S1 fails while P1 to P3 hold, the report says CONFIRM on primary with a wall-time cost flagged, and the owner decides. If S1 holds while a primary fails, the verdict is not CONFIRM.
A confirm supports only "this change reduces lateness on these 10 fresh seeds". Default change and merge stay the owner's call. If the baseline A has 0 late lots on most of 121-130 the test has no power; that is reported as INCONCLUSIVE (no headroom), not as confirm.

## 5. Post-hoc disclosure
- The ORIGINAL thresholds (revision 1) were set after the old results on 101-120 were seen. This is disclosed, and it is why those seeds are review-only now.
- The criteria for 121-130 in section 4 are fixed in this document before any run on those seeds. Any change after a run is marked POST-HOC with the reason.
- The hypothesis itself (section 1) came from seeds 104-110, so its direction is not independent of them; 121-130 are the independent test.

## 6. Resources and limits
2 CPUs, 2 GB RAM box; the small instances only. No spend, free GitHub only. Results go to a feature branch, with the raw per-seed table.
