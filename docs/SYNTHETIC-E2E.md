# SYNTHETIC end-to-end pipeline test ("Fiktiva Foods")

**FULLY SYNTHETIC.** The company, its lines, SKUs, rates, recipes, orders and every number below were invented by hand
for this test (benchmarks/synthetic_company_e2e.py). It is not real data, not a real plant and not a real product range.
Nothing here is a claim about performance on real factories. It tests that the pipeline stages work together and records
what each stage did, failures included. Requested by the owner 2026-11-30 4:54 PM.

Run 46444731922, SHA dc8cd28, workflow synth-e2e (free GitHub runner, runnervm3lb7s family, one job per 4-vCPU runner, 1 job each).
Engine: linking M v2, default weights, default changeover allowance 0.15, bucket limit 60 s, sequence limit 10 s, no solver change.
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
| S7 cockpit payload | OK (plan dict and late-order report returned) |
| S8 explain and copilot | OK mechanically: five known questions answered with the right intents, an off-topic question refused ("unknown") |
| S9 reschedule | OK: machine-down L1 days 2-4 and a rush order both returned without problems on the 14-day window; on the 7-day window the rush order returns a stated problem ("PESTO#0 (18000 units) could not be produced inside the horizon after the event") |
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
4. **Copilot and explain read one window plan.** In the x1.0 7/7 run the copilot said "COLA-330 is not late" for window 0 while the independent check on the whole rolling result shows COLA-330 short at due days 9 and 12. Both are true for what they cover (window 0 is days 0-6). The tools do not take the rolling result as a whole: a LIMIT found by this test, not a bug claim.
5. **Serving cannot take a customer factory.** The queue runs the repo's own seeded generator. A real intake path (CSV to queue) is not built.

## Not tested, with reasons
Real data (none used by design); more than one plant or the coupled CG path; solve times at scale (10 SKUs only); the planner UI and connectors (not built, on hold); window 0 of the 7/7 run was validated by the engine validator, the later window only by the rolling driver's own check (this script does not carry inventory into a second validator call).
