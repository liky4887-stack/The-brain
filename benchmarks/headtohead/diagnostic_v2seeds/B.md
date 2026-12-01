# DIAGNOSTIC Spec B: linking M v1 vs v2 on NEW unpinned S seeds 111-120 (not benchmark rows, not product default; SYNTHETIC)

Machine/env: this VM, 2 vCPU Xeon, 1982 MB, Python 3.10.12, highspy 1.9.0, ortools 9.12.4544, scipy 1.15.3, numpy 2.2.6 (env_pins output equals env.json). Same budget for all runs (30 s: bucket 24 s, sequencing 6 s), margin 0.15 (product default), weights and solver settings default, rep 1, one run at a time, fresh process per run, env var BRAIN_LINKING_M only (v1 = product default as found, v2 = DIAGNOSTIC arm); no product code or default changed. Instances generated with the harness's make_instance for class S (same parameters as pinned S); they are NOT in instances.json. Their digests were recorded and pushed BEFORE any run (commit 7af2a40, file new_seed_digests.json) and every run asserts its instance digest equals the recorded one. Raw rows: rows.jsonl.

Criteria written before any run (from the approved spec): n1 = seeds with backlog_unit_days > 0 under v1; n2 = same under v2. INCONCLUSIVE if n1 < 3. CONFIRMED as a material factor if n1 >= 3 and n2 <= floor(n1/3) and no seed has more backlog under v2 than v1. KILLED if n2 >= 0.67 x n1 or two or more seeds have more backlog under v2 than v1. Otherwise partly.

| seed | instance digest (first 12) | backlog v1 | backlog v2 | cost v1 | cost v2 | repair moves v1 | repair moves v2 | valid v1/v2 |
|---|---|---|---|---|---|---|---|---|
| 111 | bfe04acc975f | 0 | 0 | 692.1 | 654.8 | 0 | 0 | True/True |
| 112 | 12362a72d256 | 0 | 0 | 698.2 | 663.0 | 0 | 0 | True/True |
| 113 | 914cc6b9ce5b | 0 | 0 | 745.9 | 720.4 | 0 | 0 | True/True |
| 114 | b85752b0ae8b | 2,850 | 0 | 2,850,710.8 | 623.6 | 1 | 0 | True/True |
| 115 | 2f5e62aa431a | 0 | 0 | 695.6 | 695.6 | 0 | 0 | True/True |
| 116 | ab3fdcebf1b2 | 0 | 0 | 832.7 | 736.4 | 0 | 0 | True/True |
| 117 | bcb9f58ef9ae | 11,078 | 0 | 11,078,852.3 | 741.6 | 1 | 0 | True/True |
| 118 | 7993cac9becb | 34,018 | 0 | 34,018,744.6 | 728.2 | 3 | 0 | True/True |
| 119 | a843d0122bd5 | 0 | 0 | 694.6 | 652.8 | 0 | 0 | True/True |
| 120 | 3e242b0735cf | 0 | 0 | 671.9 | 639.0 | 0 | 0 | True/True |

n1 = 7, n2 = 9, seeds worse under v2 = 4. Verdict by the pre-stated criteria: **KILLED**.

Reading it (facts only): on these 10 new seeds, 3 seeds (114, 117, 118) show lateness under v1, each with 1 to 3 repair moves; v2 has 0 repair moves and 0 lateness on all 10 and a lower or equal proxy_cost on all 10. This differs from the earlier 5-case diagnostic on the pinned seeds (v2 cleared 1 of 5; 106, 109, 104 unchanged), so v2 is a material factor on these new seeds but did not fix every pinned case. Both facts stand; the mechanism (why v1's M makes the day mix infeasible with true changeovers) is not measured here. Only 10 synthetic S instances, one rep each; says nothing about M or L or real plants. No full-set v2 rerun was done.

