# Pre-registered protocol: unified HiGHS bucket timing/gap/bound on tablets data (2026-12-01)

Status: PRE-REGISTERED. Committed and pushed before any solve of this bench. Isolated branch `bench/public-benchmarks-2026-12-01`; NEVER merged to main. No solver/default/tolerance/weight change; no spend; no accounts.

## 1. Purpose and data
One unified, pinned-settings measurement of The-brain's level-1 bucket MIP (HiGHS via the product's own `solve_mip`) on every tablets instance: MODEL001-004 and SET1-5 of Mendeley wt4s58xwj3 v5 (CC BY 4.0, anonymised real-derived — labelled, never "real plant validation"). Dataset file sha256 verified this run: dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2 (both local copies identical).

## 2. Inventory of existing runs (reuse + cite; fields they already satisfy)
| Artifact (monolith-results branch) | Commit | Instances | What it measured | What it did NOT record |
|---|---|---|---|---|
| synth-v2-results/tablets-full-run-mv2-2026-12-01 (8 rows + smoke) | e227961, harness sha ee1ab1a (feat/tablets-real-data, UNMERGED harness) | MODEL001-004 × chg {0.15,0.3} | rolling 10-window runs: per-window bucket status/mip_gap/objective, seq status, raw_check (independent raw-sheet validation), class limits (bucket 60 s, seq 10 s), machine (GitHub runners, 4 CPU) | per-window bucket wall time, dual bound, bucket size |
| synth-v2-results/tablets-set1-linkbom-2026-12-01 | see dir commits | SET1 | bucket status + objective + kpis, link_bom path | bucket wall, dual bound, size |
| synth-v2-results/tablets-set2-5-f6-2026-12-01 | see dir commits | SET2, SET5 | same shape (F6 per-line capacity runs) | same |
| synth-v2-results/tablets-set3-f7-2026-12-01 | see dir commits | SET3 | F7 mrp_shortage focus | bucket objective/status empty in artifact |
| synth-v2-results/tablets-set2-5-linkbom-2026-12-01 | 5c28af7 era | SET3 (+SET2/SET4/SET5 mapping) | SET3 bucket status + objective | SET4 has NO bucket result anywhere (mapping only) — coverage gap |

Existing key facts (quoted, not re-measured): MODEL001-003 every window HiGHS-Optimal, mip_gap 0 (MODEL003 max 2.3e-12); MODEL004: 9 of 10 windows time-limit exits in BOTH chg classes, max mip_gap 0.387 (chg 0.15) / 0.348 (chg 0.3), wall ~541 s per run — the existing "best incumbent observed within limits, never optimal" class.

## 3. Gap this run fills
Per-instance, at REAL bucket size, on ONE pinned machine with IDENTICAL solver settings: bucket size (rows/cols/nnz/integer vars), bucket wall time, objective (product-recomputed), dual bound, gap, status, limit-exit label. SET4 included (its first bucket measurement).

## 4. Pinned configuration
- Product build + solve code: brain_core from The-brain main f596a24 (current main tip, CI green). This bench branch = f596a24 + bench/ files only (verifiable: git diff f596a24..HEAD touches only bench/).
- MODEL factory: benchmarks/tablets_adapter.py @ ee1ab1a (feat/tablets-real-data, NEVER merged to main — harness labelled as such; file sha256 bbcc640698d8e6bf66f7cfa5afb9d76bdabb0f4078f3657246cb365fcf680f72). Bucket = the product's first window: days=10 (product WINDOW constant), cap_min=info cap_min_per_period, chg_allowance=0.15 (the Brain default per tablets_run.py), link_bom=False (as the full runs measured).
- SET factory: benchmarks/tablets_set_adapter.py @ monolith-results 5c28af7 (file sha256 0130463827cb2fac4637dd8ba8e4833414f52d1e0d742f866d8af8932f4f7a64). days=5, chg=0.15, link_bom=True (as the SET runs measured).
- Both: weights 50/1000/0.001 (DEFAULT_WEIGHTS), BRAIN_LINKING_M=v2 (env pin, the version the cited runs recorded).
- Solver: brain_core.solvers.highs_mip.solve_mip (scipy.optimize.milp, HiGHS as bundled in scipy 1.15.3), time_limit_s=60.0 (product bucket limit), mip_rel_gap=0.0 (product pin). Threads: HiGHS library default (not exposed via scipy). Seed: none exposed. ONE sample per instance.
- Env: venv pins numpy 2.2.6 / scipy 1.15.3 / ortools 9.12.4544 / highspy 1.9.0 / pydantic 2.11.7 (all ci-requirements.txt pins) + openpyxl 3.1.5 (NOT pinned by The-brain; adapter-environment choice, labelled). Python 3.10.12. Machine: this bench box, 2 vCPU x86_64, ~1 GB RAM.
- COMPARABILITY: existing cited rows ran on 4-CPU GitHub runners. Wall times are NEVER compared across machines; this run's table is self-consistent on one machine and compares only to itself and to optimality/bounds.

## 5. Independent validation
- Bucket level: adapter dumps each MIP (A, c, rhs, sense, lb, ub, integrality) + returned x to npz; a SEPARATE checker (numpy only, no solver imports, own code) verifies: integer vars within 1e-6 of integral, bounds, every row per sense within 1e-6 (checker-only constants), objective recomputed == reported within 1e-6. FAILs reported, never hidden.
- Plan level: full rolling-plan validation (raw_check, second raw-sheet checker) already exists in the cited full-run artifacts and is NOT re-run here; this bench measures the bucket MIP only. Stated so the scope is unambiguous.

## 6. Labels
- Proven-optimal rows (objective == dual bound, HiGHS Optimal status) are reported separately from limit exits ("best incumbent observed within limits, never optimal").
- SET gap_vs_bucket_relaxation KPI from prior runs is quoted by name, never reinterpreted as a MIP optimality gap.
- Red flags that could justify reopening CG: HYPOTHESIS section only, per instruction.
- MODEL003 "224" figure, if referenced: "224, conditional on unit = days, unverified".

## 7. Deliverables
bench/public-2026-12-01-tablets-bucket/results/: per-instance JSON + npz + checker verdicts + run_metadata.json + summary.json + logs + SHA256SUMS; mirrored to monolith-results. ONE complete report.
