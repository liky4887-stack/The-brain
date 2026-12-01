# Margin ablation (ABLATION, not product default; SYNTHETIC)

Hypothesis H (untested before this run): the default 15% changeover allowance explains the S-class gap to the baselines. Arm A-m0 = same product call with chg_allowance=0.00 (existing solve_window argument; no product code changed). A-m05 = 0.05, EXPLORATORY, outside the verdict. Reference rows A (0.15), B1, B1s, B2 are the pushed main rows, not rerun. Pairing per (seed, rep); 30 pairs per opponent. Tie: both valid, same status class, relative cost diff <= 1e-4. Status class: for A arms "optimal" = bucket Optimal and seq=ok, else "limit-or-problems"; for baselines "limit-or-problems" = time limit or FEASIBLE.

## Invalid or missing plans in ablation arms (top)

None.

Ablation rows: 60 (expected 60). A-m0 rows with seq status other than ok: S-103 r1, S-103 r2, S-103 r3.

## Arm A-m0 (verdict arm)

| opponent | win | tie | loss | tie-or-win/30 | median gap (n of 30) | A-no-plan | opp-no-plan | both-no-plan | status differs |
|---|---|---|---|---|---|---|---|---|---|
| B1 | 0 | 3 | 27 | 3 | 678034.28% (n=30) | 0 | 0 | 0 | 6 |
| B1s | 0 | 3 | 27 | 3 | 676358.03% (n=30) | 0 | 0 | 0 | 6 |
| B2 | 0 | 0 | 30 | 0 | 679206.55% (n=30) | 0 | 0 | 0 | 24 |

## Arm A-m05 (EXPLORATORY, not in verdict)

| opponent | win | tie | loss | tie-or-win/30 | median gap (n of 30) | A-no-plan | opp-no-plan | both-no-plan | status differs |
|---|---|---|---|---|---|---|---|---|---|
| B1 | 0 | 0 | 30 | 0 | 15.11% (n=30) | 0 | 0 | 0 | 6 |
| B1s | 0 | 0 | 30 | 0 | 15.11% (n=30) | 0 | 0 | 0 | 6 |
| B2 | 0 | 0 | 30 | 0 | 15.11% (n=30) | 0 | 0 | 0 | 24 |

## Arm A (reference, margin 0.15)

| opponent | win | tie | loss | tie-or-win/30 | median gap (n of 30) | A-no-plan | opp-no-plan | both-no-plan | status differs |
|---|---|---|---|---|---|---|---|---|---|
| B1 | 0 | 0 | 30 | 0 | 8.61% (n=30) | 0 | 0 | 0 | 9 |
| B1s | 0 | 0 | 30 | 0 | 8.61% (n=30) | 0 | 0 | 0 | 3 |
| B2 | 0 | 0 | 30 | 0 | 8.61% (n=30) | 0 | 0 | 0 | 27 |

## Fraction of gap closed (A-m0 vs A at 0.15), per opponent
Units where A(0.15) is worse than X and all three plans valid: closed = (c_A - c_m0)/(c_A - c_X). Median over those units; units used shown.

| opponent | median closed | units used | units where A already tie/beat X |
|---|---|---|---|
| B1 | 0.031 | 30 | 0 |
| B1s | 0.031 | 30 | 0 |
| B2 | 0.031 | 30 | 0 |

## Verdict by the pre-stated criteria (A-m0 only)

- B1: tie-or-win 3/30, losses 27/30, median gap 678034.28% (n=30) -> KILLED (cause stays OPEN)
- B1s: tie-or-win 3/30, losses 27/30, median gap 676358.03% (n=30) -> KILLED (cause stays OPEN)
- B2: tie-or-win 0/30, losses 30/30, median gap 679206.55% (n=30) -> KILLED (cause stays OPEN)

Cause stays OPEN unless the verdict is CONFIRMED by these criteria; even then this run shows only that the margin change closes the gap on these 10 synthetic S instances.

## Per-seed measured breakdown (rep 1; reps agree on cost in these rows)

| seed | arm | proxy_cost | backlog_unit_days | setups | B1 cost | B1 backlog |
|---|---|---|---|---|---|---|
| 101 | A | 831.0 | 0.0 | 14 | 773.6 | 0.0 |
| 101 | A-m05 | 828.2 | 0.0 | 14 | 773.6 | 0.0 |
| 101 | A-m0 | 826.8 | 0.0 | 14 | 773.6 | 0.0 |
| 102 | A | 770.8 | 0.0 | 13 | 713.1 | 0.0 |
| 102 | A-m05 | 768.4 | 0.0 | 13 | 713.1 | 0.0 |
| 102 | A-m0 | 767.2 | 0.0 | 13 | 713.1 | 0.0 |
| 103 | A | 755.9 | 0.0 | 13 | 711.1 | 0.0 |
| 103 | A-m05 | 61703726.1 | 61703.0 | 13 | 711.1 | 0.0 |
| 103 | A-m0 | 83078748.6 | 83078.0 | 14 | 711.1 | 0.0 |
| 104 | A | 791.6 | 0.0 | 14 | 725.3 | 0.0 |
| 104 | A-m05 | 15610760.5 | 15610.0 | 13 | 725.3 | 0.0 |
| 104 | A-m0 | 15610759.3 | 15610.0 | 13 | 725.3 | 0.0 |
| 105 | A | 564.9 | 0.0 | 9 | 528.1 | 0.0 |
| 105 | A-m05 | 554.7 | 0.0 | 10 | 528.1 | 0.0 |
| 105 | A-m0 | 554.7 | 0.0 | 10 | 528.1 | 0.0 |
| 106 | A | 13529842.5 | 13529.0 | 13 | 823.4 | 0.0 |
| 106 | A-m05 | 13529823.4 | 13529.0 | 13 | 823.4 | 0.0 |
| 106 | A-m0 | 13529823.4 | 13529.0 | 13 | 823.4 | 0.0 |
| 107 | A | 9030709.3 | 9030.0 | 13 | 614.8 | 0.0 |
| 107 | A-m05 | 28598664.8 | 28598.0 | 12 | 614.8 | 0.0 |
| 107 | A-m0 | 13780632.7 | 13780.0 | 12 | 614.8 | 0.0 |
| 108 | A | 637.1 | 0.0 | 11 | 596.4 | 0.0 |
| 108 | A-m05 | 667.0 | 0.0 | 12 | 596.4 | 0.0 |
| 108 | A-m0 | 596.4 | 0.0 | 10 | 596.4 | 0.0 |
| 109 | A | 9193767.2 | 9193.0 | 14 | 677.9 | 0.0 |
| 109 | A-m05 | 695.7 | 0.0 | 12 | 677.9 | 0.0 |
| 109 | A-m0 | 9193728.1 | 9193.0 | 13 | 677.9 | 0.0 |
| 110 | A | 1159592.3 | 1158.8 | 13 | 591.1 | 0.0 |
| 110 | A-m05 | 699.8 | 0.0 | 11 | 591.1 | 0.0 |
| 110 | A-m0 | 718.0 | 0.0 | 12 | 591.1 | 0.0 |
