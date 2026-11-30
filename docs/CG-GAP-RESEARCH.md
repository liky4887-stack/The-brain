# CG gap: source-linked research log (research and documentation only)

Append-only, dated. Written 2026-11-30 on branch `docs/cg-gap-research`, base main 41c0bc8. No code, model, setting or benchmark was changed or run for this log. All sources were read through public, no-cost pages. Statements are tagged SOURCE (what the source says), MEASURED (project evidence, docs/SESSION-NOV29.md), INTERP (interpretation), HYP (untested).

## 1. Measured facts the research starts from (MEASURED, scope stated)
Class: coupled CG convexification LP, n=2 plants, pools 0.9/0.9, 7 days, weights 50/1000/0.001, default linking M v2, scipy 1.15.3 / HiGHS via `linprog`, one solver thread, GitHub Actions runner.
1. Seeds 400012, 500015, 300009: v2 and check-on bounds agree to 2e-10 or better (sections 12, 13).
2. Seed 400012 (M v3) stall: HiGHS with presolve returned status "optimal" with a master column at reduced cost -9.6e-5; the same master without presolve had a lower objective (section 12).
3. Seed 600018: v2 final "certified" value 2043.0566715 (54 it). Check-on value 2043.0532992 (62 it, reproduced in a separate process, section 16). The check-on final master has a presolve-on solution 2043.0532992371 that is that master's LP optimum; exact lower bound over its real columns 2043.0532976827; presolve-off and scaling-off solves of the same master are suboptimal (positive duals on <= rows) (section 15).
4. A valid solution on real columns proves the full optimum is <= 2043.0532992, so v2's 2043.0566715 cannot be a valid lower bound on this instance (MEASURED from the columns).
5. Re-pricing test (section 16): the check-on pool's columns at v2's final duals, min reduced cost -1.8e-7, none below -1e-6. "Pricing missed a column" is not supported. Check-on is not reproducible when v2 and check-on run in one process (cause untested).
6. Code fact (read, `coupled_dw.py`): on convergence the reported lower bound is `res.lower_bound = obj`, the PRIMAL value of the restricted master as returned by HiGHS; the Farley value `farley = obj + sum_p min(0, rc_p)` also starts from `obj`. Neither uses the dual objective or a recomputed Lagrangian value.
Known limits: one instance fails this way; 600018 optimum not established; cause of the HiGHS behaviour on the master not isolated; scale: master costs ~1e-9 relative (docs section 13/15).

## 2. Log (dated, append-only)
All entries 2026-11-30.

L1. Lübbecke and Desrosiers, "Selected Topics in Column Generation", Operations Research 53(6), 1007-1023, Dec 2005, doi 10.1287/opre.1050.0234. Read: preprint https://optimization-online.org/wp-content/uploads/2002/12/580.pdf (full text fetched). SOURCE: eq. (11): z_bar + c_bar* <= z* <= z_bar, where z_bar = u^T b + v is the optimal objective of the RMP and c_bar* the minimum reduced cost; eq. (16)-(18): the Lagrangian bound L(u) = min over X of c^T x - u^T(Ax - b) is a lower bound on z* for ANY multipliers u >= 0 (weak duality), and equals z_bar + c_bar* when (u, v) are RMP-optimal duals. Also: tailing-off, plateau, heading-in effects and dual degeneracy are listed as master-LP issues. Assumptions: exact pricing; u in the sign-feasible region. Difference from The-brain: the code takes z_bar from the primal solution `res.fun`, not from u^T b + v. This is where the source's formula and the code differ. Could test: recompute L(u) from the returned duals and the exactly priced plants. Falsified if L(u_v2) > 2043.0532992 on 600018 (a valid bound cannot exceed a feasible value). Risk: L(u) is a valid bound but may be looser than the true optimum; it does not by itself make CG converge.

L2. Neumaier and Shcherbina, "Safe bounds in linear and mixed-integer linear programming", Mathematical Programming 99(2), 283-296, 2004, doi 10.1007/s10107-003-0433-3 (https://doi.org/10.1007/s10107-003-0433-3). Read: public abstract only (search result page; full text not retrieved, publisher page). SOURCE (abstract): floating-point LP solvers occasionally return wrong solutions; cheap pre/post-processing gives rigorous bounds from approximate solutions; cites that most Netlib LPs are ill-conditioned (Ordonez and Freund). Relevance: supports the design "do not trust the solver's status or objective; derive the bound from the dual vector with rounding-safe arithmetic". Difference: needs finite bounds on variables for the general case; here the master is a convexity-constrained LP with sign-bounded duals. INTERP: the idea (rigorous dual-side bound from an approximate dual) is the same as L1's L(u); the paper's full procedure was not read, so I do not claim its details apply.

L3. Gleixner, Steffy, Wolter, "Iterative Refinement for Linear Programming", INFORMS J. Computing 28(3), 2016, doi 10.1287/ijoc.2016.0692 (https://pubsonline.informs.org/doi/10.1287/ijoc.2016.0692); ZIB report https://webdoc.sub.gwdg.de/ebook/serien/ah/ZIB/ZR-12-19.pdf; Gleixner and Steffy, "Linear Programming using Limited-Precision Oracles", Math. Programming 2019, https://arxiv.org/abs/1912.12820 (abstract fetched; open arXiv). SOURCE: an LP solved approximately can be refined to extended-precision or exact solutions by solving a sequence of scaled, closely related LPs with exact residuals. Relevance: indeterminate. It addresses accuracy of a solution, but our measured failure is HiGHS returning an "optimal" status on a solution that is not optimal at the stated tolerance with sign-infeasible duals. Refinement would repair it only if the failure is a numerical-accuracy one, which is HYP. Heavy to implement (exact arithmetic path); not a first candidate.

L4. HiGHS issue tracker, https://github.com/ERGO-Code/HiGHS/issues/2084 (presolver reports infeasibility on an awkwardly scaled ILP; presolve off is correct), /issues/1704 (feasible model reported infeasible), /issues/3090, /issues/3451, and open MIP-presolve tolerance issues /issues/3648 and /issues/3701 (created 2026-11-13 and 2026-11-15). Read: search-result excerpts only; issue pages not opened in full. SOURCE: presolve with feasibility tolerances can accept reductions that change the optimum or declare feasible models infeasible; users note presolve off gives the right result. Relevance: INDETERMINATE. All are MIP or infeasibility reports, not an LP returning a non-optimal "optimal"; none matches our failure. They show presolve-related defects are reported for this solver, nothing more. Not evidence for our case.

L5. Stabilization: Ben Amor, Desrosiers, Frangioni, "On the choice of explicit stabilizing terms in column generation", Discrete Applied Mathematics 157, 2009, https://pages.di.unipi.it/frangio/papers/StabCG.pdf; Pessoa, Sadykov, Uchoa, Vanderbeck, INFORMS J. Computing 30(2), 2018, doi 10.1287/ijoc.2017.0784 (https://pubsonline.informs.org/doi/10.1287/ijoc.2017.0784); Wentges smoothing, Sadykov slides https://www.math.u-bordeaux.fr/~rsadykov/slides/Sadykov_ISCO14slides.pdf. Read: abstracts and excerpts only. SOURCE: stabilization (smoothing, penalization, centralization) reduces dual oscillation and speeds convergence. IRRELEVANT to the measured issue: our measured problem is a bound that is not valid at termination (a master solve problem), not slow convergence. The code already has `stab_alpha`. Not a candidate.

L6. Desrosiers and Lübbecke, "Branch-Price-and-Cut Algorithms" and Desrosiers, "Improved Column Generation for Highly Degenerate Master Problems" (https://www.uv.es/route2011/Desrosiers.pdf); Vanderbeck, "A generic view of Dantzig-Wolfe decomposition" (https://www.math.u-bordeaux.fr/~fvanderb/papers/presIMA.pdf). Read: excerpts only. SOURCE: degeneracy causes plateau effects and dual solution multiplicity. INDETERMINATE: degenerate masters give many optimal duals, but duals that are sign-infeasible are not "another optimal dual", they are a solve defect, so degeneracy alone does not explain 600018. Not a candidate.

## 3. Classification for the measured issue
- Relevant: L1 (bound from the dual side, valid for any sign-feasible duals). Directly testable on existing evidence: the 600018 v2 duals and exactly priced plants give L(u), which must be <= 2043.0532992.
- Relevant but heavy, deferred: L2/L3 (rigorous/exact bound from an approximate solution); only if L1 is shown insufficient.
- Indeterminate: L4 (solver issue reports, no LP match), L6 (degeneracy).
- Irrelevant to this issue: L5 (stabilization).
- No source was found that explains why HiGHS returns a non-optimal master as "optimal" on this master. That cause is unmeasured.

## 4. Stopping basis
Stopped after 6 source groups: the useful theory (bound validity from duals) was found twice (L1 and L2) and the rest were duplicative or addressed other problems (speed, MIP presolve). Further search would duplicate the stabilization and degeneracy literature, which does not address the measured defect. Not read in full: L2 full text (publisher), L4 issue pages, L6 slides beyond excerpts. Search terms used: column generation Lagrangian/Farley bound termination; safe bounds LP; HiGHS presolve wrong status; stabilized column generation; iterative refinement exact LP; Dantzig-Wolfe master degeneracy tailing off.

## 5. Unmeasured
- Why HiGHS (scipy 1.15.3) returns a non-optimal master as optimal on 600018, and whether it is presolve, scaling or the 1e-9 cost scale with a big-M artificial column.
- Whether L(u) at v2's duals is <= 2043.0532992 (predicted by theory; not computed yet).
- Whether the exact LP optimum of the full 600018 convexification equals 2043.0532977 or is lower.
- Whether other seeds beyond 400012, 500015, 300009, 600018 show the defect.

## 6. Finite candidate list for the fix cycle (written before implementation)
Selection rule: a candidate needs a source-backed mechanism, a falsifiable prediction on existing project evidence, and an opt-in default-off switch (the default linking M v2 and default settings are unchanged; any default change needs the user).
- C1 (from L1): opt-in `BRAIN_CG_DUAL_BOUND=1`. After the final exact pricing, report as certified bound L(u) = u.caps + sum_p sigma_p + sum_p min(0, rc_p) computed from the returned duals (u clipped to <= 0), and not `obj`. Prediction P1: on 600018 v2's L(u) <= 2043.0532992 (valid) and v2's `obj` is not. Prediction P2: on 400012, 500015 and 300009 L(u) agrees with `obj` within 1e-6 relative. Falsified if P1 fails (L above a feasible value would contradict the theory or show exact pricing is wrong) or P2 fails. Failing-before baseline: 600018 v2 `lower_bound` 2043.0566715 > feasible 2043.0532992. This changes how a bound is reported, not the column pool.
- C2 (only if C1 passes but the CG still stops early): a validity check of the master's duals that tests sign and the dual objective against the primal, with re-solve by a different HiGHS algorithm. Partly covered by the existing opt-in check. Needs its own failing-before test; not started.
- Not candidates: stabilization (L5), degeneracy handling (L6), exact refinement (L3; deferred, cost high).

## 7. Fix cycle (2026-11-30), candidates C1 and C1b of section 6
Both opt-in (`BRAIN_CG_DUAL_BOUND=1`, default off). The default path, default linking M v2, weights 50/1000/0.001, pools, tolerances and the master solve are unchanged. All rows: v2, n=2, pools 0.9/0.9, 7 days, 1500 s, one job per 4-vCPU Actions runner, 1 solver thread, flag off then on in separate processes, `benchmarks/cg_dualbound.py`, workflow `cg-dualbound`. Never compare across classes; these rows are one class.

Failing-before baseline (flag off, same SHA as the change, measured): 600018 reports certified lower_bound 2043.0566714892 (54 it), which is ABOVE the feasible full-LP value 2043.0532992 (section 15/16), so it is not a valid bound.

C1 (one isolated change: report L(u) = u.caps + sum of exact plant pricing minima, instead of the primal master value). Branch `feat/cg-dual-bound`, SHA e6241fabf72eae708a7252ffdf8381108fb10fcd, ci run 46354445680 success on the same SHA, bench run 46354448004. Result: 400012, 500015, 300009: flag-on bound within 6.8e-7, 1.4e-6 and 1.8e-7 absolute of the master value (relative <= 7e-10), certified. 600018: flag-on REFUSED to certify ("converged but dual bound not computable", bound NOT certified, lower_bound None) because the final master has a positive dual. That is the correct, honest behaviour, but it gives no bound. Status: P2 passed; P1 not testable. Not a fix for 600018 by itself.

C1b (one isolated change on top of C1: when a master dual is positive, clip it to 0 and price every plant exactly at the clipped duals; L is a bound for any u <= 0, Luebbecke and Desrosiers eq. 16-18). Branch `feat/cg-dual-bound-clip`, SHA e67c0f2a0e0f111bf4bfa582b0e661ba217c316a, ci run 46355515924 success on the same SHA, bench run 46355517998. Results:
- 600018: max master dual 2.25912e-06 > 0. L(u_clipped) = 2042.986135070582, certified status "Lagrangian dual bound". Master primal value 2043.0566714892.
- 400012, 500015, 300009: identical to C1 (no positive dual, same rows).
P1 check: 2042.9861351 <= 2043.0532992 (feasible value). Passed. Consistent with validity; it does not prove the clipped bound equals the true optimum.
Interpretation (INTERP): on 600018 the reported certified bound is now valid by construction (it is below a feasible value), where before it was above one by 3.4e-3. It is looser: 0.0672 below the feasible value, 3.3e-5 relative. How far the true full-LP optimum is from either end is NOT measured (it lies in [2042.9861351, 2043.0532992] given validity).
Not changed: CG still stops at 54 iterations on 600018 with a master that HiGHS solved suboptimally; the cause of that master behaviour is still unmeasured, and the column pool is not improved. The C1b result is a validity fix for the reported bound on the tested case, not a convergence fix.
Independent validation done: the inequality against the feasible value, plus agreement with the master value on 3 seeds. NOT done: exact-arithmetic recomputation of L(u_clipped) from the pricing plans, and an integer-plan validator run (no plans changed). Stated as unmeasured.

Verdict (status words as asked): improved on tested cases only (600018: valid but looser bound; three other seeds: unchanged within 7e-10 relative). Not verified fixed in general: one failing instance, four seeds total. Nothing is merged. Merge is not proposed here: a default change is not authorized, and these are opt-in switches awaiting the user's merge decision.
Candidate C2 (re-solve with a different HiGHS algorithm when the dual sign check fails) is not started: it would attack the cause (the master solve), but the existing opt-in check (section 12 to 16) already does a presolve-off re-solve and the failing-before evidence for 600018 shows that path gives a different, also non-reproducible value. A second failing-before baseline for C2 was not established, so by the rules it is not implemented. Proposal only: measure the sign and objective of the final 600018 master under `highs-ds` and `highs-ipm` with crossover on the dumped pool (read-only), to see whether any solve gives non-positive duals and a dual objective equal to its primal.

## 8. Read-only test: final 600018 masters re-solved with HiGHS algorithms (2026-11-30)
User-approved, no solver code change, free CI. Script `benchmarks/cg_master_solvers.py` (branch `bench/master-solvers`, SHA 1acdf17409a1387130320c9bf6fb9494cf3e8cfd, trigger `cg-master-solvers/run1`, run 46401487463 success; bench branch, no ci run). Class: seed 600018, n=2, pools 0.9/0.9, 7 days, 1500 s, weights 50/1000/0.001, scipy 1.15.3, runner runnervm3lb7s, 1 thread. Pool A: v2, check off, 54 it, 102 real columns. Pool B: v3, check on, 62 it, 116 real columns; both reproduced in separate processes (CG lower bounds 2043.0566714892 and 2043.0532992371). The master is rebuilt as `_solve_master` builds it (cost scale 1.034e-9, artificial columns, tolerance 1e-10) and solved with 6 configurations. All checks in exact rational arithmetic. Values in original units; `max dual` must be <= 0 for the <= rows.

Pool A (102 columns):
| config | status | primal obj | primal minus dual | max dual (<=0 needed) | min reduced cost |
|---|---|---|---|---|---|
| highs presolve on | 0 | 2043.0566714892 | 1e-11 | +2.26e-6 | -2.26e-7 |
| highs presolve off | 0 | 2043.0566714892 | 1e-11 | +2.26e-6 | -2.26e-7 |
| highs-ds (on and off) | 0 | 2043.0566714892 | 1e-11 | +2.26e-6 | -2.26e-7 |
| highs-ipm with crossover (presolve on and off) | 0 | 2043.4491496924 | 2e-12 | +1.5e-2 | -0.105 |

Pool B (116 columns):
| config | status | primal obj | primal minus dual | max dual | min reduced cost |
|---|---|---|---|---|---|
| highs presolve on | 0 | 2043.0532992371 | -2e-13 | 0 | -4.8e-7 |
| highs-ds presolve on | 0 | 2043.0532992371 | -2e-13 | 0 | -4.8e-7 |
| highs presolve off, highs-ds presolve off | 0 | 2043.0613898133 | -4e-12 | +1.15e-5 | -7.8e-7 |
| highs-ipm presolve on | 0 | 2049.1189006 | 3e-13 | +2.2e-3 | -0.033 |
| highs-ipm presolve off | 0 | 2049.2828041 | -4e-13 | +1.1e-3 | -0.180 |
Primal feasibility residual <= 7.7e-10 in all rows (scaled units small); artificial usage not shown here, see the JSON in the run artifact `ms-600018`.

MEASURED:
1. Pool B: two configurations (default presolve on, highs-ds presolve on) give a dual-feasible solution (max dual 0), primal = dual, and the lowest primal value 2043.0532992371. The same master with presolve off is higher (2043.0613898) with a positive dual. ipm with crossover is higher still (2049.1 and 2049.3).
2. Pool A: every simplex configuration gives the same value 2043.0566714892 with primal = dual to 1e-11 but a positive dual 2.26e-6 on a <= row. In scaled units that dual is 2.3e-15, far below the 1e-10 feasibility tolerance, so HiGHS regards it as zero. ipm with crossover returns a value 0.39 higher with a column at reduced cost -0.105 while reporting status 0 (optimal).
3. Therefore HiGHS status 0 does not certify an optimal master here: ipm results are clearly non-optimal at the stated tolerance, and for pool B the presolve-off simplex is non-optimal.
4. No configuration was found that is dual-feasible with primal = dual for pool A at a value other than 2043.0566714892. Whether 2043.0566714892 is the true optimum of master A is NOT established by this test: a positive dual means the dual objective is not a proof of a lower bound. Both the value agreement across 4 simplex configurations and the positive dual are measured.
INTERP / HYP (untested): tolerances are applied to costs scaled by 1.03e-9, so a scaled infeasibility of 2e-15 maps to dual errors of 2e-6 in original units; multiplied by capacities of the pool this can move the objective by about the observed 3e-3. The test did not compute that product; it is a hypothesis. A scale-free formulation (for example, scaling costs to 1e-3 instead of 1/max cost, or tolerances relative to scale) would test it, but it is a solver-setting change and not started.
UNMEASURED: the true optimum of master A; behaviour on other seeds; whether the C1b clipped bound is tight for pool A.
Status: check opt-in, default v2, C1 and C1b not merged (they need more seeds first, per the user), 600018 OPEN, 800024 and 900027 not run.
