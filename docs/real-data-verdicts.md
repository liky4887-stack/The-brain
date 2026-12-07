# RD-SLICE-1 real-data verdicts

Date: 2026-12-07. Criteria frozen by the owner 2026-12-07 (explicit موافق 1:15 AM). Every deviation from the frozen spec is a dated pre-run amendment, recorded in the runner file headers (bench/rd_slice1/). Same-SHA CI, 3 repeats per case, bit-identical repeats. Data downloaded from Zenodo, never committed. Labels: REAL-RAW = 0% modified (our parsing logged, not modification).

## W1 - Wangsa Gelato - FORECAST: KILL. ROP: UNDECIDED.

W1 = Wangsa Gelato ORIGINAL export, REAL-RAW 0% modified, one gelato maker, SO 2025-07-07..2026-02-28, MO only 2026-01-01..03-31, test window 28 days, BOM not stable (14 changing pairs, 122/202 products with month-varying component sets), lead time constant 1 day, single anonymized customer.

Forecast (measured, run 47715619503, 3 repeats identical):
- n series 119 of 250 products in SO (entry rule: >=20 sales days in train), zero-scale excluded 0; train 209 days, test 28 days.
- Median MASE engine 0.0136 vs baseline 0.0082; engine better on 25 of 119.
- Verdict per frozen rule (worse on W1 = KILL): KILL.
- Drift diagnostic (never changes a verdict): median train mean 10.52 vs test mean 0.21 (demand collapsed in the test month), zero-share 0.79/0.79, median KS 0.063.

ROP (measured, run 47716159116, 3 repeats identical; amendment 1 in bench/rd_slice1/rd1_rop.py fixed order-up-to rule, 'safe' = start-of-day on-hand >= trigger level, engine trigger = Jan-trained forecast mean + safety stock):
- 119 components x 28 days = 3332 component-days; stock unit strings parsed to base units, 97.1% equal to Clean within its 2-decimal rounding (cross-check, separately reported).
- Shortfall rate engine 0.00000 (0 days) vs fixed rule 0.00030 (1 days); overstock engine 1,929,378 vs fixed 85,767 units.
- Verdict per frozen rule (CONFIRM needs shortfall not higher AND overstock lower): UNDECIDED (shortfall lower, overstock ~22x higher).

## M1 - MEVGAL - FORECAST: UNDECIDED.

M1 = Zenodo 7853252 Product_Sales_Dataset.zip, REAL-RAW, products 1-7, 2020-2022, daily_unit_sales. Measured, run 47715619503, 3 repeats identical.
- 7 series, 3 excluded (zero train scale: products 3, 4, 5 - constant train), 4 compared.
- Engine better on 4 of 4 compared products (median MASE engine 0.997 vs baseline 1.121).
- Verdict per frozen rule (CONFIRM needs engine better on >=5 of 7; KILL needs worse on >=4 of 7): UNDECIDED (4 of 4 compared better, but only 4 comparable).
- Product 5/2022: 88 null Year cells rebuilt by row position (logged). Negatives kept: train 16, test 2.

## D1 - blow-molding downtime - EXPLORATORY: Contradicted.

D1 = Zenodo 17116973, REAL-RAW, 2,146 events, 135 orders. Measured, run 47720162089, 3 repeats identical.
- 94 train / 41 test orders; 2 test orders excluded (cause unseen in train), 39 compared.
- MAE engine 549.7 vs baseline (train median per cause) 424.5 -> Contradicted (engine above baseline). Exploratory: never CONFIRM.

## C1 - heavy clay downtime - EXPLORATORY: Contradicted.

C1 = Zenodo 17855209, REAL-RAW, 65 pre-LSS shift days, 635 events. Measured, run 47720162089, 3 repeats identical.
- 7 product series, 45 train / 20 held-out pre-LSS days (amendment 2: spec fixes no C1 split, D1-style split used).
- Mean series MAE engine 0.276 vs baseline 0.207 h/day -> Contradicted.
- Post-LSS reported separately, never pooled, no verdict: 43 days, total unplanned 68.7 h. 2,482 blank rows dropped (logged).

## E1 - hourly production - DESCRIPTIVE ONLY (no verdict per frozen rule).

E1 = Zenodo 18146866, REAL-RAW, 56 days, md5 matches the pinned d9c095d5eba8706ac7dda92af63f5c35. Measured, run 47720162089.
- Daily gallons: engine MAE 454.2 vs baseline (train median) 347.5, 39 train / 17 test days. No verdict.

## G1 - meat processing benchmark - BENCHMARK-VARIANT, structural only.

G1 = Zenodo 15282334 (redirects to 15282335), CC BY 4.0, 20 instances parsed (20). Structural profile only; no engine run and no verdict - the frozen spec defines no engine mapping or criteria for G1, and inventing one would be a new experiment needing its own spec.

## W1-FOLLOW-UP-1 - KILL ("engine genuinely weaker"). Explains the original KILL, never cancels it.

Owner-approved 2026-12-07 03:06 EET on the exact criteria text (docs head 99c04a6; spec draft docs/w1-followup-1-spec-DRAFT.md). Measured, run 47726907607, 3 repeats bit-identical, same data/prep/engine as the frozen W1 run (recomputed summary matches the original exactly: median MASE 0.0136 vs 0.0082, 25/119, same zip md5).

- Split: drift ratio d = train mean / test mean, sort (d desc, product id asc); collapsed half = 60 series, stable half = 59 (median d = 96.4).
- STABLE half: median MASE engine 0.8245 vs baseline 0.6959 - the engine loses on the series whose demand did NOT collapse.
- COLLAPSED half: median MASE engine 0.00537 vs baseline 0.00402.
- Excess error e = max(0, MASE_engine - MASE_baseline); E = 7.366e12 (sum over 119), E_collapsed = 2.834e10, share = 0.0038 - the excess error is in the stable series, not the collapsed ones.
- Verdict per the pre-fixed criteria (engine worse on stable half): KILL "engine genuinely weaker". The February collapse does NOT explain the loss.


## D-W1-1 - W1 stable-half mechanism diagnostic - CONFIRM "selection explains the loss". Mechanism only; W1 stays closed at KILL.

Owner-approved 2026-12-07 13:29 EET as drafted (spec docs/w1-stable-half-diagnostic-spec-DRAFT.md, docs head 78bdce4). Measured, run 47813804971, 3 repeats bit-identical (identical verdict, metrics and per-origin selection counts). Same frozen W1 data/prep; stable half = the same 59 series as W1-FOLLOW-UP-1 (recomputed medians match exactly: engine 0.8245 vs baseline 0.6959).

- 100% of the stable-half excess sits on series where at least one fixed zoo member beats the selector (share_fix = 1.0000; criterion >= 0.70).
- On those series the selector chose a non-best member on 66.19% of origins (criterion >= 50%).
- Chosen members across the 59 x 28 origins: seasonal-naive 564 (34%), HW grid variants 1,087, sn_drift 1 - and still the selector loses: the loss is in WHEN it picks what, not in the zoo lacking a good member.
- Interpretation (labelled interpretation, not a new verdict): the per-origin selector misfires often enough that a fixed member would have been better; the follow-up KILL ("engine genuinely weaker") stands and is now explained at mechanism level.


## Z1 - real-data verdict run 1 - KILL on all 3 repeats. Per frozen criteria 4.6 (research report section 4.6, frozen before the run; owner approval 2026-12-07 13:29 EET conditional on non-templated changeover matrices - gate passed: 33 distinct changeover_time / 98 distinct changeover_cost off-diagonal values).

Measured, run https://github.com/liky4887-stack/The-brain/actions/runs/47815588479, head 5c3b505a1b63d6e1eeee22f025331a22c58419e2, all 9 run jobs + verdict job SUCCESS. Verdict artifacts z1-verdicts (verdict-r1/2/3.json, repeats.json). Label carried by the harness: REAL-PART-MODIFIED, value-scaling UNKNOWN; crane figures INFERRED-STANDARD (5 distinct values).

- Verdicts: r1 KILL, r2 KILL, r3 KILL (agree). Reason each repeat: engine failed to return a schedule in 39, 44 and 44 of 204 runs (19-22%); the frozen failure criterion kills regardless of the win numbers.
- Where the engine did return: wins 87 / worse 23 / ties 55 (r1), 83/21/56 (r2), 80/21/59 (r3); win share 0.426 / 0.407 / 0.392; sign-test p (optimistic) 6.0e-10 / 6.7e-10 / 2.7e-9 - when it answers, it beats the baselines decisively.
- Median relative reduction vs B1: 1.74% / 1.57% / 1.02%. Changeover minutes, engine median 945.0 / 895.5 / 950.0 vs B2 median 841.0 / 826.0 / 826.0 (within 110% only in r2).
- Runs with engine constraint violations: 0 (all repeats). zero_b1_engine_positive: 0. Dropped zero-margin demand components (priced at produce-at-H, disclosed): 952 / 866 / 826 total.
- Determinism disclosure: repeats are NOT bit-identical on recorded metrics (per-run dropped counts and CP-SAT statuses differ slightly; workers=1, seed=42, but time-limited search is not timing-deterministic). Verdicts agree across repeats; recorded as-is.
- Interpretation (labelled interpretation, not a new verdict): the KILL is a robustness/timeout failure, not a quality failure - on runs where it returned, the engine beat the frozen baselines with overwhelming sign-test support.

Not tested (frozen list): food or beverage sequencing; processing-time variability; lead-time variability; comparison with what the plant actually did (no executed schedule); real stock-outs; BOM change over time.


## Z1-RUN-2 - verdict on the fixed harness - KILL on all 3 repeats. Z1-RUN-1 KILL stands; this run does not replace it. Spec docs/z1-run-2-spec.md (criteria frozen before the run, identical to 4.6); harness fix/z1-circuit-drop head 6a159ad (fixes 1-2 of docs/z1-noschedule-diagnosis-2026-12-07.md).

Measured, run https://github.com/liky4887-stack/The-brain/actions/runs/47827744598, head 6a159adc2b1eb31f0f267388caaff6c371102264, all 9 run jobs + verdict job SUCCESS. Label: REAL-PART-MODIFIED, value-scaling UNKNOWN; crane INFERRED-STANDARD.

- Engine failures: 0 / 0 / 6 of 204 (run 1: 39 / 44 / 44). All 39 deterministic INFEASIBLE cells of run 1 are gone. The 6 r3 failures are UNKNOWN (30 s time limit) on the largest 16M cells; the same cells returned schedules in r1/r2, so they are flaky time-limit failures, not infeasibility.
- KILL reasons: r1 and r2 - hard-constraint violations in 1 run; r3 - engine failed to return a schedule in 6 runs. The violating cell is the SAME one in all 3 repeats: 16M Oct epoch 0, "machine overlap/release M002 Lp0041 start 43862 < busy-until 43862".
- Root cause of the violation (measured, disclosed): harness rounds the machine release to int (int(round(earliest_release_time))) while the evaluator compares against the raw float. M002 Oct release = 43862.4 s, so an engine start at integer 43862.0 is 0.4 s early. A model-vs-evaluator rounding mismatch, not a scheduling-quality result. Fix 3 (ceil release) follows under Z1-RUN-3 spec; this KILL stands as recorded.
- Where the engine returned: wins/worse/ties 102/49/53 (r1), 100/48/56 (r2), 93/50/55 (r3); win share 0.500 / 0.490 / 0.456; sign-test p (optimistic) 1.9e-5 / 2.3e-5 / 4.1e-4. Median relative reduction vs B1: 0.31% / 0.13% / 0.06% (far under the 10% CONFIRM bar). Changeover minutes, engine median 825.5 / 834.0 / 824.5 vs B2 median 996.0 / 996.0 / 982.5 (within 110% in all repeats - the chg criterion now passes).
- zero_b1_engine_positive: 0. Dropped zero-margin/over-horizon demand components (disclosed in spec): 2499 / 2487 / 2241 total (run 1: 952 / 866 / 826; higher because over-horizon components now drop instead of failing the whole model).
- Determinism disclosure (same as run 1): repeats NOT bit-identical on recorded metrics (time-limited CP-SAT); verdicts agree KILL x3.
- Interpretation (labelled interpretation, not a verdict): with the encoding bugs fixed the engine nearly matches B1 on weighted tardiness (p ~ 1e-5 in its favor but median effect ~0.1-0.3%) and beats B2 on changeovers; the CONFIRM bar (75% wins AND >= 10% median reduction) is far away. The remaining KILL triggers are one rounding artifact (fix 3) and 30 s time limits on the largest scope.

Not tested (frozen list): food or beverage sequencing; processing-time variability; lead-time variability; comparison with what the plant actually did (no executed schedule); real stock-outs; BOM change over time.

## Z1-RUN-3 - verdict after fix 3 (ceil release) - UNDECIDED / KILL / UNDECIDED; verdicts do not agree. Z1-RUN-1 and Z1-RUN-2 KILLs stand; this run replaces neither. Spec docs/z1-run-3-spec.md (criteria frozen before the run, identical to 4.6); harness fix/z1-circuit-drop head 9147efb (fixes 1-3 of docs/z1-noschedule-diagnosis-2026-12-07.md plus 4 harness tests).

Measured, run https://github.com/liky4887-stack/The-brain/actions/runs/47838836941, head 296fb48396b4fc7e0b9bb2f79792f05766206b1c, all 9 run jobs + verdict job SUCCESS. Verdict artifacts z1-verdicts (verdict-r1/2/3.json, repeats.json). Label: REAL-PART-MODIFIED, value-scaling UNKNOWN; crane INFERRED-STANDARD.

- Fix-3 target cleared: runs with engine constraint violations 0 in all 3 repeats - the release-rounding violation cell of RUN-2 (16M Oct epoch 0, 0.4 s rounding artifact) is gone.
- Engine failures: 0 / 8 / 0 of 204. All 8 r2 failures are UNKNOWN (30 s time limit) on the largest 16M cells - the same flaky time-limit class as RUN-2 r3 (6 failures), not infeasibility.
- Verdicts per the frozen criteria: r1 UNDECIDED (wins 101/204 = 49.5%, need 75%; median reduction 0.073%; chg 842.0 vs B2 996.0 within 110%), r2 KILL (engine failed to return a schedule in 8 runs), r3 UNDECIDED (wins 99/204 = 48.5%; median reduction 0.068%; chg 834.0 vs B2 996.0 within 110%). Verdicts do not agree across repeats; recorded as-is.
- Where the engine returned: wins/worse/ties 101/47/56 (r1), 95/47/54 (r2), 99/48/57 (r3); win share 0.495 / 0.466 / 0.485; sign-test p (optimistic) 1.1e-5 / 6.9e-5 / 3.1e-5. Median relative reduction vs B1: 0.073% / 0.173% / 0.068% (far under the 10% CONFIRM bar). Changeover minutes, engine median 842.0 / 809.5 / 834.0 vs B2 median 996.0 / 956.0 / 996.0 (within 110% in all repeats).
- zero_b1_engine_positive: 0. Dropped zero-margin/over-horizon demand components (disclosed in spec): 2476 / 2117 / 2521 total.
- Determinism disclosure: repeats NOT bit-identical on recorded metrics (time-limited CP-SAT), and unlike runs 1-2 the verdicts do NOT agree across repeats (UNDECIDED / KILL / UNDECIDED); recorded as-is.
- Comparison across the three runs (all stand as recorded): RUN-1 = 39/44/44 failures, KILL x3 (encoding bugs: over-horizon unconditional end<=H, missing SRC self-loop, fractional releases); RUN-2 = 0/0/6 failures + 1 release-rounding violation cell, KILL x3 (fixes 1-2); RUN-3 = 0/8/0 failures, 0 violations, UNDECIDED/KILL/UNDECIDED (fixes 1-3). Every deterministic encoding failure found in the diagnosis is gone; the only remaining KILL trigger is the 30 s solver time limit flaking on the largest 16M scope (6-8 of 204 runs).
- Interpretation (labelled interpretation, not a verdict): with all encoding bugs fixed the engine is statistically ahead of B1 on weighted tardiness (p ~ 1e-5 in its favor) but with a median effect of ~0.1%, far under the 10% CONFIRM bar, and it beats B2 on changeovers in all repeats. Whether a repeat reads KILL or UNDECIDED now hinges only on solver time budget on the largest scope, not on correctness.

Not tested (frozen list): food or beverage sequencing; processing-time variability; lead-time variability; comparison with what the plant actually did (no executed schedule); real stock-outs; BOM change over time.


## B1 - open benchmark (job shop, Taillard-style B instances and D-small) - B CORRECT: PASS. D CORRECT: KILL (one engine crash, orb07). B ACCURATE: KILL. D ACCURATE: UNDECIDED. Frozen spec docs/b1-benchmark-spec.md (merged 2971eb4); criteria 4.4 fixed before any number was seen.

Measured. Engine commit e2b6081. Harness 33c7fc0 (the 600 s run). Raw data (private): repo liky4887-stack/monolith-results, commit 4841b09.

- 60 s tier, run https://github.com/liky4887-stack/The-brain/actions/runs/47894257693 (on e2b6081): B CORRECT PASS, n=375. D PASS but INCOMPLETE, n=52 of 57, because shard D6 crashed before the harness change below. Both verdicts stand as recorded.
- 600 s tier, run https://github.com/liky4887-stack/The-brain/actions/runs/47908879947 (on main 33c7fc0), all 52 jobs succeeded. A green job means the job ran, not that the verdict passed.
- B, 375 instances: 0 invalid schedules, 0 objectives below an OPTIMAL reference. CORRECT = PASS. On the 239 OPTIMAL-reference instances the engine matched the proven optimum on 178 of 239 (74.5%); median gap 0.0%, maximum gap 3.63% on the rest. By size: B40 matched 106 of 124 (85.5%), B50 matched 72 of 115 (62.6%). Frozen rule (match rate below 80%): ACCURATE = KILL. Engine returned OPTIMAL on 89 of 375, FEASIBLE on 286. The 136 BEST-KNOWN instances carry no verdict (median gap 0.41%, 90th percentile 2.89%, maximum 25.6%).
- D, 57 instances: engine matched the proven optimum on 53 of 55 OPTIMAL-reference instances that returned a schedule; the other two were la29 (gap 0.69%) and abz7 (gap 1.37%). Maximum gap 1.37%. One instance, orb07, crashed (below). The one BEST-KNOWN instance, abz8, had gap 2.26% (no verdict). ACCURATE = UNDECIDED (match rate 96.4% of the 55 that returned, maximum gap above the 1% CONFIRM bar; counting orb07 as a miss gives 53 of 56 = 94.6%, also UNDECIDED).
- D CORRECT = KILL on the frozen rule "zero invalid schedules": orb07 is recorded as invalid because the engine raised before returning a schedule.

Open engine finding (not diagnosed): on orb07 the engine raises `ValueError: overlap on machine M0` from `brain_core.jobshop.cpsat_solver.validate_schedule`, called inside `solve_jobshop`. It happened in the 60 s CI run (shard D6) and again in the 600 s CI run (shard D6, after 1.96 s, seed 42, 8 workers). A local rerun of the 60 s shard on a 2-CPU sandbox with the fixed harness did not crash, so the trigger may depend on worker count or timing. This is an engine finding. It is not a harness bug and not an instance bug.

POST-HOC: the harness change in bench/b1/run.py (merged --no-ff as 33c7fc0; same-SHA green CI on da38a38: https://github.com/liky4887-stack/The-brain/actions/runs/47907272557 and https://github.com/liky4887-stack/The-brain/actions/runs/47907272376) was made after the 60 s crash. It records an engine exception per instance as ENGINE_EXCEPTION with validator_valid false, so it FAILs under the existing criteria. Criteria, engine and solver are untouched.

Authority: the owner's WhatsApp voice messages of 2026-12-07 20:23-20:25 EET ("test accuracy on open benchmarks with real numbers", "do all the missing things", "choose, go ahead, fix it and continue") and the 13:29 EET delegation. The spec file's "you decide" quote is a paraphrase of that delegation, not a verbatim quote.

Wording allowed: the engine matched the proven optimum on 178 of 239 B instances (maximum gap 3.63% on the rest) and on 53 of 55 D instances that returned (maximum gap 1.37%). Not allowed: "100% accurate", or any claim for instances with BEST-KNOWN references.

Not tested (B1): families A, C, E (NOT-APPLICABLE), family F (NOT-TESTED-LICENSE); the engine's own lower bound (spec 4.6: the engine exposes none); instances above B50 against proven optima; time limits other than 60 s and 600 s; other seeds and worker counts (D ran with seed 42 and 8 workers; B ran on the solver library defaults because the entry point exposes no override); any cause for the orb07 crash.

## Disclosed pre-CI fix (owner instruction 5, 2026-12-07 03:01 EET)

2026-12-07 01:22-01:24 EET, before any CI run of the ROP script: local development runs of bench/rd_slice1/rd1_rop.py showed astronomically high engine overstock (1.8e15 units). Cause found: MO Components/Real Quantity is recorded in grams/ml/pcs while stock parses to kg/L/pcs - a unit mismatch of 1000x on mass items. Fixed by converting MO use to base units with the same parser as the stock strings (validated against the Clean file, 97.1% match within its rounding). All reported ROP numbers are from CI after this fix; no CI run ever carried the bug.

## Not tested

Sequencing, priority, shared pools, multi-plant scale, lead-time variability, BOM change over time, cross-case coupling, any "whole system" claim on real data.
