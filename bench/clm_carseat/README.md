# Car-seat CLSP changeover test

CLSP car-seat set, Colmenar et al. 2024, licence cc-by-4.0 per the Zenodo record only (https://zenodo.org/records/13912007); ORIGIN OF INSTANCES UNVERIFIED, do not call them real plant data; results measured, shortfall is not an engine-quality claim; engine plan changeover equals part-index order in every run.

## Contents

- `clm_parse.py`: parser for the instance text files.
- `clm_run.py`: runner (engine defaults, one dataset period = one engine day; baselines are part-index order and the mean of 200 seeded random orders; independent checker reads the raw file only).
- `clm_run_v2.py`: v2 runner (see Protocol versions).
- `results_v2/`: v2 result JSONs for all 20 instances (`progress.txt` is the run log as received).
- `diag/`: diagnostic helpers as received (`clm_diag.py`, `clm_lb.py`, `sum.py`). They contain hardcoded `/tmp/brain/benchmarks` and `/tmp/clsp` paths, were not changed and were not rerun.
- `results/` (v1): result JSONs (`CLM-01` to `CLM-20` subset as received, plus `sens030_*` and `sens050_*` sensitivity runs).

## Protocol versions

- **v1** (`clm_run.py`, `results/`): had a mapping error. Period-1 demand was put due at the window start, which caused the constant 27,980 shortfall. The v1 results are kept untouched and are labelled v1 only. Do not use them for shortfall.
- **v2** (`clm_run_v2.py`, `results_v2/`): only changes demand to be due at the end of its period per the source model (engine day t+1 for period t), and adds the source's total-shortage metric to the checker. Nothing else differs from v1 (checked with a diff of the two scripts).

Across all 20 v2 runs the engine plan changeover equals part-index order (checked from the `checker` block of every JSON). The shortfall is not an engine-quality claim. Instance origin is unverified.

## Sensitivity runs (Set A and Set B complete)

Protocol and amendment history: `CLM_PROTOCOL.md` (updated 2026-12-03: now also holds the replicate protocol and the machine-variance protocol, replacing the earlier version that held only v1->v2 and sensitivity; written before the sensitivity runs; baseline is the v2 results). Runner: `clm_run_v2s.py` = v2 plus env `CLM_BUCKET` (bucket time limit, s) and `CLM_CHG` (changeover allowance). This is SENSITIVITY, not tuning, and no engine default was changed.

- Set A (time limit alone, bucket 30 s -> 120 s, allowance default): `results_sens/sensA`, all 14 instances valid (11 fixed instances plus 07, 08, 09, which are infeasible by construction and excluded from conclusions). An earlier CLM-03 run in this set was marked INVALID by the source worker, discarded and rerun; the invalid file is not included (it was in the earlier partial push, commit df435da, and is removed here). `sens_tools/sensA_progress.txt` is the run log as received. In 12 of 14 runs the bucket solve stopped at the time limit; CLM-03 and CLM-04 ended before it (CLM-03 at 85.5 s).
- Set B (allowance alone, bucket 30 s): `results_sens/sensB30` (`CLM_CHG=0.30`) and `results_sens/sensB50` (`CLM_CHG=0.50`), 14 instances each, same instance set. Summary table as received: `sens_tools/sensitivity_B_table.txt` (no Set A table was supplied).
- `e*.txt` are the per-run logs as received. `sens_tools/tab.py` has hardcoded `/tmp` paths, as received, not rerun.
- Most solves end at the time limit, so shortfall and hours vary run to run; shortfall is not an engine-quality claim. Engine changeover equals part-index order in all 14 Set A runs (checked from the `checker` block of each JSON) and in every Set B run listed in the table.
- Rerun check 2026-12-02 (Set B only): `CLM_CHG=0.30 python bench/clm_carseat/clm_run_v2s.py <CLM-17.txt>` in place gave the same final shortfall (0) and same plan changeover as the committed `sensB30/CLM-17.json`; `hours_used_total` and the 200-random-order baseline mean differ slightly (403.38 vs 399.30), so reruns are not bit-identical. Set A was not rerun here.

## Replicate variance (complete: r0 to r3)

`replicates/`: repeat runs of the v2 baseline (bucket 30 s, allowance 0.15) and of Set B30 (`CLM_CHG=0.30`) to see run-to-run variance. 66 per-run JSONs in `replicates/runs/{base_r1,base_r2,base_r3,b30_r1,b30_r2,b30_r3}` (11 instances each, plus logs), run log `rep_progress.txt` (ends with REPDONE), summary script `repsum.py` (as received; has hardcoded `/tmp` paths, not rerun) and final table `rep_final_table.txt`. r0 is the earlier committed run (`results_v2` for base, `results_sens/sensB30` for B30), so n=4 per instance and arm. This replaces the earlier partial push (r0 to r2).

What the table shows, read from it, not recomputed: min, median and max shortfall are identical across the four runs of each instance in both arms ("invalid: []"), and the base and B30 ranges do not overlap on any of the 11 instances. Earlier single reruns showed small differences in the random-order baseline mean and hours used, which this table does not cover. Shortfall is not an engine-quality claim; instance origin is unverified.

The source worker's protocol commit for this study is 052fa23 (local, not in this repo). The attachment did not contain a protocol text, so `CLM_PROTOCOL.md` in this folder is still the version pushed earlier and may lack any replicate amendment.

## Machine-variance run

Workflow `clm-machine-variance` on branch `clm-variance/run` (commit 021d740, a separate lineage from this branch): https://github.com/liky4887-stack/The-brain/actions/runs/46978234149 (2 jobs, both success, 42 min). Runner: GitHub-hosted ubuntu, AMD EPYC 9V74, 4 vCPU, 16 GB, Python 3.10.22 (see `machine.txt` inside each zip) versus the local 2 vCPU / 2 GB machine of all earlier runs.

Files in `machine_variance/`: `clm-variance-rep1.zip`, `clm-variance-rep2.zip` (workflow artifacts: per-run JSONs for base and b30, machine.txt, progress.txt, as downloaded) and `summary_vs_local.txt` (comparison table made by the Instinct worker from the JSONs' `checker.final_shortfall_units`, local value = replicate r1).

Result, 22 cells (11 instances x base/b30): 15 identical on local, rep1 and rep2; 6 where both GitHub reps agree but differ from local (base 05, 06, 11, 12; b30 11, 19); 1 where the two GitHub reps differ from each other (base 13: 1,811,092 vs 1,818,892; local 1,954,108). Engine plan changeover equals part-index order in all cells. So the host machine changes the time-limited outcome on some instances. Reasons (core count, CPU speed) are hypotheses, not measured. Shortfall is not an engine-quality claim; instance origin is unverified.

## Machine-variance run, allowance 0.50 arm

Workflow `clm-machine-variance-b50` on branch `clm-variance/run-b50` (commit 19288f5, descends from 021d740): https://github.com/liky4887-stack/The-brain/actions/runs/46990348962 (2 jobs, both success). Same GitHub-hosted runner type as the 0.15/0.30 run (AMD EPYC 9V74, 4 vCPU, 16 GB; `machine.txt` in each zip). Files in `machine_variance_b50/`: both artifact zips and `summary_vs_local.txt` (table made by the Instinct worker from the JSONs' `checker.final_shortfall_units`).

Local comparator is a single local run per instance at 0.50 (`results_sens/sensB50`); there are no local replicates at 0.50, so local spread there is unmeasured. Result, 11 instances: 9 identical in local, GitHub rep1 and rep2; GitHub rep1 equals local on all 11; GitHub rep2 differs from rep1 and local on 2 (CLM-05: 404,232 vs 324,488; CLM-13: 1,342,073 vs 1,337,841). Engine plan changeover equals part-index order in all runs. Shortfall is not an engine-quality claim; instance origin is unverified.

`CLM_PROTOCOL.md` now also holds the 0.50-arm protocol (replaces the previous version).

## Reproduce in place

From the repo root with `config/ci-requirements.txt` installed, using the instance files from the GitHub copy of the code (https://github.com/jmcolmenar/CLSP, folder `instances/`; the Zenodo zip itself was not downloadable from this environment, so identity with the Zenodo copy is shown only by the sha256 stored in each result JSON, which matches the GitHub file):

    python bench/clm_carseat/clm_run_v2.py CLSP-main/instances/CLM-01.txt out.json   # v2; clm_run.py for v1

Proven on 2026-12-02 for CLM-01 and CLM-02, in place: v1 reruns gave JSONs identical to the committed ones except `git_head`. v2 reruns: CLM-02 identical except `git_head`; CLM-01 identical except `git_head` and the 200-random-order changeover mean (109.38 rerun vs 109.17 committed; plan changeover, part-index changeover and shortfall equal), cause not isolated. The other instances and the sensitivity runs were not rerun.

## Notes

- Only the `sys.path` line in `clm_run.py`, `clm_run_v2.py` and `clm_run_v2s.py` was changed (`../../packages/brain-core`). Not wired into CI or the tests.
