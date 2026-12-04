# SPEC: bucket-model changeover fix for small-instance lateness (NOT RUN, awaiting owner "موافق")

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

## 3. Experiment design (to run ONLY after "موافق")
Arms: A = current default; B = flag on. Same code, same limits, same machine, same seeds, paired.
Seeds: the 4 losing seeds (106, 107, 109, 110) plus fresh seeds 111-120. Linking version fixed at the code default (v1) in both arms; a second pass with v2 is a separate labelled run, not mixed in.
Metrics, per seed: lots late (count), max lateness days, total tardiness, day-repair moves, wall time, status. Time-limit stops are recorded as "no solution found within the limit", never "infeasible".

## 4. Criteria, stated BEFORE running
CONFIRM (the hypothesis is supported) only if ALL hold:
 1. On the 4 losing seeds: B has strictly fewer late lots than A on at least 3 of 4, and no seed worse.
 2. On 111-120: B is no worse than A on late lots in every seed, and total late lots over the 10 seeds do not increase.
 3. Day-repair moves under B are lower than A on at least 3 of the 4 losing seeds.
 4. Wall time under B is at most 1.5x A on median.
KILL (hypothesis rejected) if ANY holds:
 1. B fixes lateness on 0 or 1 of the 4 losing seeds.
 2. B is worse than A on any of 111-120 for late lots.
 3. Day-repair moves do not fall on at least 2 of the 4 losing seeds (then the cause is not the changeover model).
INCONCLUSIVE: anything else (e.g. 2 of 4 fixed). Reported as such; no relabelling as a win.
A confirm result supports only "this change reduces lateness on these seeds", not a default change. Default change and merge remain the owner's call.

## 5. Post-hoc disclosure
Criteria above are fixed before any run. Any criterion added or changed after seeing results will be marked POST-HOC in the report with the reason. Existing results on these seeds (section 1) were seen before this spec was written; the thresholds were chosen with that knowledge, which is itself disclosed here.

## 6. Resources and limits
2 CPUs, 2 GB RAM box; the small instances only. No spend, free GitHub only. Results go to a feature branch, with the raw per-seed table.
