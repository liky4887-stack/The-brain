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
- LATENESS (primary): the validator's per-SKU daily stock walk, quoted verbatim from the pinned code (packages/brain-core/brain_core/rolling/two_level.py, lines 1516-1545, at product SHA 261a7354057d62318d8959057d8998ef1086aeab):

      def _daily_walk(factory: Factory, horizon_start: datetime, days: int,
                      assignments: list[LotAssignment], inv0: dict | None = None,
                      day0: int = 0) -> dict:
          """Per-SKU day-by-day stock/backlog from returned assignments."""
          inv0 = inv0 or {}
          dem: dict[str, list[float]] = {}
          for d in factory.demands:
              day = due_day(d.due, horizon_start)
              if 0 <= day < days:
                  dem.setdefault(d.item, [0.0] * days)[day] += d.quantity
          prod: dict[str, list[float]] = {}
          for a in assignments:
              day = a.day - day0
              if 0 <= day < days:
                  prod.setdefault(a.sku, [0.0] * days)[day] += a.qty
          backlog_days = 0.0
          early_days = 0.0
          end_backlog = 0.0
          for s in sorted(set(dem) | set(prod)):
              stock = inv0.get(s, 0.0)
              for t in range(days):
                  stock += prod.get(s, [0.0] * days)[t]
                  stock -= dem.get(s, [0.0] * days)[t]
                  if stock < 0:
                      backlog_days += -stock
                  else:
                      early_days += stock
              end_backlog += max(0.0, -stock)
          return {"backlog_unit_days": backlog_days, "early_unit_days": early_days,
                  "backlog_units_end": end_backlog}

  In words (the quote above is the definition; these words only paraphrase it): stock per SKU starts at opening stock, each day adds that day's production and subtracts that day's demand, and any below-zero end-of-day stock counts as backlog. Measures: `backlog_unit_days` (primary) and `backlog_units_end`.
- STATED PLAINLY: the validator defines no per-order and no per-lot lateness; what exists is the per-SKU stock walk quoted above. This spec deliberately does NOT use "late orders" or "late lots" as a metric. The unit question that stopped v3 cannot recur: the unit here is the validator's backlog unit-days, quoted and pinned now.
- COST: `proxy_cost` at the repo's default weights (setups x 50 + backlog unit-days x 1000 + early unit-days x 0.001), reported with its components (setups, changeover_minutes, early_unit_days) so the tradeoff is visible, since proxy_cost itself contains the lateness term.
- OUTPUT: total produced units (sum of lot quantities) and validator `production_minutes` per plan.
- Guard only: wall time per run.

## 4. Instances (fresh, verified unused)
Seed audit 2026-12-04, read-only, across every remote branch: the class generator (gen_instances.py, families DAIRY+BAKERY) has been run for class S seeds 101-110, 111-120, 121-130, 131-190; class M seeds 201-210; class L seeds 301-305. Chosen fresh ranges, none used anywhere:
- Class S: seeds 191-250 (60), params as gen_instances.py: 2 lines, 12 SKUs, 6 days, utilisation 0.5, 4 raw materials.
- Class M: seeds 211-240 (30): 4 lines, 30 SKUs, 7 days, utilisation 0.65, 8 raw materials.
- Class L: seeds 306-315 (10): 6 lines, 60 SKUs, 7 days, utilisation 0.8, 12 raw materials.
Instance digests (gen_instances.py digest) are written to the results file and its SHA-256 recorded BEFORE any solve. Harness: benchmarks/headtohead on the unmerged branch feat/bench-results, pinned at 4d967a6758a411b8ca8a087c13c801b2b5f7d693; if the branch later moves, this SHA is what the result depends on. Product code pinned NOW at main 261a7354057d62318d8959057d8998ef1086aeab (the validator quote in section 3 is from this SHA). Instance digests are frozen before ANY run of the solver on these seeds; unlike v3, there is no smoke run before the freeze - the first process that touches a seed is the digest writer. Environment must match env.json (highspy 1.9.0, ortools 9.12.4544, scipy 1.15.3, numpy 2.2.6, Python 3.10.12, 2 CPU, 1982 MB) or the run aborts.

## 5. Budgets and arms
Per benchmarks/headtohead/PROTOCOL.md: class S 30 s per run (bucket 24 s / sequencing 6 s), class M 120 s (96/24), class L 300 s (240/60). One run per seed per arm, each in a fresh process. Arm order interleaved per seed (A then B) so drift hits both alike.

## 6. Gates (checked before any verdict)
- G1 determinism: re-run arm A on (a) every seed late under A and (b) every seed where the arms differ in validity. The re-run lots must be identical to the first run. Any difference: STOP, report, no verdict.
- G2 validity: a run with validator findings is INVALID and recorded raw. Numeric limits per class, per arm: at most 2 of 60 invalid on S, 1 of 30 on M, 1 of 10 on L; above that: STOP, report, the comparison is not trustworthy. Termination status is recorded verbatim per run, and an out-of-memory kill is recorded as OOM, separately from a time-limit exit; OOM counts toward the invalid limits and is named in the report (class L has OOM history on this machine).
- G3 headroom (class S benefit question only): at least 8 of the 60 S seeds must have backlog_unit_days > 0 under A. If fewer: the benefit side is untestable; report the cost side for all classes, mark benefit "no headroom", no CONFIRM-CHANGE.

## 7. Decision criteria (fixed here, before any run)
Thresholds below are proposed by the spec's author and pinned now. DISCLOSURE: the choice of backlog_unit_days as the metric and the 50% figure in BEN1 were made AFTER seeing the v3 backlog numbers (287,641.5 down to 30,410.2 unit-days under 0.25, about an 89% drop). The v3 numbers are post-hoc and were judged in a unit that was not the pinned one; they influenced the choice of metric and threshold here, and that influence is recorded openly. The seeds below are fresh, so no seed result was seen before these criteria were fixed.
Benefit, on class S:
- BEN1: the SUM of backlog_unit_days over the S seeds late under A (not a per-seed median): the total under B must be less than 50% of the total under A.
- BEN2 (no harm, all classes): any seed of any class that was on time under A (backlog_unit_days = 0) and is late under B (backlog_unit_days > 0) is counted as harmed, per class. Limits: at most 2 harmed seeds on S, at most 1 on M, at most 1 on L.
Cost, on every class (S, M, L separately; no pooling across classes):
- COST1: median per-seed proxy_cost ratio B/A <= 1.05. Seeds where both arms have proxy_cost 0 are excluded from the median; a seed where A is 0 and B is not counts as B worse.
- COST2: median per-seed produced-units ratio B/A >= 0.98.
- COST3: B worse than A on proxy_cost (relative difference > 1e-4) on at most: S 20 of 60 seeds, M 10 of 30, L 3 of 10 (whole numbers; one third of 10 rounds down to 3).
- COST4 (cost WITHOUT the lateness term, so a lateness improvement cannot mask a real cost rise): proxy_cost has a lateness component by construction - at the pinned SHA 261a735, two_level.py lines 44-46 pin SETUP_W = 50.0, LATE_W = 1000.0, EARLY_W = 0.001, and lines 1749-1750 compute proxy_cost = SETUP_W x setups + LATE_W x backlog_unit_days + EARLY_W x early_unit_days. COST4 uses the same formula minus the lateness term, i.e. cost_nolate = 50 x setups + 0.001 x early_unit_days, judged by the SAME limits as COST1 and COST3: median per-seed ratio B/A <= 1.05 per class, and B worse than A on at most 20 (S) / 10 (M) / 3 (L) seeds. Seeds where both arms have cost_nolate 0 are excluded from the median; A = 0 and B > 0 counts as B worse.
Guard, reported not deciding: median wall-time ratio B/A per class; flagged if above 1.5.
Verdict:
- CONFIRM-CHANGE = G1-G3 pass AND BEN1 AND BEN2 (all classes) AND COST1-COST4 on all three classes. It means only: the evidence supports asking the owner to change the default to 0.25. The default change itself is a separate owner decision and a separate change. Nothing here changes the default.
- KILL = any gate fails, or harm reaches 5 or more on-time seeds on S or 3 or more on M or L, or any of COST1-COST4 fails on any class.
- WRITTEN RULE for the mixed case: if the benefit side passes (BEN1 and BEN2) but the cost side fails (any of COST1-COST3 on any class), the verdict is KILL "rejected by cost": the lateness improvement and the cost numbers are both reported in full, and the default stays 0.15. An improvement that costs more than the limits above is not a success, and the cost numbers are not negotiable after the run.
- Anything else = INCONCLUSIVE, reported as such.
- Changing any rule in this section after a run is marked POST-HOC with the reason.

## 8. What a result can and cannot say
CONFIRM-CHANGE speaks only about these synthetic classes, budgets and machine. It does not cover real data, other families, or other allowance values (0.20, 0.30 are untested). A KILL leaves the 0.15 default standing with the question closed for 0.25.

## 9. Resources and outputs
Estimated wall (upper bounds, solves can stop early): S about 4 min, M up to 2 h, L up to 100 min; interleaving keeps drift symmetric. Free machine, no spend. Outputs: per-seed raw lots JSON, validator output and digests, plus one numbers-only summary on the monolith-results branch. No merge of anything; the spec itself is delivered on this docs branch only.

## 10. Approval needed
The owner's typed "موافق" for this spec, including the thresholds in section 7. Until then nothing runs, not even a digest generation on these seeds.
