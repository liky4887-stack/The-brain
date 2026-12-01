# Pre-registered protocol: MODEL004 stronger-formulation study (2026-12-01)

Status: PRE-REGISTERED, committed before any run of this study. Isolated branch `bench/public-benchmarks-2026-12-01`; NEVER main. Product formulation, defaults, tolerances, solver code unchanged; any experimental formulation lives in bench code only. No spend, no accounts.

## 1. HiGHS version pin (step 1)
- Fact (measured, 600 s run log banner): the product solve path (brain_core/solvers/highs_mip.py solve_mip -> scipy.optimize.milp) ran "HiGHS 1.8.0 (git hash 222cce7)", bundled inside scipy.
- Fact (measured by grep this run): highspy is imported only by benchmarks/monolith_scaling.py, not by the product solve path. highspy==1.9.0 (HiGHS 1.9.0 per h.versionMajor/Minor/Patch) is pinned in config/ci-requirements.txt but is not what solve_mip executes.
- DECISION: pin the stack the product and its CI actually execute: scipy==1.15.3 (CI pin) with its bundled HiGHS 1.8.0 (git 222cce7). Reason: the question is how the product's bucket behaves, so the product path is the only relevant one. highspy 1.9.0 direct is NOT used; a HiGHS 1.9.0 comparison is out of scope (would be a different solver version, not a formulation effect).
- The banner is recorded in every raw log. Baseline is RERUN at 600 s on this pinned stack (step 1) and is the only baseline used for comparison.

## 2. Fixed settings (all runs)
Data MODEL004 sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2; first window, days=10, chg 0.15, link_bom off, weights 50/1000/0.001, cap per info; product build_bucket_mip from main f596a24; MODEL adapter ee1ab1a (unmerged harness, sha bbcc6406). solve_mip(time_limit_s=600, mip_rel_gap=0.0, disp=True); threads library default; no seed; one sample per arm; machine: bench box 2 vCPU x86_64 ~1 GB RAM. CONCURRENCY DISCLOSURE: the two arms run at the same time as two single-threaded processes on the 2 vCPUs (to fit the run budget); the earlier 600 s baseline ran alone. This is stated, and the rerun baseline shares the same condition as the candidate.

## 3. Gap definitions (fixed before any run)
Primary: gap = (incumbent - dual_bound) / |incumbent| (equals HiGHS's reported gap for a minimization). Secondary, also reported: (incumbent - dual_bound) / max(1, |dual_bound|). Bounds from different formulations are compared only after the objective-offset check in section 5.

## 4. Candidate formulations (each a hypothesis)
- BASELINE: product linking-M v2 (BRAIN_LINKING_M=v2), unchanged.
- C1: product linking-M v3 (BRAIN_LINKING_M=v3), an EXISTING opt-in switch in product code (no code change). Hypothesis: the facility-location / extended reformulation (w[s,tau,u] with w <= y, production = assigned demand) has a tighter LP relaxation than aggregated big-M linking, so the dual bound should rise. Rationale/source: the product's own docstring (two_level.py linking_m_version) and the classical extended formulation of lot sizing (Krarup & Bilde 1977; literature recall, not re-fetched this run, label unverified here). Shape: v3 build is 960x1130 vs 280x360; same 90 integer variables (measured build this run).
- C2 (per-line disaggregated linking x_l <= cap_l*rate*y): analysed and NOT run. MODEL004 has exactly one eligible line (OPER004, measured), so it is identical to v2 (no-op).
- C3 (cumulative (l,S)-type valid inequalities, bench code): analysed and NOT run. Production in the product model can serve demand due earlier (cumulative coverage with lateness), so the classical demand-based (l,S) coefficients are not valid here; the only valid coefficient is the capacity M already used, so such cuts are implied by existing rows (judgment, argued from reading build_bucket_mip, no measurement).
Stop rule (per instruction): if C1 does not move the bound meaningfully in the same 600 s, record and close; no further time-limit tuning, no further candidates.

## 5. Independent validation (checker with no solver imports)
- Every final x is checked against the ORIGINAL v2 model dumped at build time (A, c, rhs, sense, bounds, integrality): for the v3 candidate, the first columns (x, y, lo, e share one layout in v2 and v3; v3 appends w, wun) are mapped onto the v2 model, lo/e set to their minimal values implied by the v2 rows, then integrality, bounds and every row are checked, and the v2 objective recomputed. This proves the candidate's solution is feasible for the original model.
- Objective equivalence: report v3 objective vs v2 objective of the mapped solution; any difference is reported as an offset, not hidden. A bound comparison across formulations uses bound_v2eq = bound_v3 - offset ONLY as a labelled hypothesis (a constant offset is assumed, supported only by the product docstring that the stock holding term is constant; one incumbent cannot prove constancy).
- Baseline x is checked the same way (identity mapping).

## 6. Deliverables
bench/public-2026-12-01-model004-form/results/: per-arm JSON + npz + timestamped logs + verdicts + metadata + SHA256SUMS; mirrored to monolith-results. ONE report. CG stays closed unless results point at it (hypothesis only).
