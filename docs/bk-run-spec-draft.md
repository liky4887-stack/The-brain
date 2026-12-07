# BK-RUN-1 spec - DRAFT 2026-12-07 (NOT approved, NOT frozen, nothing runs)

Owner rule: verdict runs need his explicit approval after the spec is shown. This is the draft to show. Data profile: docs/bk-profile-2026-12-07.md. Sources: Mendeley 7x5t3rxx5f (BK20), dhgbssb8ns (BK50, BK15), Babor & Hitzmann 2022, real bakery line data.

## 1. Task (proposed)

Job-shop scheduling per file (BK15, BK20, BK50 as three instances): each (product group, product) pair is a job with an ordered routing of stages; each stage needs one resource from its category (machine category from the registry, or `Manual` = an employee); employees work only inside their shift windows; machines are interchangeable within a category. Objective: minimize makespan (production minutes from time 0 to the last stage end). No due dates exist in the data (measured, docs/bk-profile-2026-12-07.md), so no tardiness metric is proposed.

## 2. Data prep (all disclosed, none silent)

1. stage_name normalization: strip, collapse case, fix "DIviding" -> "Dividing", "Doug rest"/"Dough Rest" -> "Dough rest" (measured variants in the profile); mapping table committed with the harness.
2. Merged cells: machine registry parsed from the top block; stage rows below; `dataset` column ignored.
3. bowl_time_WT modelled as a wait that does NOT hold the resource (bowl time = dough resting outside the machine, per the Parameters sheet naming); flagged INFERRED - the sheet documents the column name but not its scheduling semantics.
4. batches: a stage with batches = k runs k consecutive identical operations on the same resource (duration_PT each); flagged INFERRED.
5. pr_group "internal dependency" (description sheet) is NOT modelled as a constraint (semantics not stated); disclosed, groups reported with results.
6. Employee_required/Fixed_position/extended_time (BK20-only columns) applied as stated: Employee_required = Yes means an employee must be present for the whole stage; Fixed_position = 1 on all rows (no-op); extended_time added to duration_PT (2 rows).

## 3. Metrics

Makespan per instance (minutes). Resource idle share. Shift-window violations (must be 0). Stage-on-wrong-category violations (must be 0).

## 4. Baselines (deterministic, same evaluator, written before the run)

B1: shortest-processing-time-next per category queue. B2: serial SGS in product order (group, product, stage order). Both respect shifts, categories, batch counts.

## 5. Criteria (DRAFT - frozen only on his explicit approval)

CONFIRM: zero violations on all three instances AND engine makespan strictly below B1 and B2 on all three. KILL: any violation OR engine makespan >= the better baseline on any instance. UNDECIDED otherwise. Repeats: 3 per instance, bit-identity checked and reported (time-limited CP-SAT caveat as in Z1-RUN-2 spec). Time limits: 60 s per instance (BK instances are small: 159-448 stage rows).

## 6. Labels

REAL (collected from a real bakery line per the authors), no anonymization stated beyond generic product names ("Product 1", "Pastry type I"). First food-domain dataset in the verdict docs.

## 7. Not tested (frozen)

Due-date priority; sequencing changeovers; stock; lead-time variability; executed-schedule comparison (no timestamps); demand variability.
