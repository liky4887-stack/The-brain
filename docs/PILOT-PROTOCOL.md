# PILOT PROTOCOL: real-plant test of The-brain (DRAFT, written before any data; awaiting owner "موافق")

Status: protocol only. No company data is in this repository and none has been seen. Nothing here has been run. Numbers marked PROPOSED are the author's choice and the owner confirms or changes them BEFORE data arrives. After the owner approves, this file is committed and its commit SHA is recorded; later edits are marked POST-HOC.

## 1. Question
Does The-brain produce plans for a real plant that, scored by the same independent validator and the same changeover matrix, have lower changeover time than the plant's own plans, without more lateness? This is the only test that can prove or kill the synthetic back-test's 26.6% changeover claim, which today is unproven on real changeover data.

## 2. What the plant must provide (data gate, checked first)
- Orders: item, quantity, due date, and the date each order became known (so each replay only uses what was known at planning time).
- Items: production rate per line, which lines may run each item, opening stock if any.
- Changeover: the sequence-dependent setup time between item states, from the plant (matrix or rule), not estimated by us.
- Line calendar and capacity per day.
- The plan the plant actually used for each period (its own schedule or the executed sequence), with lot quantities, days and order.
- Confirm in writing who owns the data, that it may be used for this test, and where it may be stored. Data stays local to the machine that runs the test.
GATE D: if any item above is missing or only partly given, the pilot does not start. Report which item is missing. No field is invented or filled by a default.

## 3. Design
Retrospective replay, paired by period:
1. Choose planning periods before looking at any result: all periods in the supplied history that pass the data gate, at least 8 (PROPOSED). If fewer than 8, the verdict is INCONCLUSIVE, whatever the numbers.
2. For each period, run The-brain at its code defaults (no tuning on this data) with only the information known at the period start. The default config, code SHA and time limits are recorded in the results file.
3. Score BOTH plans (plant baseline and The-brain) with the same independent validator and the same plant changeover matrix. Baseline scores are written to a file and its SHA-256 recorded before The-brain runs on that data.
4. The plant's logged changeover times (if any) are reported next to the matrix-based scores as a cross-check, not used for the verdict.
5. If the plant agrees to it later, a shadow phase (The-brain plans in parallel while the planner keeps working, forward in time) is a SEPARATE protocol, not part of this one.

## 4. Metrics (all computed by the validator, same rules for both plans)
- M1 changeover minutes per period (sum over line-days of the matrix time between consecutive lots).
- M2 late units and late unit-days per period (the validator's stock walk, day granularity, due day = the day that ends at the due time).
- M3 on-time-in-full share by order (order on time if the cumulative output of its item by its due day covers cumulative demand through that order; first-due-first).
- M4 validity: number of validator violations per plan.
- M5 reported only: total lots, setups count, wall time, solver status.

## 5. Criteria (PROPOSED, fixed before data)
Paired per period, difference = baseline minus The-brain.
- P1. Median relative reduction in M1 is at least 10%, and the lower end of the 95% bootstrap interval (10,000 resamples, fixed seed 20261204) is above 0.
- P2. In total over the periods, M2 late units for The-brain are not above the baseline's, and The-brain is worse than the baseline in at most 2 of 8 periods (scaled up if more than 8 periods: at most 25% of periods), by more than 1% of that period's demand.
- P3. In total, M3 for The-brain is not below the baseline's.
- P4. Every The-brain plan has zero validator violations.
CONFIRM = P1 and P2 and P3 and P4 and at least 8 periods.
KILL = P4 fails in any period, or the P1 interval's lower end is at or below 0, or total late units are higher than the baseline's.
INCONCLUSIVE = anything else, including fewer than 8 periods. Never relabelled.

## 6. The 26.6% claim
It came from a synthetic back-test. After the pilot, the measured median reduction and its interval replace it everywhere. The 26.6% figure is described as supported only if 26.6% lies inside the pilot's 95% interval; otherwise it is withdrawn from any outside material. A pilot on one plant supports a statement about that plant only.

## 7. Limits stated up front
- One plant, anonymised or not, is one sample of one process; the result does not transfer to other plants or products.
- The replay uses a matrix-based changeover score; if the plant's logged changeovers disagree with its matrix, that disagreement is reported and can change the interpretation.
- The plant's plan may have been constrained by things the data does not contain (maintenance, operator limits, rush orders). Such periods are listed, not dropped silently; dropping any period after seeing a result is POST-HOC and stated.
- Connectors are not used: data comes in as files through the existing CSV/JSON import.

## 8. Outputs
Results folder on a feature branch (or kept private if the plant requires it): protocol commit SHA, code SHA, per-period table for both plans, intervals, validator logs, the verdict, and a one-page report with measured vs hypothesis labelled.

## 9. Approval needed
Owner's typed "موافق" for this protocol, including the PROPOSED numbers (10%, 8 periods, 2 of 8, 95%). No data is requested or used before then.
