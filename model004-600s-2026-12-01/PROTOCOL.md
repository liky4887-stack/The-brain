# Pre-registered protocol: MODEL004 first-window bucket at 600 s (2026-12-01)

Status: PRE-REGISTERED. Committed and pushed before any solve. Isolated branch `bench/public-benchmarks-2026-12-01`; NEVER merged to main. No solver/default/tolerance change; the product bucket limit stays 60 s — 600 s here is a bench-only measurement setting, stated as such. No spend, no accounts.

## 1. Scope
Exactly ONE instance: MODEL004 (Mendeley wt4s58xwj3 v5, anonymised real-derived, sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2). Exactly the same first-window build and pinned settings as the unified 9:33 report (bench/public-2026-12-01-tablets-bucket/PROTOCOL.md section 4), with the SINGLE change: time_limit_s = 600 (bench-only).

Pinned, identical to the unified run: product build_bucket_mip + solve_mip from main f596a24 (this branch = main + bench/ only); MODEL factory via tablets_adapter.py @ ee1ab1a (feat/tablets-real-data, UNMERGED harness, file sha256 bbcc6406…); days=10, cap_min=info cap_min_per_period, chg_allowance=0.15, link_bom=False, weights 50/1000/0.001, BRAIN_LINKING_M=v2, mip_rel_gap=0.0, threads = HiGHS library default, no seed, ONE sample. Machine: this bench box, 2 vCPU x86_64, ~1 GB RAM.

## 2. What is recorded
- HiGHS progress over time: solve_mip run with disp=True; stdout (including HiGHS C++ log lines) is timestamped line-by-line by the shell wrapper. If HiGHS prints incumbent/bound progress lines, they are preserved raw in the log and summarized in the report; if it prints none, that absence is stated honestly.
- Final: status, incumbent objective (product-recomputed from x), dual bound, gap, node count, wall time.
- Independent checker (bench/public-2026-12-01-tablets-bucket/bucket_check.py, numpy/scipy only, no solver imports) on the final x against the dumped MIP; verdict committed.
- Label rule: "best incumbent observed within limits" unless objective == dual bound with HiGHS Optimal status ("proven optimal").

## 3. Reporting
Outcome reported honestly whichever way it lands: gap closes / tightens / stays wide. CG remains closed; any decomposition remark is hypothesis-only. SET4/P060 stands as corrected: an orphan material, neither produced nor consumed (the parent's earlier misdescription to the owner has been corrected; my 9:33 report already described it as orphan material).

## 4. Deliverables
bench/public-2026-12-01-model004-600s/results/: instance JSON + npz + timestamped raw log + checker verdict + run_metadata.json + SHA256SUMS; mirrored to monolith-results. ONE complete report.
