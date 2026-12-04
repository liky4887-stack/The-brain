# DECISION SPEC: should DEFAULT_CHG_ALLOWANCE move from 0.15 to 0.25?

Status: spec only. Nothing here has been executed. No default changes, no merge, no code change. Nothing runs until the owner's typed "موافق" for this exact text, including the thresholds in section 7.

## LIMITS (read first)
All instances are SYNTHETIC (families DAIRY+BAKERY). Even the strongest result here says nothing about a real plant. The class-S v3 experiment ended NOT EVALUATED on its pinned criterion (docs/CLASS-S-SPEC-V3.md, section 9, on main); its SKU/backlog numbers are POST-HOC diagnostic only and are NOT evidence for this decision. This spec pins the metric, the seeds and every threshold before anything runs.

## 1. Question
Is raising the changeover allowance from 0.15 (current default) to 0.25 worth its cost? One experiment measures the benefit (lateness) and the cost (proxy_cost and output) on classes S, M and L together. v3 measured the benefit side only, in a unit that turned out undefined; this spec is the decision-grade replacement.

## 2. Change under test (no code change)
One existing parameter, `chg_allowance` (two_level.py, default `DEFAULT_CHG_ALLOWANCE = 0.15`), passed explicitly per run. Arm A = 0.15 (current default). Arm B = 0.25. Same code, same time limits, same machine, same linking (code default), paired per seed. No default changes.

## 3. The metric (pinned, taken from the independent validator)
All measures come from `validate_window_plan` (packages/brain-core/brain_core/rolling/two_level.py on the pinned code SHA), which recomputes everything from the returned lots and the records, never from solver output.
- LATENESS (primary): the validator's per-SKU daily stock walk (`_daily_walk`): stock = opening + cumulative production - cumulative demand, per SKU per day; stock below zero at end of day is backlog. Measures: `backlog_unit_days` (primary) and `backlog_units_end`.
- STATED PLAINLY: the validator defines no per-order and no per-lot lateness. This spec deliberately does NOT use "late orders" or "late lots" as a metric. The unit question that stopped v3 cannot recur: the unit here is the validator's backlog unit-days, pinned now.
- COST: `proxy_cost` at the repo's default weights (setups x 50 + backlog unit-days x 1000 + early unit-days x 0.001), reported with its components (setups, changeover_minutes, early_unit_days) so the tradeoff is visible, since proxy_cost itself contains the lateness term.
- OUTPUT: total produced units (sum of lot quantities) and validator `production_minutes` per plan.
- Guard only: wall time per run.

## 4. Instances (fresh, verified unused)
Seed audit 2026-12-04, read-only, across every remote branch: the class generator (gen_instances.py, families DAIRY+BAKERY) has been run for class S seeds 101-110, 111-120, 121-130, 131-190; class M seeds 201-210; class L seeds 301-305. Chosen fresh ranges, none used anywhere:
- Class S: seeds 191-250 (60), params as gen_instances.py: 2 lines, 12 SKUs, 6 days, utilisation 0.5, 4 raw materials.
- Class M: seeds 211-240 (30): 4 lines, 30 SKUs, 7 days, utilisation 0.65, 8 raw materials.
- Class L: seeds 306-315 (10): 6 lines, 60 SKUs, 7 days, utilisation 0.8, 12 raw materials.
Instance digests (gen_instances.py digest) are written to the results file and its SHA-256 recorded BEFORE any solve. Harness: benchmarks/headtohead on the unmerged branch feat/bench-results, pinned at 4d967a6758a411b8ca8a087c13c801b2b5f7d693; if the branch later moves, this SHA is what the result depends on. Product code pinned at the main SHA recorded at run time in the results file. Environment must match env.json (highspy 1.9.0, ortools 9.12.4544, scipy 1.15.3, numpy 2.2.6, Python 3.10.12, 2 CPU, 1982 MB) or the run aborts.

## 5. Budgets and arms
Per benchmarks/headtohead/PROTOCOL.md: class S 30 s per run (bucket 24 s / sequencing 6 s), class M 120 s (96/24), class L 300 s (240/60). One run per seed per arm, each in a fresh process. Arm order interleaved per seed (A then B) so drift hits both alike.

## 6. Gates (checked before any verdict)
- G1 determinism: re-run arm A on (a) every seed late under A and (b) every seed where the arms differ in validity. The re-run lots must be identical to the first run. Any difference: STOP, report, no verdict.
- G2 validity: a run with validator findings is INVALID and recorded raw. If invalid runs exceed 2 of 60 on S or 1 of 30 on M or 1 of 10 on L under either arm: STOP, report; the comparison is not trustworthy.
- G3 headroom (class S benefit question only): at least 8 of the 60 S seeds must have backlog_unit_days > 0 under A. If fewer: the benefit side is untestable; report the cost side for all classes, mark benefit "no headroom", no CONFIRM-CHANGE.

## 7. Decision criteria (fixed here, before any run)
Thresholds below are proposed by the spec's author and pinned now. They are NOT derived from the v3 numbers (those are post-hoc and a different unit).
Benefit, on class S:
- BEN1: on the S seeds late under A, total backlog unit-days under B is less than 50% of the total under A.
- BEN2 (no harm): B has backlog_unit_days > 0 on at most 2 of the S seeds that were on time under A.
Cost, on every class (S, M, L separately; no pooling across classes):
- COST1: median per-seed proxy_cost ratio B/A <= 1.05. Seeds where both arms have proxy_cost 0 are excluded from the median; a seed where A is 0 and B is not counts as B worse.
- COST2: median per-seed produced-units ratio B/A >= 0.98.
- COST3: B worse than A on proxy_cost (relative difference > 1e-4) on at most one third of the class's seeds.
Guard, reported not deciding: median wall-time ratio B/A per class; flagged if above 1.5.
Verdict:
- CONFIRM-CHANGE = G1-G3 pass AND BEN1 AND BEN2 AND COST1-COST3 on all three classes. It means only: the evidence supports asking the owner to change the default to 0.25. The default change itself is a separate owner decision and a separate change. Nothing here changes the default.
- KILL = any gate fails, or BEN2 fails with 5 or more harmed on-time seeds, or any COST criterion fails on any class.
- Anything else = INCONCLUSIVE, reported as such.
- Changing any rule in this section after a run is marked POST-HOC with the reason.

## 8. What a result can and cannot say
CONFIRM-CHANGE speaks only about these synthetic classes, budgets and machine. It does not cover real data, other families, or other allowance values (0.20, 0.30 are untested). A KILL leaves the 0.15 default standing with the question closed for 0.25.

## 9. Resources and outputs
Estimated wall (upper bounds, solves can stop early): S about 4 min, M up to 2 h, L up to 100 min; interleaving keeps drift symmetric. Free machine, no spend. Outputs: per-seed raw lots JSON, validator output and digests, plus one numbers-only summary on the monolith-results branch. No merge of anything; the spec itself is delivered on this docs branch only.

## 10. Approval needed
The owner's typed "موافق" for this spec, including the thresholds in section 7. Until then nothing runs, not even a digest generation on these seeds.
