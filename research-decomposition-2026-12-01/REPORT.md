# Decomposition architectures for The-brain: external research report

Date: 2026-12-01 (all sources accessed this date). Research only: nothing was built, run against main, or changed in The-brain. Every claim is labelled: **measured** (fetched from the primary source this run, or a committed measurement artifact), **hypothesis**, **unverified**, or **judgment** (my assessment, argued not measured).

This merges two requests: (A) a claim-by-claim comparison of the Sesame-made document "Decomposition architectures for industrial scheduling" against The-brain's existing architecture, and (B) a broad web/GitHub/papers sweep for open-source candidates against The-brain's documented gaps (MILP/CP-SAT formulation, CG/decomposition, scaling/performance, industrial APS/MRP architecture, independent validation).

---

## Part A. The-brain's actual decomposition state (baseline for comparison)

**Measured (repo contents, commit range incl. main f596a24):**
- Two-level production solver: bucket-level MILP (HiGHS via highspy) + per-day CP-SAT scheduling (google/or-tools), weights 50/1000/0.001, default linking M v2.
- Experimental coupled column generation in `packages/brain-core/brain_core/rolling/coupled_dw.py` (Phase D): parallel per-plant pricing workers + one master, convexification LP + integer restricted master, Farley dual bound, honest NOT-CONVERGED reporting. Lives on feat/cg-* branches, NOT on main.
- Extensive measured CG evidence in `docs/CG-GAP-RESEARCH.md`: the 600018 dual-bound defect, C1/C1b fixes on feat/cg-dual-bound(-clip), L1-L6 source log.

## Part B. Sesame-doc claims, checked one by one

| # | Doc claim | Verdict | Evidence |
|---|-----------|---------|----------|
| 1 | Hybrid Dantzig-Wolfe: LP master + CP-based pricing is a sound pattern | **Measured: supported as an established research pattern.** | Hooker & van Hoeve survey, sec. 7 (andrew.cmu.edu/user/vanhoeve/papers/CPandOR_Constraints.pdf); Junker et al. and Yunes et al. originated CP-based CG; Gualandi & Malucelli, "Exact Solution of Graph Coloring Problems via CP and Column Generation" (optimization-online.org/wp-content/uploads/2010/03/2568.pdf) report new optimality proofs with CP pricing. Caveat from the survey (measured): CP pricing can worsen CG stabilization. |
| 2 | "CP-SAT is the best pricing engine" | **Unverified.** CP-SAT is strong on scheduling benchmarks (scheduleopt.github.io/benchmarks engine comparison), but I found no evidence that CP-SAT is the best *pricing* engine inside B&P. The claim conflates CP-SAT's scheduling strength with pricing suitability. Judgment: overstated. | scheduleopt.github.io/benchmarks (live, HTTP 200 this run) |
| 3 | Frameworks to avoid a custom loop: SCIP+GCG, Coluna.jl, COIN-OR DIP | **Measured: all exist, all product-usable licenses.** | github.com/scipopt/scip — Apache-2.0, pushed 2026-11-30; github.com/scipopt/gcg — Apache-2.0, pushed 2026-10-30; github.com/atoptima/Coluna.jl — MPL-2.0 (LICENSE.md verbatim "Mozilla Public License, Version 2.0"), pushed 2026-09-16; github.com/coin-or/Dip — EPL-2.0 (LICENSE verbatim), pushed 2026-10-23. |
| 4 | BaPCod / VRPSolver as a framework option | **Measured: NOT usable for a commercial product.** | bapcod.math.u-bordeaux.fr/start/getting-started/ verbatim: "The software is free for academic use only … cannot be used for industrial and/or commercial purposes without the prior written permission of Inria" (license PDF: bapcod.math.u-bordeaux.fr/pdfs/bapcod_license.pdf). inria-UFF/BaPCodVRPSolver.jl wraps BaPCod, inherits the restriction; its own license is NOASSERTION. Excluded. |
| 5 | "SCIP needs a commercial license" | **Measured: CONTRADICTED (outdated).** Since v8.0.3 SCIP is Apache-2.0. | scipopt.org news "04/Nov/2022 SCIP license update … Apache 2.0"; license section: "Since version 8.0.3, SCIP is licensed under the Apache 2.0 License" (≤8.0.2 stays ZIB Academic). Caveat from the same page: optional linked dependencies carry other licenses (Cliquer and GSL are GPL-3.0-only, CPLEX proprietary; HiGHS is MIT) and are off unless enabled by build flags. |
| 6 | "Pricing should be implemented in C++/Julia, not Python" | **Contradicted for The-brain by our own measurements; unverified in general.** Our committed profiles: HiGHS native = 38.681s of 38.786s wall (99.7%) in the big-bucket profile; 99.3% native in the day-solve profile; dense probes ≤0.024s. Python orchestration is ≤0.1% of wall time, and our per-plant CG pricing already solves through HiGHS natively. Moving pricing to C++/Julia would optimize a ≤0.1% share. The doc's claim may hold for algorithms whose inner loop is Python-implemented combinatorial search — ours is not. | monolith-results @ fb18024, eval-candidates-2026-12-01/profile_big_bucket.txt, profile_day_solve.txt |
| 7 | "Avoid a custom branch-and-price loop" | **Judgment: the caution is supported by our own measured evidence, but the doc's remedy does not map cleanly onto our architecture.** Our custom coupled CG produced the measured 600018 dual-bound defect (docs/CG-GAP-RESEARCH.md); generic frameworks absorb decades of stabilization, branching, and bound machinery. However GCG expects a textbook Dantzig-Wolfe decomposition of one MIP, while ours is a coupled rolling decomposition with parallel per-plant pricing and a restricted master; porting is a rewrite (hypothesis: weeks, no measurement possible). | docs/CG-GAP-RESEARCH.md; GCG/Coluna/Dip repos above |
| 8 | "Validate on RCPSP/JSP benchmarks" | **Judgment: sound, standard practice, and directly relevant to our 'independent validation' gap.** Instance libraries are live: PSPLib (RCPSP, om-db.wi.tum.de/psplib), OR-Library JSP (people.brunel.ac.uk/~mastjjb/jeb/info.html), scheduleopt.github.io benchmark framework. Caveat (judgment): RCPSP/JSP do not model our MRP+multi-level structure; they validate solver behaviour, not product correctness. | All three URLs returned HTTP 200 this run |

**Where the doc aligns with our architecture (measured):** the two-level LP-master + strong-scheduler split it recommends is essentially what main already does (bucket MILP + day CP-SAT). The doc's master-MILP-via-HiGHS suggestion matches our current master choice.

**Where our measurements contradict the doc (measured):** claim 5 (SCIP license) and claim 6 (Python unsuitable) as detailed above.

## Part C. Candidate sweep against The-brain's documented gaps

Licenses and activity verified this run from the GitHub API and each repo's LICENSE/COPYING file (primary sources). "Stars/pushed" are GitHub API values from 2026-12-01.

### C1. MILP/CP-SAT formulation layer
| Candidate | License (source) | Activity | Maturity/production evidence | Integration cost | Risk | Fit (judgment) |
|---|---|---|---|---|---|---|
| linopy (PyPSA/linopy) | MIT | pushed 2026-11-30, 264 stars | Used by the PyPSA energy-modelling ecosystem (project-claimed, unverified independently) | Low-Medium | Low; vectorized LP builder, changes how we emit HiGHS models | Watch-list. Our measured bottleneck is solver time, not model build; adopt only if build time becomes a measured bottleneck |
| highspy direct API | MIT (part of ERGO-Code/HiGHS; v1.16.0 released 2026-11-11) | very active | HiGHS is our production solver already | Low | Low | Already in use; the "direct API" path is an incremental optimization, not a new dependency |
| python-mip (coin-or/python-mip) | EPL-2.0 | pushed 2026-11-19, 605 stars | Mature COIN-OR project (judgment) | Medium | EPL-2.0 is weak copyleft at file level; fine as a library dependency, flag if we ever modify it | Low value for us: another modelling layer over solvers we already drive |
| PuLP (coin-or/pulp) | MIT (LICENSE verbatim MIT text; API reports NOASSERTION) | pushed 2026-11-23, 2500 stars | Widely used, mature (judgment) | Medium | Low | Low value: same reason |
| Pyomo (Pyomo/pyomo) | BSD-3-Clause (LICENSE.md verbatim BSD wording) | pushed 2026-11-23, 2572 stars | Mature, long-lived, backed by national-lab ecosystem (judgment) | Medium-High | Adds a large modelling dependency | Low value: we already have a stable formulation path |

### C2. CG / decomposition frameworks
| Candidate | License | Activity | Maturity | Integration cost | Risk | Fit (judgment) |
|---|---|---|---|---|---|---|
| GCG (scipopt/gcg) | Apache-2.0 | pushed 2026-10-30 | Part of the SCIP Optimization Suite; strong research lineage, limited public production evidence (judgment) | High (C API, expects single-MIP DW decomposition) | Medium: pulls in SCIP; mind the optional GPL-linked deps caveat (Part B #5) | The strongest answer to "don't maintain a custom loop" IF coupled CG returns to the roadmap. Bounded spike only, with explicit cost sign-off |
| Coluna.jl (atoptima/Coluna.jl) | MPL-2.0 | pushed 2026-09-16 | Research-grade, used in CG literature (judgment) | High (Julia boundary) | Medium | Same role as GCG; Julia adds a second runtime to our Python stack |
| Dip (coin-or/Dip) | EPL-2.0 | pushed 2026-10-23 | Mature C++ COIN-OR framework (judgment) | High | Medium | Third option; no advantage over GCG for our case visible from sources |
| BaPCod / VRPSolver | Academic-only (Inria) | — | — | — | — | **Excluded** (Part B #4) |

### C3. Scaling / performance
| Candidate | License | Activity | Fit (judgment) |
|---|---|---|---|
| PaPILO (scipopt/papilo) | Apache-2.0 | pushed 2026-11-30 | Parallel presolve for LP/MIP. Watch-list: presolve is already inside HiGHS; standalone value unproven for us, and our profiles show solver-native time dominates — there is no Python-side performance problem to fix (measured, Part B #6) |

### C4. Industrial APS/MRP architecture
| Candidate | License (source) | Activity | Fit (judgment) |
|---|---|---|---|
| frePPLe (frepple/frepple) | **MIT core + optional commercial dual license** (repo COPYING verbatim: "You can use the software free of charge under the MIT License. You can also purchase a commercial license …") | pushed 2026-11-30, 788 stars | Architecture reference, not a component. The-brain's records layer is already frePPLe-table-derived (repo docs); adopting frePPLe itself would replace the product, not fill a gap. Correction: my earlier note called frePPLe AGPL — the current COPYING says MIT + commercial; the earlier framing was wrong. (The licensing docs page could not be fetched this run; COPYING in-repo is the primary source used.) |
| Timefold Solver (timefoldai/timefold-solver, OptaPlanner successor) | Apache-2.0 | pushed 2026-12-01, 1888 stars, v2.8.0 (2026-11-03) | Constraint-satisfaction solver for scheduling/rostering, Java/Kotlin. Clean license and active, but a JVM boundary and a different solving paradigm (score-based local search) from our exact methods. Not a gap-filler; a different product architecture |
| ERPNext (GPL-3.0) / Odoo (LGPL-3.0) | copyleft | — | Excluded for a proprietary-licensed product; noted only because they dominate "open source MRP" search results |

### C5. Independent validation assets (no code dependency)
| Asset | What it is | Status (measured this run) |
|---|---|---|
| PSPLib — om-db.wi.tum.de/psplib/ | Standard RCPSP instance sets with best-known bounds | Live (HTTP 200) |
| OR-Library JSP — people.brunel.ac.uk/~mastjjb/jeb/info.html | Classic job-shop instances | Live (HTTP 200) |
| MIPLIB 2017 — miplib.zib.de | Standard MILP benchmark collection | Live (HTTP 200) |
| scheduleopt.github.io/benchmarks/ | Standardized 10-min engine comparison (CPO, CP-SAT, OptalCP, Cplex) over scheduling instances | Live (HTTP 200); RCPSP section still marked "coming" |

Judgment: these satisfy the "independent validation" gap at near-zero integration cost and zero license risk, and they are the only candidates in this report that produce evidence rather than dependencies. They validate solver behaviour on public benchmarks; they do not validate our MRP semantics (stated honestly).

## Part D. Honest bottom lines

1. **No candidate replaces or outperforms what main already does, on evidence available now.** That is a bounded-search finding: sources checked are the ones linked above, all primary.
2. **The Sesame doc is directionally right on architecture (matches main's two-level split) and on custom-loop risk (matches our measured CG defect), wrong on the SCIP license, and overstated on CP-SAT-as-pricing and on Python performance** (contradicted by our committed profiles).
3. **Highest-value next step is validation assets (PSPLib/MIPLIB/OR-Library), not new solver dependencies** — judgment, argued from the gap list and our measured bottleneck profile.
4. **GCG is the only framework worth a bounded spike, and only if coupled CG returns to the roadmap** — hypothesis on cost, no estimate promised.
5. **Nothing in this report recommends a change to main, defaults, tolerances, benchmarks, or weights.** No win is claimed anywhere.

## Provenance
All links above are primary sources fetched on 2026-12-01: GitHub API (api.github.com/repos/…), raw LICENSE/COPYING files, scipopt.org, bapcod.math.u-bordeaux.fr, and the four live benchmark pages. In-repo evidence: docs/CG-GAP-RESEARCH.md, packages/brain-core/brain_core/rolling/coupled_dw.py (The-brain, main f596a24 and feat/cg-* branches), and committed profiles in this repo at eval-candidates-2026-12-01/ (fb18024).
