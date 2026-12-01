# Pre-registered protocol: HiGHS validation on OR-Library MIP sets (2026-12-01)

Status: PRE-REGISTERED. Committed and pushed before any MIP solve of this bench. Sibling run to ../public-2026-12-01/PROTOCOL.md (CP-SAT on RCPSP/JSP); same branch, same isolation rules.

## 1. Scope and isolation
- Measurement only, on isolated branch `bench/public-benchmarks-2026-12-01`. NEVER merged to main.
- No solver/default/tolerance/weight/benchmark change in the product. Only the thin adapter and independent checker under `bench/public-2026-12-01-mip/` are new.
- No spend, no accounts, no contacting anyone.

## 2. License/terms (re-verified THIS run, primary source)
- OR-Library: MIT. people.brunel.ac.uk/~mastjjb/jeb/orlib/legal.html fetched again 2026-12-01: "All of the material available from OR-Library is freely available for use. As such the MIT licence … applies" (full MIT text on page). Instance files MAY be redistributed under MIT; for consistency with the CP-SAT round only hashes + results are committed.
- Set choice rationale: both families carry reference values in OR-Library's OWN files, so every reference value below is from a primary library file (no secondary sources this round).

## 3. Data inventory (downloaded 2026-12-01; SHA256; files NOT committed)
| File | SHA256 | Source URL |
|---|---|---|
| mknap1.txt | 727c5f90b6acafa0896ce4b5b5559e2995303b735ee083a07e9b724738fac283 | people.brunel.ac.uk/~mastjjb/jeb/orlib/files/mknap1.txt |
| mknapcb1.txt | 53011406c49617c8fe0bd783cf4bd3f0552657a70d56529c926304f750d995c3 | people.brunel.ac.uk/~mastjjb/jeb/orlib/files/mknapcb1.txt |
| mkcbres.txt (best feasible + LP relaxation) | b7965362550910ce93220f0522a0f5dbd7e6e3ea30640576ba1359a4ddfe9607 | people.brunel.ac.uk/~mastjjb/jeb/orlib/files/mkcbres.txt |

Problem form (from mknapinfo.html): max sum p(j)x(j) s.t. sum r(i,j)x(j) <= b(i), x in {0,1}.

## 4. Pinned instances and reference values (all from the files above)
### Family A: mknap1 (all 7 Petersen 1967 problems) — reference = optimal value EMBEDDED in mknap1.txt (primary optimum)
| instance | n | m | optimum |
|---|---|---|---|
| mknap1-1 | 6 | 10 | 3800 |
| mknap1-2 | 10 | 10 | 8706.1 |
| mknap1-3 | 15 | 10 | 4015 |
| mknap1-4 | 20 | 10 | 6120 |
| mknap1-5 | 28 | 10 | 12400 |
| mknap1-6 | 39 | 5 | 10618 |
| mknap1-7 | 50 | 5 | 16537 |

### Family B: mknapcb1 first 5 problems (Chu & Beasley, m=5, n=100, tightness 0.25) — reference = mkcbres.txt (primary library file; values are BEST FEASIBLE FOUND by the Chu-Beasley GA = heuristic, NOT proven optima — labelled as such everywhere). LP relaxation values from the same file given for context.
| instance | best feasible (heuristic) | LP relaxation |
|---|---|---|
| 5.100-00 (mknapcb1 #1) | 24381 | 24585.902722 |
| 5.100-01 (#2) | 24274 | 24538.208990 |
| 5.100-02 (#3) | 23551 | 23895.828928 |
| 5.100-03 (#4) | 23534 | 23724.138568 |
| 5.100-04 (#5) | 23991 | 24223.030317 |

## 5. Environment (exact pins from config/ci-requirements.txt @ f596a24)
- Same venv as the CP-SAT round: Python 3.10.12; numpy==2.2.6, scipy==1.15.3, ortools==9.12.4544, highspy==1.9.0.
- Honest packaging note: this adapter calls scipy.optimize.milp, which is The-brain's production solve path (brain_core/solvers/highs_mip.py solve_mip); scipy 1.15.3 bundles its own HiGHS build, whose exact version is not separately exposed by scipy — the scipy pin governs it. The highspy==1.9.0 pin (The-brain's direct-API pin) is installed in the environment but is not the object exercised through the scipy path.
- Machine: same bench box, 2 vCPU x86_64, ~1 GB RAM; /proc/cpuinfo model captured into results.

## 6. Solver settings (adapter-pinned to The-brain's solve_mip conventions, NOT product changes)
- scipy.optimize.milp with options time_limit=60 s per instance, mip_rel_gap=0.0 (The-brain's pinned relative gap), disp=False; no node_limit.
- Threads: scipy 1.15.3 milp exposes no threads option; HiGHS library default applies (library default is single-threaded — judgment label, not adapter-controlled).
- Seed: HiGHS exposes no seed through this path; wall-limit incumbents can vary run-to-run (measured earlier on The-brain, monolith-results fb18024). Each row is ONE sample.
- Objective honesty (same as solve_mip): objective recomputed from the returned x, never trusted from the solver's fun field; maximization handled by minimizing -p and recomputing p·x.

## 7. Metrics per instance row
- family (mknap1 / mknapcb1), instance, n×m, class public-benchmark-mip
- status from scipy (status code + message), recomputed objective, dual bound (sign-corrected to an upper bound for maximization), mip_gap, node_count, wall time s
- gap_to_bound = (bound - objective) / max(1, |bound|) for maximization
- deviation vs reference = (objective - reference)/|reference|, reference = primary optimum (family A) or best-feasible heuristic (family B, labelled)
- adapter SHA, limit 60 s, machine id, threads "library default"
- limit exits = "not proven within limit"; every row reported.

## 8. Independent checker (no solver imports)
- `mip_check.py`: independent parser of mknap1/mknapcb1; verifies every x(j) in {0,1} within 1e-6 (checker-only numerical constant, stated here; not a product tolerance), every constraint r(i,:)·x <= b(i) + 1e-6, and recomputes p·x requiring equality with the reported objective within 1e-6. FAILs are reported, never hidden.

## 9. Deliverables
- `results/`: per-instance JSON + checker verdicts + run_metadata.json + summary.json + logs + SHA256SUMS, committed on this branch and mirrored to monolith-results. ONE complete report to the parent.

## 10. Labels
- measured / hypothesis / unverified / judgment on every claim. Family B reference values are heuristic best-knowns from a primary library file, labelled heuristic. No-impact / not-measurable stated where applicable (e.g., no proven optima exist for family B, so matching the reference is "matches best-known", never "optimal").
