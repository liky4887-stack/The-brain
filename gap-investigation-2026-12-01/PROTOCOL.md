# Protocol: MODEL001 window 3 "Optimal but gap 3.4%" investigation (2026-12-01)

Status: committed before the FINAL recorded run. DISCLOSURE: exploratory diagnostics (cap.py, diag.py, diag2.py, run at ~10:25-10:27, output not kept as results) were run BEFORE this protocol to find the cause; the numbers below in section 2 come from them and are re-measured by the final script, which is the only source of results. Read-only investigation: no product code, default, tolerance or weight change. Isolated branch bench/public-benchmarks-2026-12-01, never main. No spend, no accounts.

## 1. Question
In the 10:24 v3-vs-v2 run, MODEL001 chg 0.15, window index 3 (4th window), HiGHS status Optimal, but (product objective - dual bound)/objective = 3.4% (v2), 0.4% (v3). Cause? Classes: (A) reporting inconsistency in our code; (B) scipy/HiGHS behaviour with mip_rel_gap=0; (C) real suboptimality of the returned plan.

## 2. Pre-run observations (exploratory, to be re-measured)
product solve_mip returns objective = c@x of returned x; dual_bound = scipy mip_dual_bound; gap = scipy mip_gap (=0.0 in this case). The "3.4%" is my bench wrapper's (obj-bound)/obj, not a product field. HiGHS's own log says Primal bound = Dual bound = 125300550 while the returned x has c@x = 129700500.

## 3. Method (same pinned stack: scipy 1.15.3 / HiGHS 1.8.0; highspy 1.9.0 used only as a second HiGHS build, labelled)
1. Rebuild window 3 of MODEL001 (chg 0.15, rolling window 10 / freeze 5, bucket limit 60 s, seq 10 s) for v2 and v3 on main f596a24 + harness ee1ab1a; capture the exact MIP and product return.
2. Call scipy milp directly on that MIP: record fun, c@x, mip_dual_bound, mip_gap, status, nodes.
3. Fix integers at the returned values and solve the LP over the rest (is the continuous part optimal?).
4. Re-solve with: default options, presolve off, mip_rel_gap 1e-9, and highspy 1.9.0 direct (mip_rel_gap 0).
5. Independent numpy-only checker (no solver imports) on every returned x AND on the best solution found: integrality, bounds, all rows, objective recompute. A solution with a lower objective that passes the checker proves the product's returned plan is suboptimal.
6. Scan all 142 Optimal-status bucket calls in the v3-vs-v2 results plus all Optimal rows in the bench results for the same objective-vs-bound mismatch.
7. Classify; document proposed fix, NOT applied.
## 4. Labels: measured / hypothesis / unverified / judgment. HiGHS internals are not read; any cause beyond the measured mismatch is hypothesis.
