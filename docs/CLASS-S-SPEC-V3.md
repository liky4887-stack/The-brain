# SPEC v3: small-instance (class S) lateness, with a pre-run headroom gate (NOT RUN, awaiting owner "موافق")

Status: spec only. Nothing here has been executed. No default changes, no merge, no code change.
Replaces the killed bucket-changeover "state" idea (docs/BUCKET-MODEL-SPEC.md, A/B result KILL). Nothing in that branch is reused.

## LIMITS (read first)
This experiment measures LATENESS on class S only. The 30/30 class S losses were on `proxy_cost`; even a CONFIRM here does not resolve them. It also says nothing about M or L classes or a real plant. Details in section 6.

## 1. What is known (measured, from the repo, not re-run for this document)
- MEASURED: on class S (seeds 101-110, 30 pairs) the default lost 30/30 pairs on `proxy_cost` to each of B1, B1s, B2 (benchmarks/headtohead/REPORT.md on main). Note from that report: system A reserves a 15% changeover allowance that the baselines do not, which favours the baselines.
- MEASURED (diagnostic, benchmarks/headtohead/diagnostic/DIAGNOSTIC.md, branch feat/bench-diagnostic-backlog): on seeds 106, 107, 109 the bucket stage plans 0 lateness; the lateness appears after it, when 2 to 4 (SKU, day) cells move to a later day (H2 confirmed). H1 (definition mismatch) killed. H3 (time limit) killed. H6 (linking v2) killed as the cause. Capacity cause (H4) NOT shown.
- MEASURED: the previous A/B on fresh seeds 121-130 found no lateness in the baseline, so the test had no power (reported as no headroom).
- HYPOTHESIS (cause NOT established): a flat 15% reserve is too small on some small mixes, so a day's exact model is infeasible and the repair loop moves lots later. The 30/30 `proxy_cost` losses may have other causes; this spec does not claim to fix them.

## 2. Change under test (no code change)
One existing parameter, `chg_allowance` (two_level.py, default `DEFAULT_CHG_ALLOWANCE = 0.15`), passed explicitly. Arm A = 0.15 (current default). Arm B = 0.25. Same code, same time limits, same machine, linking v1 (code default), paired per seed. No default changes. B is labelled DIAGNOSTIC in every output.

### 2a. How 0.25 was chosen (POST-HOC disclosure)
- It was chosen by the spec's author (the Instinct agent) on 2026-12-04, AFTER earlier results had been seen, so it is POST-HOC, not an independent pre-registered value. Evidence seen: the Spec C measurement (missing capacity 30 to 300 min on 1440-min lines, about 2% to 21% of a line-day; BUCKET-MODEL-SPEC.md), the killed margin-0 ablation (less reserve did not help), and earlier runs at allowance 0.3 on other data (rolling_v3 benchmarks, and the real-derived tablets runs where end backlog depended strongly on the allowance, REAL-DATA-DISCOVERY.md on feat/tablets-real-data).
- Reasoning: 0.15 to 0.25 adds 10 points, which is 144 min on a 1440-min line-day, about the middle of the measured 30 to 300 min range. This is a judgement, not a derivation.
- Not done: 0.25 has not been run on any class S seed, and no other value (0.20, 0.30) is tested here, so a different result at another value is possible. Seeds 131 to 190 were not seen before this spec.
- The criteria in section 5 did not change after the owner's 2026-12-04 22:08 review. P3 reads "B is late on at most 2 of the A-on-time seeds" with KILL at 5; the file already said this when checked.

## 3. Instances
Class S parameters exactly as benchmarks/headtohead/gen_instances.py on feat/bench-results (2 lines, 12 SKUs, 6 days, utilisation 0.5, 4 raw materials, families DAIRY/BAKERY). Seeds 131 to 190 (60 seeds), never used: a search of `benchmarks/headtohead` on every remote branch (done 2026-12-04, read only) found no seed 131 to 199. Instance digests are written before any solve.

## 4. Stages and the PRE-RUN GATE
Stage 0 (baseline only, arm A, 60 seeds): run A once on each seed. Record per seed: lots late, backlog units, backlog unit-days, status. Write the result file and its SHA-256 before anything else runs.
- GATE G1 (determinism): re-run A on every seed that was late. The lots must be identical. If any differ, the late set is not a stable property of the instance: STOP, report, do not run B.
- GATE G2 (headroom): at least 8 of the 60 seeds must be late under A (backlog unit-days > 0). If fewer, STOP: report "no headroom on fresh class S seeds", never relabel as confirm or kill, and B is never run. (Reason: the 121-130 test had zero late baseline seeds.)
Stage 1 (only if G1 and G2 pass): run B on all 60 seeds. The gate set = the seeds late under A, frozen by the Stage 0 file SHA before Stage 1 starts.

## 5. Criteria (fixed here, before any run)
On the gate set (n >= 8 seeds late under A):
- P1. Total late lots under B < total under A.
- P2. B has fewer late lots than A on at least half of the gate seeds, and is worse than A on at most 1 gate seed.
On the other seeds (on time under A):
- P3 (no harm). B is late on at most 2 of them.
Guard, reported not deciding: P4 `proxy_cost` median ratio B/A over all 60 seeds; S1 median wall time B/A (flag if above 1.5).
CONFIRM = P1 and P2 and P3. KILL = P1 fails, or B worse than A on 3 or more gate seeds, or B late on 5 or more on-time seeds. Anything else = INCONCLUSIVE, reported as such. Changing any rule after a run is marked POST-HOC with the reason.

## 6. What a result can and cannot say
- CONFIRM only means: raising the allowance to 0.25 reduces lateness on class S seeds that are late at 0.15. It says nothing about M or L (where the default won most pairs; a higher allowance may cost there), nothing about the 30/30 `proxy_cost` losses, and nothing about a real plant. A default change would need a separate M and L run and the owner's decision.
- KILL or INCONCLUSIVE: the class S lateness cause stays open; the next step would be a new spec on the repair loop, not another allowance value.

## 7. Resources
Arm A on S-101 took 0.5 s in the earlier benchmark (one row read, not an average); 60 seeds x 2 arms plus reruns is minutes on the 2 CPU, 2 GB machine. Free GitHub only. Results go to a feature branch with the raw per-seed table and the Stage 0 SHA.

## 8. Approval needed
The owner's typed "موافق" for this spec (including the numbers in sections 4 and 5). Until then nothing runs, not even Stage 0.
