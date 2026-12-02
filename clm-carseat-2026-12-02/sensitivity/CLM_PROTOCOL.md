# CLM car-seat set: protocol history and SENSITIVITY protocol (written before the sensitivity runs)
Data: Colmenar et al. 2024, https://zenodo.org/records/13912007 (cc-by-4.0 per Zenodo record), https://github.com/jmcolmenar/CLSP. Origin of instances UNVERIFIED.
Engine: main c3dda1e7 defaults untouched (chg_allowance 0.15, bucket 30 s, seq 8 s). No solver/weight/default/tolerance change anywhere.

## Amendment 1: v1 -> v2 (demand timing)
v1 (clm_run.py): demand increment of period t due at engine day t. Period-1 demand was due at window start: unmeetable. Mapping BUG vs my own stated intent.
v2 (clm_run_v2.py): due at day t+1 (end of period t). Decided from the source model model-gurobi-new-constraints.py (cumulative production through period t including t covers inventory position t) BEFORE any v2 outcome was seen. Only change. v1 results kept, labelled v1.

## Sensitivity protocol (SENSITIVITY, not tuning, not a default change)
Runner: clm_run_v2s.py = v2 plus env CLM_BUCKET (bucket time limit s) and CLM_CHG (allowance). Baseline = v2 results (bucket 30, allowance 0.15).
Instances (fixed, same in every set): 03 04 05 06 11 12 13 14 17 19 20, plus 07 08 09 marked INFEASIBLE BY CONSTRUCTION (pooled required/capacity 1.11, 1.21, 1.65) and excluded from conclusions.
Set A, time limit alone: CLM_BUCKET=120, allowance default 0.15.
Set B, allowance alone: bucket 30 default, CLM_CHG=0.30; then CLM_CHG=0.50.
Never both varied together. Runs sequential, one process at a time, in the background (tool limit 120 s per call).
Metrics (raw-file checker): capacity violations, final shortfall, source-metric shortage, changeover hours vs index order and random mean, engine problems, bucket status.
