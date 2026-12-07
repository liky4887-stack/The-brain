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

## Disclosed pre-CI fix (owner instruction 5, 2026-12-07 03:01 EET)

2026-12-07 01:22-01:24 EET, before any CI run of the ROP script: local development runs of bench/rd_slice1/rd1_rop.py showed astronomically high engine overstock (1.8e15 units). Cause found: MO Components/Real Quantity is recorded in grams/ml/pcs while stock parses to kg/L/pcs - a unit mismatch of 1000x on mass items. Fixed by converting MO use to base units with the same parser as the stock strings (validated against the Clean file, 97.1% match within its rounding). All reported ROP numbers are from CI after this fix; no CI run ever carried the bug.

## Not tested

Sequencing, priority, shared pools, multi-plant scale, lead-time variability, BOM change over time, cross-case coupling, any "whole system" claim on real data.
