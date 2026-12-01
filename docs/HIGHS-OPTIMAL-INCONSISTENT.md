# HiGHS "Optimal" can return a plan worse than its own bound (finding record)

Date: 2026-12-01. Separate from the linking-M v3 verdict (v3 is a closed default candidate; this finding does not depend on it).
Labels: **measured** / **hypothesis** / **unverified**.

## What was observed (measured)
- Cell: MODEL001 (tablets, Mendeley wt4s58xwj3 v5, CC BY 4.0, anonymised real-derived, not real plant validation), chg_allowance 0.15, rolling window index 3, bucket limit 60 s, `mip_rel_gap=0`, stack scipy 1.15.3 (bundled HiGHS 1.8.0), 2 vCPU bench box.
- `solve_mip` returned status `Optimal`, scipy `mip_gap` 0.0, recomputed objective c@x = 129,700,500, dual bound 125,300,550 (v2 model). On the v3 model of the same cell: objective 125,800,500, same bound.
- HiGHS's own log for the v2 model: `Status Optimal, Primal bound 125300550, Dual bound 125300550, Gap 0%` and, in the same report, `Solution status feasible ... 129700500 (objective)`. The returned x is worth more than the primal bound HiGHS claims.
- A better feasible solution exists. Independent numpy-only checker (no solver imports; integrality, bounds, all rows, objective recompute) accepts: default-gap scipy milp on the identical v2 MIP -> 125,300,550 (max violation 3.6e-12); v3 MIP -> 125,300,700; `presolve=False, mip_rel_gap=0` -> 125,300,549.998 (v2, violation 6.2e-7) and 125,300,549.9997 (v3, 1.8e-8). So the returned plan was 3.5% (v2) and 0.4% (v3) above a verified feasible solution.
- `mip_rel_gap=1e-9` also returns the 125,800,500 solution with a reported gap of about 1e-13: the solver gap is computed from an internal primal bound, not from the returned solution.
- Fixing the returned integers and solving the LP over the rest gives the same 129,700,500: the loss is in the integer choices, not the continuous part.
- highspy 1.9.0 called directly (mip_rel_gap 0) reproduces it: Optimal, objective 129,700,500, gap 0, same dual bound. Not scipy-specific, and present in a second HiGHS build.
- Node counts repeated exactly across launches (1839 / 7041), so on this machine it is reproducible.

## Scope (measured)
- 2 of 142 Optimal-status bucket calls in the v3-vs-v2 study (tablets MODEL001-004, chg 0.15 and 0.3, v2 and v3 arms): both MODEL001 chg 0.15 window 3. 140 consistent calls have |gap_from_solution| <= 2.3e-12.
- 0 mismatches among the 8 other Optimal rows that carry objective and bound in the earlier bench results. That is a small sample; incidence on other models is unknown.
- Limit exits are not affected by this check (they are already "not proven within limit").

## Cause (hypothesis, unverified)
Inside HiGHS: an incumbent or primal bound produced by a heuristic/sub-MIP path that is not carried back to the returned solution. HiGHS source was not read. Consistent with: primal bound below the returned objective; presolve off removes it. Not tested: other seeds, thread counts, other models.

## What the code now does (report-only)
`solvers/highs_mip.py` computes `gap_from_solution = (objective - dual_bound) / max(1, |objective|)` from the recomputed objective. If the solver said Optimal (scipy status 0) and `|gap_from_solution| > OPTIMAL_CONSISTENCY_TOL` (1e-6), `status_consistency = "optimal-inconsistent"`; otherwise `"consistent"`; `"not-checked"` for limit exits, no incumbent or no bound. `BucketResult.status_consistency` carries it (excluded from equality/repr).
- Tolerance rationale: it only labels. It never enters solver options. Proven-optimal answers measured so far are within 2.3e-12; the two inconsistent ones are 4.0e-3 and 3.4e-2; 1e-6 sits between and matches the integrality/feasibility tolerance used elsewhere. No tolerance used by the solver changed.
- The `status` string, `gap`, `objective`, `x`, `dual_bound`, `node_count` are unchanged. Reason: consumers match the status by prefix, substring and tail (audit below), so a new status string would silently change them. The label lives in new keys.
- **Reading rule: "Optimal" at the bucket level means "HiGHS says optimal", not "proven optimal". Check `status_consistency` before treating a bucket as proven.**

## Consumer audit of the status string (every use found by grep of packages, benchmarks, tests, apps, serving, verify)
| Consumer | How it uses status | Effect of this change |
|---|---|---|
| rolling/two_level.py `solve_buckets` | `str(res["status"])` into BucketResult; `bucket.objective is None` decides failure | none; status string unchanged; new field copied |
| two_level `solve_window` / `solve_rolling` | failure by `objective is None`; status only printed in problems | none |
| rolling/coupled_dw.py `_proven_optimal` | `"Optimal" in b.status` certifies pricing | none (string unchanged). NOTE: an "optimal-inconsistent" bucket still counts as certified here, as before. Whether it should not is a separate decision (CG path is closed) |
| rolling/coupled.py, coupled_dw `integer_master` | copy status/gap into result dicts | none |
| lns/bucket.py | status only in history note | none |
| decompose/parallel.py | builds merged BucketResult | none; merged buckets carry `status_consistency=None` (not propagated) |
| guards/anomaly.py | `status_incoherent` when a record's status contains "optimal" and its `mip_gap` > 1e-4 | unchanged. It reads the solver's gap (0.0), so it would NOT catch this case; feeding `gap_from_solution` into guard records is a separate decision |
| benchmarks/* (cg_*, coupled_*, mono_*, monolith_scaling `"ptimal" in status`, lot_decomp_check, synth_v2_classify tail `[-34:]`) | substring / tail / record copy | none; string unchanged |
| tests (`startswith("Optimization terminated")`, etc.) | prefix | none |
| MIPLIB regression, commercial adapters | do not use the new keys | none |

## Evidence and repro files
- Protocol 341def0, results 116207d on branch `bench/public-benchmarks-2026-12-01` (The-brain), dir `bench/public-2026-12-01-gap-investigation/`: `gap_repro.py`, `gap_check.py`, `w3_v2.json`, `w3_v3.json`, model + every solution npz, `checker_verdicts.json`, logs, SHA256SUMS. Mirror: `monolith-results` 5ef8851, dir `gap-investigation-2026-12-01`.
- In-repo fixture: `tests/data/highs_optimal_inconsistent_w3_v2.npz` (the v2 window-3 MIP) and `tests/test_highs_optimal_consistency.py`.
- Bit-identity digests (solve path before/after): `bench/public-2026-12-01-gap-investigation/digest/` on the bench branch.

## Not built
A `presolve=False` retry on inconsistent answers (it would change the solve path; needs its own measurement and digest route).

## Precondition for reopening column generation (decision 2026-12-01, 10:46)
CG is closed, so `gap_from_solution` is deliberately NOT wired into `rolling/coupled_dw.py` or `guards/anomaly.py`. If CG is ever reopened:
1. `coupled_dw._proven_optimal` must stop treating a bucket with `status_consistency == "optimal-inconsistent"` as certified pricing. This must be fixed BEFORE relying on any pricing result, certified-convergence claim or bound from that path.
2. The `status_incoherent` guard (`guards/anomaly.py`) reads the solver's own gap (0.0 here), so it does not catch this case. It must be fed `gap_from_solution` before its pass is read as evidence of coherence.
Any change to either is a solve-path or guard-path change and needs its own measurement and bit-identity route.
