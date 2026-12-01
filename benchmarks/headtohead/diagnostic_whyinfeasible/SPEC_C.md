# Spec C (SPEC ONLY, NOT RUN): why does the bucket stage accept a day mix the day stage proves INFEASIBLE?

Status: DIAGNOSTIC, written before any run, awaiting explicit owner approval. No product code, default, weight or limit change. No merge. No 225-run rerun. Synthetic data only, no spend.

## Question
In Spec A (STAGE.md), 100% of moved units on the 4 valid S cases (106, 107, 109, 104) come from repair eviction after the day stage returned INFEASIBLE ("the bucket level's day mix cannot be realized with true changeovers", two_level.py solve_day_exact ~line 1276). Why does build_bucket_mip / solve_buckets allocate a day mix that solve_day_exact then proves infeasible?

## Hypotheses (all unverified; labelled)
- C1 (changeover under-count): the bucket model charges per-day changeover time with a relaxed/aggregated estimate (e.g. _min_incoming_changeover, a lower bound per SKU) that is smaller than the true sequence-dependent matrix cost, so a day is filled to capacity with the bound and overflows with real changeovers.
- C2 (capacity margin interaction): the 15% changeover allowance and margin 0 ablation did not help (margin hypothesis KILLED earlier), so C2 states: the infeasibility persists even if the bucket day capacity is reduced by the full true changeover time of the chosen day mix. If so, C1 is not sufficient.
- C3 (chunking/lot granularity): chunk_lots splits bucket quantities into lots whose count x minimum run length / lot size rules cannot fit the day, although the continuous bucket quantity fits (integrality/lot-size gap).
- C4 (BOM/material timing): _build_day_model has BOM consumption/timing constraints that the bucket model relaxes, so the day is infeasible only because of material availability inside the day.
- C5 (line eligibility / identical-line grouping): the bucket model lets a SKU use a line set the day model restricts after _identical_line_groups, or vice versa.
- C6 (case-specific): no single cause; each case differs.

## Method (on the same 4 valid cases 106, 107, 109, 104; case 103 excluded as formally void in Spec A, listed as not tested)
For each case and each repaired day D (read from kpis["repair_moves"] and the INFEASIBLE message), capture, read-only through a wrapper script in this folder, without editing product files:
1. Bucket-stage day D: per line, assigned SKU quantities, bucket production minutes and the bucket's changeover minutes charged.
2. Day-stage input for D: chunks, per-line sequence capacity, true changeover minutes of the best sequence found, BOM constraints active.
3. Slack decomposition per day: bucket_minutes_used, true_changeover_minutes (matrix sum over any feasible/relaxed order), capacity_minutes, overflow = used + true_changeover - capacity.
4. Relaxation probes on the day model only (in the diagnostic wrapper, copy of the model inputs, product code untouched): R1 drop BOM timing; R2 drop lot-size/min-run; R3 replace the changeover matrix by the bucket's bound; R4 enlarge day capacity by overflow. Record which single relaxation turns INFEASIBLE into FEASIBLE.

## Pre-stated criteria (per hypothesis, evaluated per repaired day, then aggregated over days across the 4 cases)
- C1 CONFIRMED if on >= 75% of repaired days overflow > 0 AND R3 makes the day feasible AND the bucket-charged changeover < true changeover on that day. KILLED if bucket-charged >= true changeover on >= 75% of days.
- C2 CONFIRMED (i.e. C1 not sufficient) if on >= 50% of repaired days the day stays INFEASIBLE after R4 sized to the full true changeover time.
- C3 CONFIRMED if on >= 75% of days R2 alone flips INFEASIBLE to FEASIBLE and R1, R3 alone do not. KILLED if R2 flips <= 25%.
- C4 CONFIRMED if on >= 75% of days R1 alone flips it; KILLED if <= 25%.
- C5 CONFIRMED if on >= 75% of days the bucket line set for some SKU differs from the day-stage allowed line set; KILLED if 0%.
- C6 stated if no hypothesis reaches the CONFIRMED threshold, and the days split across different single-relaxation flips; reported as "cause not established, per-case ledger attached".
- Several hypotheses may be CONFIRMED together; report the shares per day, no merging.
- Any criterion added after seeing numbers is labelled post-hoc.

## Validity rules
- Each (case, repaired day) captured 2 times; the grid (sku/day/qty, repair moves, status) must be bit-identical between the two captures, otherwise that day is VOID (the seq_pos wobble seen in case 103 is a validity failure by the Spec A rule, not ignored). Ledgers must conserve units; a day with a dropped-unit ledger is reported as not conserved.
- Relaxation probes are run on copies of the day-model inputs; the original solve status in the repro must match the logged INFEASIBLE before a probe counts.
- Pin per Spec A: HARNESS_SHA ad5411fd..., BRAIN_LINKING_M=v1 (product default), same machine and budget as Spec A, state the environment in the output file.
- No solver parameter, default, weight or limit change in product paths; probes alter only diagnostic copies.

## Cost
Est. 4 cases x ~1-3 repaired days x (2 captures + 4 probes) day-model solves, each under the same per-day time limit as Spec A: about 40-90 solves, roughly 20-60 minutes wall time on this VM, one process at a time. No spend, no accounts.

## Deliverables
Branch feat/bench-diagnostic-stage (folder diagnostic_whyinfeasible/): WHY.md with per-day ledger tables, hypothesis verdicts per the criteria above, raw json, pushed SHA, CI from the real run page. Wording will say "not established" for anything that does not meet its criterion, and will not claim the cause of S-class losses beyond the 4 cases.

## Approval
Not run. Needs the owner's explicit approval (a plain "موافق") for Spec C.
