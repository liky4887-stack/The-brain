# W1-FOLLOW-UP-1 - DRAFT SPEC, NOT APPROVED, NOTHING RUNS

Status (owner instruction 3:03 AM 2026-12-07, stated explicitly): this is a follow-up on the SAME data the method was already rejected on (W1, Wangsa Gelato Original). The original W1 forecast verdict KILL stays in force whatever the follow-up result is. Criteria below are fixed before any run so they cannot become a post-result tweak. Prepared 2026-12-07 03:03 EET; runs only after the owner's explicit approval in his own words.

## Question

Is the W1 forecast loss explained by the February demand collapse (drift between train and test), or does the engine also lose on the stable series?

## Design (frozen if approved)

- Same W1 data, same prep, same 119 series, same engine, same baselines as the frozen RD-SLICE-1 run (nothing re-tuned; the original comparison is NOT re-run with changed settings).
- Split the 119 series at the median drift ratio r = test mean / train mean. Stable half = r >= median; collapsed half = r < median.
- Measure per half: median MASE engine vs baseline; and each half's share of total excess error, where excess error per series = engine MAE - baseline MAE.
- Drift diagnostics as before, per half.

## Criteria (fixed before any run)

- CONFIRM "drift explains the loss": engine median MASE <= baseline on the stable half AND the collapsed half holds >= 70% of total excess error.
- KILL "engine genuinely weaker": engine median MASE > baseline on the stable half.
- Else UNDECIDED.

## Rules

Same as RD-SLICE-1: 3 repeats in CI (same SHA), bit-identical repeats, data never committed, verdict first then numbers, prep log, run URLs cited, and the report ends with "Not tested".

## Not tested

Everything outside the question above; in particular this follow-up cannot revise, soften, or replace the original W1 KILL.
