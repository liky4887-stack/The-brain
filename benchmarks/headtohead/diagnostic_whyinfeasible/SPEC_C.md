# Spec C (SPEC ONLY, NOT RUN) rev 2: why does the bucket stage accept a day mix the day stage proves INFEASIBLE?

Status: DIAGNOSTIC, written before any run, awaiting the owner's own explicit approval. No product code, default, weight or limit change. No merge. No 225-run rerun. Synthetic data only, no spend.
Revision 2 (after owner review): exact relaxation definitions, n per threshold, diagnosis-only statement. Rev 1 was commit 8f61518.

## What the result can and cannot be
Any outcome of Spec C is a DIAGNOSIS only. It does not authorize, and I will not propose as approved, any change to the bucket model, day model, defaults, weights or limits. A fix to the bucket model would be a separate decision needing the owner's own approval, its own spec and its own branch.

## Question
In Spec A (STAGE.md), 100% of moved units on the 4 valid S cases (106, 107, 109, 104) come from repair eviction after solve_day_exact returned INFEASIBLE ("the bucket level's day mix cannot be realized with true changeovers"). Why does build_bucket_mip / solve_buckets allocate a day mix that the day stage then proves infeasible?

## n and strength of evidence
- Valid cases: 4 (106, 107, 109, 104). Case 103 is excluded (formally void in Spec A, not tested).
- Unit of judgment: the REPAIRED DAY. n_days is read from kpis["repair_moves"] per case before any probe is run, and written to the output file first. If n_days is 4 (one per case), then 75% = 3 of 4 and 50% = 2 of 4. If n_days is larger, the thresholds are applied to that n and shown as fractions.
- A 3-of-4 result is WEAK evidence (one day flips the verdict; 4 synthetic cases from one generator). It is reported as "weak" next to the verdict, and never as general cause of the 225-run S losses.

## Hypotheses (all unverified; labelled)
- C1 changeover under-count: the bucket model charges changeover with a lower bound (_min_incoming_changeover, two_level.py line 123) smaller than the true sequence-dependent matrix cost, so the bucket fills a day to capacity and real changeovers overflow it.
- C2 not just changeover (C1 insufficient): the day stays INFEASIBLE even when capacity is enlarged by the full true changeover time.
- C3 chunking/lot granularity: chunk_lots splits bucket quantities into chunks of at most half a line-day (floor(0.5 * cap_min_of_smallest_eligible_line * rate)), and the chunk set cannot be placed on the day's lines although the continuous quantities fit.
- C4 BOM timing: BOM same-day timing rows in _build_day_model (link_bom=True with bom_timing) make the day infeasible; the bucket model has no such rows.
- C5 line eligibility mismatch between bucket model line set per SKU and the day stage's eligible lines.
- C6 no single cause.

## Exact definitions of the relaxation probes
All probes are run on a COPY of the day-model inputs inside this folder's wrapper script (diag_why.py). Product files are not edited. Baseline for every probe: the same chunks, day, cap_min, cap_min_by_line, state, fixed pins, weights and time limit that solve_window passed when the day came back INFEASIBLE (recorded in the capture). The baseline re-solve must return INFEASIBLE, else the day is VOID.
- R0 (baseline reproduction): no change. Must be INFEASIBLE.
- R1 "drop BOM timing": call _build_day_model with link_bom=False and bom_timing=None (removes only the start-time variables and FIFO precedence rows). Nothing else changes. Probe is skipped (reported "n/a, BOM timing was not active") if the original call already had link_bom False; then C4 is KILLED for that day.
- R2 "drop lot rules": replace the day's chunks by one lot per SKU with the full bucket quantity (sum of that SKU's chunks that day), instead of the half-line-day chunks. Quantities, SKUs, lines, capacity, changeover matrix unchanged. (No minimum-run rule exists in the code, so none is removed; I will state that in the output.)
- R3 "bucket's changeover bound": replace the true changeover matrix used in the day model by the same lower bound the bucket model charges (_min_incoming_changeover per SKU), all else unchanged.
- R4 "enlarge capacity": for each line in the day, cap_min_by_line[l] += true_changeover_minutes_on_l, where true_changeover_minutes_on_l is the sum of matrix changeover durations along the line's best-known order in the FEASIBLE repaired plan for that same line (from the final plan), or, if that line is empty in the repaired plan, the sum of the matrix durations along the order of the same chunks sorted by the repaired plan's global order. Numerically recorded per line and per day in the output (before and after capacity in minutes). No other change.
- Each probe is solved with the same per-day time limit as Spec A. Result recorded as FEASIBLE / INFEASIBLE / UNKNOWN. UNKNOWN is never counted as a flip.

## Slack decomposition (recorded per day, before the probes)
bucket_minutes_used (production minutes the bucket assigned), bucket_charged_changeover, true_changeover (matrix sum over the repaired plan's order), capacity_minutes, overflow = bucket_minutes_used + true_changeover - capacity_minutes. Also line set per SKU in the bucket vs the day stage.

## Pre-stated criteria (per repaired day, aggregated; n as above)
- C1 CONFIRMED if on >= 75% of days (3 of 4) overflow > 0 AND R3 flips INFEASIBLE to FEASIBLE AND bucket_charged_changeover < true_changeover. KILLED if bucket_charged >= true on >= 75% of days. Weak evidence flag if the verdict rests on 3 of 4.
- C2 CONFIRMED if on >= 50% of days (2 of 4) the day is still INFEASIBLE after R4 (and R4 result is not UNKNOWN). Weak evidence when exactly 2 of 4.
- C3 CONFIRMED if on >= 75% of days (3 of 4) R2 alone flips it and neither R1 nor R3 alone does. KILLED if R2 flips <= 25% of days (at most 1 of 4).
- C4 CONFIRMED if on >= 75% of days (3 of 4) R1 alone flips it. KILLED if <= 25% (at most 1 of 4).
- C5 CONFIRMED if on >= 75% of days (3 of 4) some SKU's bucket line set differs from the day stage's eligible set. KILLED if 0 of 4.
- C6 reported if no hypothesis reaches CONFIRMED; wording: "cause not established", with the per-day table.
- A result between thresholds is "not shown". Several hypotheses may be CONFIRMED together; shares reported, nothing merged. Any criterion added after seeing numbers is labelled post-hoc.

## Validity rules
- Each (case, repaired day) captured 2 times; the sku/day/qty grid, repair moves and status must be bit-identical, else the day is VOID and excluded (strict rule, as in Spec A; seq_pos wobble counts as a failure and is not ignored). n is reduced accordingly and stated, thresholds recomputed on the new n.
- Ledgers must conserve units; a day with dropped units is flagged not conserved.
- R0 must reproduce INFEASIBLE.
- Pins as Spec A: HARNESS_SHA ad5411fd1993cc488d229137a3f72141a5540ff0, BRAIN_LINKING_M=v1 (product default), same machine and per-day budget; environment stated in the file.
- No solver parameter, default, weight or limit change in product paths.

## Cost
4 cases x repaired days (expected 1-3 each) x (2 captures + R0 + R1..R4) day-model solves; about 40-90 solves under the Spec A per-day limit; roughly 20-60 minutes wall on this VM, one process at a time. No spend, no accounts.

## Deliverables
Branch feat/bench-diagnostic-stage, folder diagnostic_whyinfeasible/: WHY.md (per-day tables, verdicts per the criteria, n and weak-evidence flags), raw json, pushed SHA, CI from the real run page. Not-established stays "not established". No claim about the cause of S-class losses beyond these cases.

## Approval
Not run. Needs the owner's own explicit "موافق" for Spec C rev 2.
