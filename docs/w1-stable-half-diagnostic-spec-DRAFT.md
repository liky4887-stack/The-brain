# D-W1-1 DRAFT SPEC - why the engine loses on the W1 stable half - NOT APPROVED, NOTHING RUNS

Owner context 2026-12-07: W1 is closed at KILL (12:38 PM) and stays closed. This is a mechanism diagnostic only: it cannot reopen, revise, or soften the W1 KILL, and it yields no engine-quality verdict. Spec design and criteria chosen by us per the owner's 12:42 delegation; runs only after his explicit approval in his own words. Criteria fixed before any run.

## Question

On the 59 stable-half series fixed by W1-FOLLOW-UP-1 (engine median MASE 0.8245 vs baseline 0.6959), is the loss caused by the per-origin model selection (the zoo selector picking a member worse than the best fixed member), or is every engine configuration worse than the weekday-mean baseline on these series?

## Design (frozen if approved)

- Same W1 data, same prep, same 59 series (sort by drift ratio d = train mean / test mean descending, product id ascending, ranks 61-119 - identical to the approved follow-up, no re-split).
- Per series, rolling one-step-ahead over the 28 test days with each of: (a) the engine selector exactly as run, (b) always Holt-Winters (fixed additive, tuned grid), (c) always seasonal-naive, (d) always seasonal-naive-with-drift. These are the zoo members; no new models, no tuning changes. Record the selector's chosen member per origin.
- Excess per series: e = max(0, MASE_selector - MASE_baseline), same definition as the approved follow-up. Baseline unchanged (mean of same weekday over last 4 weeks of train, held fixed).

## Criteria (fixed before any run)

- CONFIRM "selection explains the loss": the share of stable-half excess error carried by series where at least one fixed zoo member beats the selector (fixed member MASE < selector MASE) is >= 70% of the stable-half total excess, AND on those series the selector chose a non-best member on >= 50% of origins.
- KILL "not the selection - the engine family itself loses": on series carrying >= 70% of the stable-half excess, EVERY zoo member's MASE is above the baseline's.
- Else UNDECIDED.
- Guard: if stable-half total excess is 0 the diagnostic is vacuous - report UNDECIDED with that note.

## Rules

3 repeats in CI, same SHA, bit-identical repeats, data never committed, run URLs cited, verdict (mechanism) first, then numbers, report ends with "Not tested". Any deviation found during implementation is disclosed as a dated amendment BEFORE the run.

## Not tested

Any engine change, any re-verdict on W1 (closed at KILL), any tuning; this diagnoses mechanism only.
