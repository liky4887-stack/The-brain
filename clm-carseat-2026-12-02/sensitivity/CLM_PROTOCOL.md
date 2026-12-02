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

## Replicate protocol (run-to-run variance), written before the runs
Question: how large is the run-to-run spread of final shortfall under the SAME setting, and does the allowance effect (0.15 -> 0.30) exceed it?
Instances (fixed): 03 04 05 06 11 12 13 14 17 19 20 (the 11 testable; 07 08 09 excluded, infeasible by construction).
Settings: BASE = v2, bucket 30 s, allowance 0.15 (runner clm_run_v2s.py, no env); B30 = same with CLM_CHG=0.30. Nothing else varies.
Replicates: N = 3 new runs per instance and setting (r1..r3), plus the one earlier run of each setting already on file (v2 baseline, Set B 0.30), counted as r0 = 4 runs per cell.
Seeds: the engine exposes no seed. Runs differ only through the wall-clock stopping point of the time-limited MIP/CP-SAT (and thread scheduling). I do not set seeds or thread counts, and I do not change them. State this as the only source of variation.
Order: replicate-major (r1: every instance, BASE then B30; then r2; then r3), one process at a time, so machine drift is spread across cells.
Validity: a run is INVALID if elapsed wall time exceeds recorded solve time by more than 10 s (session paused). Invalid runs are kept, marked, and re-run. Tool calls kept active throughout.
Report: min / median / max final shortfall per cell; spread = max-min; allowance effect counted as exceeding spread when max(B30) < min(BASE) or min(B30) > max(BASE) (non-overlapping ranges). Also the changeover-hours-in-plan spread. All MEASURED; explanations are HYPOTHESIS.

## Machine-variance protocol (different machine), written before any run on it
Question: does the machine change the time-limited results? Local result: 4 identical runs per cell on one machine (spread 0 on final shortfall).
Same: code (this commit, benchmarks/clm_run_v2s.py), inputs (11 instances downloaded from raw GitHub and SHA-256 checked against benchmarks/clm_instances.sha256, values from the local runs), settings (BASE v2 30 s allowance 0.15; B30 allowance 0.30), Python 3.10, package versions pinned to the local ones (numpy 2.2.6, scipy 1.15.3, pydantic 2.14.4, ortools 9.15.6755, highspy 1.16.0), engine defaults, BRAIN_LINKING_M unset (local runs used v1, the default).
Differs (declared, not controlled): CPU model, core count (local 2; GitHub-hosted public runner 4 vCPU, recorded in machine.txt), host load, OS image.
Route: free GitHub-hosted runner (repo is public, standard runner minutes free; no signup, no spend), workflow .github/workflows/clm-machine-variance.yml, push to branch clm-variance/run, matrix rep 1 and 2 on separate runner jobs, sequential (max-parallel 1). Artifacts only, no merge, no default change.
Comparison rule, per cell: runner final shortfall equals the local value (identical), or differs; report both runner runs, the local value, and machine.txt. Any difference is MEASURED; reasons (core count, CPU speed) are HYPOTHESIS. If the runner cannot be used (Actions disabled, run refused, quota), record it as a measured limit and do not use any other service.

### Machine records (fixed before the run; owner requirement)
FIRST machine (local sandbox, MEASURED just before the runner run): 2 vCPU (1 core x 2 threads, KVM guest), Intel(R) Xeon(R) Processor (exact model string not exposed), MemTotal 2,030,416 kB (about 2.0 GB), Ubuntu 22.04.5 LTS, Linux 6.1.189 x86_64, Python 3.10.12. All earlier replicate runs (88) were on it.
SECOND machine (planned, from GitHub docs https://docs.github.com/en/actions/reference/runners/github-hosted-runners, standard runner for public repositories; the repo liky4887-stack/The-brain is public, MEASURED via the GitHub API): label ubuntu-latest, Linux x64, 4 vCPU, 16 GB RAM, Ubuntu 24.04 per the linked image readme. These are DOCUMENTED values, not yet measured. The driver writes the actually observed values (uname, nproc, CPU model, MemTotal, loadavg, python and package versions, git HEAD) to machine.txt BEFORE the first solve; the report uses machine.txt, and any mismatch with this paragraph is reported.
Declared differences: vCPU 2 -> 4, RAM 2 GB -> 16 GB, OS 22.04 -> 24.04, CPU model, host load.

### Time limits (fixed, not editable after the commit)
Bucket 30 s and day stage 8 s (engine defaults used by the runner), unchanged on both machines. No time limit is changed in this protocol. If any limit were to change, it needs a new written section committed BEFORE its run, as a new commit; this section is never edited after its commit. The workflow must run exactly the commit that contains this section; machine.txt records git HEAD, and a run whose HEAD differs from the protocol commit is invalid.

## Machine-variance, allowance 0.50 arm (SENSITIVITY), written before any run of this arm
Separate second run, appended to the file as pushed (021d740 plus this section). Earlier sections are not edited.
Purpose: complete the allowance sweep (0.15, 0.30, 0.50) on the second machine. Not a clean comparison with the local machine: the runner differs in more than one thing at once (vCPU 2 -> 4, RAM 2 -> 16 GB, OS 22.04 -> 24.04, CPU model, host load). Any difference cannot be attributed to one of them (HYPOTHESIS only).
Same as the 0.15/0.30 machine protocol: code clm_run_v2s.py, 11 instances (03 04 05 06 11 12 13 14 17 19 20) with SHA-256 check, Python 3.10, pinned packages, engine defaults (bucket 30 s, day 8 s, unchanged and frozen at this commit), BRAIN_LINKING_M unset. Only change: CLM_CHG=0.50.
Route: same free GitHub-hosted runner (public repo, ubuntu-latest, documented 4 vCPU / 16 GB), workflow .github/workflows/clm-machine-variance-b50.yml, push to branch clm-variance/run-b50 at the commit containing this section, matrix rep 1 and 2, sequential. Artifacts only. No spend, no merge, no default change. machine.txt is written before the first solve; run HEAD must equal the protocol commit, else invalid.
Local comparator: a SINGLE local run per instance at 0.50 (Set B r0), no local replicates (the 4-run replicate set covered 0.15 and 0.30 only), so local spread at 0.50 is unmeasured; local spread at the other two settings was 0.
Comparison per instance: runner rep1, rep2 vs the local value; effect = shortfall(0.50) minus shortfall(0.15) on the same machine, compared with the local effect. All MEASURED; reasons HYPOTHESIS.
