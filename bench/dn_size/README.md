# DNWFFSP synthetic size test, n40

**SYNTHETIC BENCHMARK, size test only, not evidence on the 26.6% claim.**

Aggregates only: no raw dataset files, no pickle, no zip in the repo or logs.

## Contents

- `SYNTHETIC_SIZE_PROTOCOL.md`: protocol written before any run. Its text refers to `benchmarks/` paths; here the files live in `bench/dn_size/`.
- `dn_size.py`: generator, runner and independent checker. Only change from the received file: the `sys.path` line now points to `../../packages/brain-core`.
- `results/dn/`: aggregate result JSONs for scenarios A and B at target load 0.6 and 0.9, plus the pre-run gate aggregates (`gate_*.json`).

## Results and their limits

- **A 0.6**: shortfall of 4 of 40 jobs unmade. Cause **UNDECIDED between engine and time limit**; not attributed either way.
- **B 0.6**: **degenerate** - the horizon collapsed to 1 day and `d_minus` is unconfirmed as a due date. This is a **warning, not a result**.
- **A 0.9 / B 0.9**: **failed load gate, display only.** No engine conclusion is drawn from them.
- Setup share 14.7-17.7% of used time, set by the random generator; not a plant measurement.

## Deviations (modelled vs real)

1. Unit jobs (each job is one unit).
2. Setup-matrix diagonal unused.
3. No first-job setup per day.
4. Minutes hypothesis for time units.
5. Day capacity declared, not measured.
6. The independent checker shares the runner's demand and due-date definitions, so an error in those definitions would not be caught by it.

## Status

n80 or larger **NOT started**. Not rerun in this repo: the scripts have not been run from `bench/dn_size/`. Results are from the source worker's local runs. Engine defaults untouched; no tuning, no merge.
