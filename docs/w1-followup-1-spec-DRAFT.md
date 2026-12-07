# W1-FOLLOW-UP-1 - DRAFT SPEC, NOT APPROVED, NOTHING RUNS

Status (owner instruction 3:03 AM 2026-12-07, stated explicitly): this is a follow-up on the SAME data the method was already rejected on (W1, Wangsa Gelato Original). The original W1 forecast verdict KILL stays in force whatever the follow-up result is. Criteria below are fixed before any run so they cannot become a post-result tweak. Prepared 2026-12-07 03:03 EET; runs only after the owner's explicit approval in his own words.

## Question

Is the W1 forecast loss explained by the February demand collapse (drift between train and test), or does the engine also lose on the stable series?

## Design (frozen if approved)

- Same W1 data, same prep, same 119 series, same engine, same baselines as the frozen RD-SLICE-1 run (nothing re-tuned; the original comparison is NOT re-run with changed settings). Zero-scale exclusions: 0 in W1, so MASE is defined on all 119 series.
- Drift ratio per series: d = train mean / test mean (both over the frozen train/test windows). Higher d = stronger collapse.
- Half assignment, deterministic and fixed in advance: sort the 119 series by (d descending, product id ascending lexicographic). Ranks 1-60 = COLLAPSED half, ranks 61-119 = STABLE half. A series exactly at the median d is placed by the product-id tie-break in that same ordering; no other tie handling exists.
- Per half: median MASE engine vs baseline, plus the excess share below. Drift diagnostics as before, per half.

## Criteria (fixed before any run)

- Excess error, numeric definition: per series e = max(0, MASE_engine - MASE_baseline). Total excess E = the SUM (not the mean) of e over all 119 series. Collapsed-half excess E_c = the SUM of e over the 60 collapsed-half series. Share = E_c / E. If E = 0 the share is undefined and the verdict is UNDECIDED with that note (engine nowhere worse).
- CONFIRM "drift explains the loss": engine median MASE <= baseline median MASE on the STABLE half AND share >= 0.70.
- KILL "engine genuinely weaker": engine median MASE > baseline median MASE on the STABLE half.
- Else UNDECIDED.
- Stated explicitly (owner instruction 3:04 AM 2026-12-07): the result EXPLAINS the original W1 forecast KILL, it never cancels it - the KILL stays in force even if this follow-up CONFIRMs on the stable half.

## Rules

Same as RD-SLICE-1: 3 repeats in CI (same SHA), bit-identical repeats, data never committed, verdict first then numbers, prep log, run URLs cited, and the report ends with "Not tested".

## Not tested

Everything outside the question above; in particular this follow-up cannot revise, soften, or replace the original W1 KILL.
