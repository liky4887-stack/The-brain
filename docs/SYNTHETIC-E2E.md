# SYNTHETIC end-to-end pipeline test ("Fiktiva Foods")

**FULLY SYNTHETIC.** The company, its lines, SKUs, rates, recipes, orders and every number below were invented by hand
for this test (benchmarks/synthetic_company_e2e.py). It is not real data, not a real plant and not a real product range.
Nothing here is a claim about performance on real factories. It tests that the pipeline stages work together and records
what each stage did, failures included. Requested by the owner 2026-11-30 4:54 PM.

Run 46444731922, SHA dc8cd28, workflow synth-e2e (free GitHub runner, runnervm3lb7s family, one job per 4-vCPU runner, 1 job each).
Engine: linking M v2, default weights, default changeover allowance 0.15, bucket limit 60 s, sequence limit 10 s, no solver change.
[NOTE 2026-12-04: linking M v2 was pinned on purpose in this run, not the code default (the code default is v1, two_level.py line 203): `BRAIN_LINKING_M: v2` in .github/workflows/synth-e2e.yml line 32 at SHA dc8cd28 (`git show dc8cd28:.github/workflows/synth-e2e.yml`); the script also records `linking_m` in its output JSON.]
Company: 1 plant, 4 lines (L1, L2 beverage; L3 sauce; L4 snack), 10 SKUs, 8 raw materials, 22 order lines over 14 days, a 24x7 calendar,
1440 minutes per line-day, a setup matrix (20 min same family, 60 min cross family, 120 min allergen state). Written as 11 CSV files by the
test script itself, not by the repo's generator. Four scenarios, each a different class (not compared across classes except where stated):
snack demand x1.0 ("as written") or x0.8, and rolling window 7/7 days (2 windows) or a single 14-day window.

## Stage results (all four scenarios)
| stage | result |
|---|---|
| S0 write company as CSV | OK, 11 files, directory checksum recorded. Work before changeovers: 56,600 min (x1.0) and 52,600 min (x0.8) of 80,640 line-minutes = 70.2% and 65.2% |
| S1 ingest | OK in all 4: 150 rows read, 150 kept, score 100, no findings |
| S2 ingest fault test (3 faults planted in a copy: unknown SKU, bad date, negative quantity) | OK in all 4: 3 findings, score 85, the 3 bad rows dropped (22 of 22 clean rows kept), data-error report attributes all 3 to a CSV row (codes unknown-item, bad-date, invalid-row; 0 unattributed) |
| S3 independent data check | OK: demand work minutes recomputed from the loaded factory equal the CSV side (56,600) |
| S4 manifest | OK: hash and stamped row |
| S5 rolling plan | OK in all 4: every window bucket MIP Optimal, gap 0, sequence status ok, engine problems empty |
| S6 validation | OK: engine validator on window 0 clean; a second checker that reads only the CSV files found 0 over-capacity line-days in all 4 and its unproduced-unit total equals the engine's backlog at the end in all 4 (agreement) |
| S7 cockpit payload (re-run on the FULL rolling result, run 46454405843, SHA e68d748) | OK. Late SKUs in the full result match the CSV-only checker's late SKUs in all 4. Window 0 alone under-reports: x1.0 7/7 shows 1 late SKU against 7 in the full result; x0.8 7/7 shows 0 against 5. (14-day runs: 3, 3 and 0, same as the checker) |
| S8 explain and copilot (re-run on the FULL rolling result) | PARTLY WRONG, a known limit. The copilot reads the whole rolling result and refuses lateness questions when given one window that does not cover all demand dates (this part works). But explain_late, which the copilot's lateness answers use, tests each order alone against the SKU's total production, so a SKU with several orders can look on time. MEASURED against the CSV-only checker, explain_late finds fewer late lines than the checker: x1.0 7/7 2 lines and 27,120 units against 9 and 254,800; x0.8 7/7 1 and 17,600 against 5 and 81,960; x1.0 14-day 1 and 9,520 against 5 and 170,200; x0.8 14-day 0 and 0 against 0 and 0 (equal). The copilot still says "COLA-330 is not late in this plan" in the x1.0 7/7 run although the checker has COLA-330 52,800 units short at its day-9 due date. Do not rely on the copilot's lateness answers for a SKU with several orders |
| S9 reschedule (re-run on the FULL 14-day rolling result) | OK in all 4: machine-down L1 days 2-4 and the PESTO rush order both return with no problems. The earlier 7-day-window rush failure ("could not be produced inside the horizon") came from running on a 7-day base plan, not from the order |
| S10 serving queue | OK for a repo-generated spec (job done, no problems). NOT able to take this company: the worker accepts only a generator spec (13 keys), no CSV or factory input |

## Plan quality (measured; independent checker reads the CSVs only)
| scenario | window | work/capacity | unproduced units at end | order lines short at their due day (cumulative) | backlog unit-days |
|---|---|---|---|---|---|
| x1.0 | 7/7 | 70.2% | 85,920 | 9 lines, 254,800 units | 292,320 |
| x1.0 | 14 | 70.2% | 85,920 | 5 lines, 170,200 units | 190,120 |
| x0.8 | 7/7 | 65.2% | 14,960 | 5 lines, 81,960 units | 117,160 |
| x0.8 | 14 | 65.2% | 0 | 0 | 0 |

## What the numbers show
1. **The pipeline runs end to end with no stage failure** on this company, and the faults planted at ingest were all caught and traced to a file row.
2. **The shortfall at x1.0 is explained by arithmetic, MEASURED:** line L4 (snack) is limited to 1,224 of 1,440 minutes per day, which is the default 15% changeover allowance; its demand is 20,000 minutes against 14 x 1,224 = 17,136, a gap of 2,864 minutes, and the unproduced 85,920 units are 2,864 minutes at 30 units per minute. The plan used only 300 changeover minutes in total. So the unproduced units come from the reserved allowance (a design setting), not from a solver fault. Whether a lower allowance would be right for a real plant is not tested here.
3. **Window length changes lateness on the same company, MEASURED:** the single 14-day window delivered the x0.8 company with 0 late and 0 unproduced; the 7/7 rolling run left 14,960 unproduced and 5 late order lines. Cause: a HYPOTHESIS, not tested: the first 7-day window does not see orders due after day 7, so it cannot build ahead for them.
4. **Copilot and explain read one window plan: PARTLY FIXED (main, 7262bb0 for the copilot reading the full result), the multi-order limit is OPEN.** In the x1.0 7/7 run the copilot said "COLA-330 is not late" for window 0 while the whole rolling result has it 52,800 units short at its day-9 due date (the CSV-only checker lists COLA-330 at day 9 only; an earlier note here and in a report said days 9 and 12, which the checker does not support). Two causes: (a) the copilot read one window, fixed: it takes the whole rolling result and refuses lateness from one window that does not cover all demand; (b) explain_late tests each order alone against the SKU's total production, so a SKU with several orders can look on time, NOT fixed. A cumulative (FIFO) fix for (b) was merged in 959fe29 and then REVERTED by the user's decision, because the condition he set (the solution bit-identical with and without the change) was not met in 2 of 8 comparisons. The numbers from the FIFO version (explain_late equal to the checker in all 4: 9 lines and 254,800 units, 5 and 170,200, 5 and 81,960, 0 and 0) were measured on that version only and no longer hold; the after-revert numbers are in the S8 row. A test pins the limit (xfail, tests/test_copilot_full_plan.py).
   **Comparison of the solution with and without the FIFO change, 2 of 8 differ, UNEXPLAINED:** a digest of the rolling solution (every lot, KPIs, per-window MIP status, objective and gap) was taken with the FIFO explain/copilot code and with the pre-FIFO code (6c1a831), in the same job, for all 4 scenarios, in 2 runs (46453734296, 46454405843). The solver does not import either module (grep). 6 of 8 comparisons are bit-identical. 2 of 8 differ: x0.8 7/7 in the first run and x0.8 14-day in the second. In the second, which kept the lot lists, two tied lots on one line-day swapped their order, with identical quantities, KPIs, MIP status, objective and gap. The first did not keep lot lists, so it cannot be checked lot by lot. The cause is not established: a sequence tie-break on a time-limited step is a HYPOTHESIS, not shown (same code compared with itself was identical in 4 of 4 in the second run, which does not prove noise). The strict condition was not met, so the change was reverted.
   **Solution unchanged, MEASURED:** a digest of the rolling solution (every lot, KPIs, per-window MIP status, objective and gap) was taken with the current explain/copilot code and with the pre-fix explain/copilot code (6c1a831), in the same job, for all 4 scenarios, twice (runs 46453734296 and 46454405843). The solver does not import either module. Result: 6 of 8 comparisons are bit-identical. 2 of 8 (x0.8 7/7 in the first run; x0.8 14-day in the second) differ in the order of two tied lots on one line-day, with identical lot quantities, KPIs, MIP status, objective and gap; the same code compared with itself was identical in the second run (4 of 4) and the other run of the same scenario was identical. So strict bit-identity held in 6 of 8, and the other 2 are a sequence tie-break on a time-limited sequencing step, not a plan change. The first run did not keep lot lists, so that one is not re-checkable lot by lot.
5. **Serving cannot take a customer factory.** The queue runs the repo's own seeded generator. A real intake path (CSV to queue) is not built.

## Not tested, with reasons
Real data (none used by design); more than one plant or the coupled CG path; solve times at scale (10 SKUs only); the planner UI and connectors (not built, on hold); window 0 of the 7/7 run was validated by the engine validator, the later window only by the rolling driver's own check (this script does not carry inventory into a second validator call).

## Known limit: copilot lateness answers (user decision, Nov 30)
Copilot lateness answers ("why is X late", "how much of X is late") must NOT be relied on for a SKU with several orders. The independent CSV-only checker is the reference for lateness. Any future fix to explain_late must show a bit-identical solution (every lot, KPIs, objective, gap) on the synthetic company the first time, with the comparison designed so that it can be checked lot by lot in every run; otherwise it is not merged.
