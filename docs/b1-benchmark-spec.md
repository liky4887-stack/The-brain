# B1 benchmark spec: accuracy of The-brain against proven optimal values

Status: APPROVED 7 Dec 2026 20:25 EET under the owner's delegation (voice note 20:23, "you decide", relayed by Main). Criteria in section 4 are FROZEN. No tuning on benchmark instances. Any change is a dated, disclosed amendment made before the run.
Scope: research and measurement only. Nothing in this spec changes the engine, its solver, its limits or its defaults.
Drafted by the research task agent. Not yet committed. Target path: docs/b1-benchmark-spec.md.

## 0. Verdict rules for how results are written

- The first line of every result: `BENCHMARK (constructed instances, proven or best-known reference), license <X>, reference status OPTIMAL | BEST-KNOWN`.
- Verdict first, then numbers, then a "Not tested" section.
- Never write "100% accurate". Allowed wording: "matched the proven optimum on N of M instances; maximum gap X% on the rest".
- Real-plant results (Wangsa, Z1 and others) are reported separately and never pooled with these.
- Rejections and dropped instances go to docs/real-data-rejections.md. Verdicts go to docs/real-data-verdicts.md (docs branch).
- Be honest about the nature of the data: these are CONSTRUCTED instances (generated or textbook, solved by exact methods). Their reference values are real published results. No real-plant dataset has a proven optimum, so no real-plant accuracy gap is measured here. No executed plant schedule exists in Z1, so accuracy against what a plant did is not measured either.

## 1. License rule

Accepted: MIT, Apache-2.0, BSD, CC0, CC BY 4.0.
Excluded: GPL, AGPL, CC BY-SA, NC, ND, and unlicensed material.
Exception: unlicensed TSPLIB (Heidelberg) is used for REFERENCE VALUES ONLY (facts), with no redistribution of instance files and a second source for every value.
Do not copy files or tables from GPL repositories (thomasWeise/jsspInstancesAndResults, dmorill/FJSSP_SDST_Instances). Do not use ScheduleOpt/benchmarks (CC BY-SA 4.0).
tamy0612/JSPLIB has no license (GitHub API license null): its optimum and bound values may be read as reference numbers only, each with a second source. Do not commit its files.
Do not commit downloaded instance files to any repo. CI downloads to a temporary directory, writes summaries, and discards the files.

## 2. Instance sets (fixed now, before any result)

All sizes below were taken from the source pages. Anything marked CONFIRM is checked by the section 5 tasks and recorded.

### Reference rule

An instance is OPTIMAL-reference only if two independent sources agree on the value, or a source marks it proven (lower bound equals upper bound). Otherwise it is BEST-KNOWN: it is scored but never used for the CORRECT or ACCURATE verdicts. If sources disagree, drop the instance and record it in docs/real-data-rejections.md. Do not choose after seeing engine results.

### Set A: asymmetric TSP (sequence-dependent changeover as a circuit)
- Source: TSPLIB, https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/atsp/atspindex.html. Reference page: https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/atsp/ATSP-BEST.html.
- License: none stated. Reference values only, second source required.
- Candidates (frozen list): br17, ftv33, ftv35, ftv38, ftv44, ftv47, ft53, ft70. Values read on the page for br17 = 39, ft53 = 6905, ft70 = 38673, ftv33 = 1286, ftv35 = 1473, ftv38 = 1530, ftv44 = 1613. The ftv47 value and the proven-optimal status of each instance must be read from the "optimal solutions for asymmetric TSPs" page (CONFIRM). Instances whose optimum is not proven there become BEST-KNOWN.
- Because the instance files are unlicensed, build each instance matrix inside the CI job in memory from the source file and do not commit it.

### Set B: single machine total weighted tardiness (weights and due dates)
- Source: OR-Library (J E Beasley), https://people.brunel.ac.uk/~mastjjb/jeb/orlib/wtinfo.html. License: MIT, stated at https://people.brunel.ac.uk/~mastjjb/jeb/orlib/legal.html.
- Mirror under MIT: https://github.com/cicirello/scheduling-benchmarks (directory wt).
- Instances: files wt40, wt50, wt100, 125 instances each (randomly generated per the page). Reference files: wtbest100a and wtbest100b (best known for n=100; some are improved by later work).
- B40 and B50 (250 instances): OPTIMAL-reference if two sources agree or a source marks them proven (CONFIRM against the literature: Crauwels, Potts and Van Wassenhove 1998, INFORMS Journal on Computing 10, 341-350). The page itself does not state "optimal" for n=40 and 50, so until confirmed they are BEST-KNOWN.
- B100 (125 instances): BEST-KNOWN. Use wtbest100b as the reference and report wtbest100a too.

### Set C: weighted tardiness with sequence-dependent setups (single machine)
- Source: https://www.cicirello.org/datasets/wtsds/ and https://github.com/cicirello/scheduling-benchmarks (directory wtsds). License: MIT.
- Instances: all 120 (40 loose, 40 medium, 40 tight due dates), 60 jobs each. Reference: best known solutions (not proven). BEST-KNOWN only.

### Set D: job shop, makespan
- Source: OR-Library jobshop1, https://people.brunel.ac.uk/~mastjjb/jeb/orlib/jobshopinfo.html. License: MIT (legal page above). 82 instances per the page.
- Instances (frozen list): ft06, ft10, ft20; la01 to la40; abz5 to abz9; orb01 to orb10. That is 3 + 40 + 5 + 10 = 58 instances. D-small (OPTIMAL if proven by two sources): ft06, ft10, la01 to la15, orb01 to orb10. All others in the list are scored and use OPTIMAL or BEST-KNOWN per the reference rule. swv and ta (Taillard, generator code in OR-Library jobshop2) are scored as BEST-KNOWN only and are not part of any verdict.
- Reference values: tamy0612/JSPLIB instances.json (fields optimum, or bounds.upper and bounds.lower). No license: reference numbers only. Second source for each value: the original paper table or the OR-Library data header. Do not use thomasWeise/jsspInstancesAndResults (GPL-3.0).

### Set E: flexible job shop, makespan
- Source: https://github.com/SchedulingLab/fjsp-instances. License: MIT (GitHub API). Its README warns "Data may not be accurate, refer to the original paper": every instance is checked against its original paper (dimension, number of operations, one value).
- Instances (frozen): Brandimarte mk01 to mk15 (15); Hurink edata la01 to la40, rdata la01 to la40, vdata la01 to la40 (120). Total 135.
- Reference bounds: the README says bounds come from Behnke and Geiger (2012) and Schutt, Feydy and Stuckey (2013). ScheduleOpt FJSPLib bounds are CC BY-SA and are not used. An instance is OPTIMAL only if lower bound equals upper bound in the accepted sources, else BEST-KNOWN.

### Set F: capacitated lot sizing with setups
- Sources: https://lemoine-or.github.io/LotSizingDataModel.Benchmarks/portal/index.html (GitHub API license NOASSERTION, page says "Other"); https://suerie.de/testsets.html; https://data.mendeley.com/datasets/tm5kj48jfg/1 (license not read).
- NOT RUN until each license is verified as accepted (task 5.e). If a license cannot be verified as accepted, record F as NOT-TESTED-LICENSE in docs/real-data-rejections.md and move on. Do not swap in another set.

## 3. What each set covers and what it cannot

- A: circuit formulation for sequence-dependent changeovers. No due dates.
- B, C: due-date weights; C adds sequence-dependent setups. One machine only.
- D, E: machine capacity, precedence, eligibility. No sequence-dependent changeovers.
- F: setups and capacity in lot sizing.
- None covers: shared crane or tooling across machines, stock coupling, food-specific constraints (cleaning, shelf life), stochastic durations, coupled shared pools across plants, accuracy versus real execution.

## 4. Run spec (FROZEN)

### 4.1 Settings
- One run per instance. Same solver settings for every instance in a family. Two time-limit tiers reported separately: 60 s and 600 s. 8 workers, fixed seed (record the value). The engine settings are exactly those on main. No tuning on any benchmark instance. Record the engine commit SHA, solver version and the settings in the result file.

### 4.2 Independent validator (written and committed BEFORE the run, separate from the engine code)
- Recomputes the objective from the returned schedule or tour and checks every hard constraint that applies to the family: precedence, machine capacity (no overlap), eligibility, circuit validity (each node once, one cycle), release and due date semantics.
- A result FAILS if the schedule is invalid, or the validator objective differs from the engine's reported objective.
- Unit-test the validator on the known optimal solutions of ft06 and one ATSP instance before use.

### 4.3 Metrics per instance
Validator objective, reference value and its status, gap = (objective minus reference) divided by reference (all families here are minimization), the engine's reported lower bound and its gap to the objective, solver status (OPTIMAL, FEASIBLE, TIMEOUT), and time to best solution.

### 4.4 Criteria (fixed before any number is seen)

CORRECT (formulation), evaluated per family A, B, C, D, E, on all instances in the family:
- Zero invalid schedules; AND zero instances where the validated objective is BELOW an OPTIMAL-reference value; AND the engine's reported lower bound never exceeds an OPTIMAL-reference value.
- Any single violation = KILL for that family, reported with the instance name. A result below a proven optimum is impossible and means a validator or formulation bug.

ACCURATE, at the 600 s tier, on OPTIMAL-reference instances only, for these families: A (all confirmed-optimal ATSP), B40 and B50 (those confirmed OPTIMAL), D-small (those confirmed OPTIMAL):
- CONFIRM: match rate (gap exactly 0) is at least 95% on each of these families AND the maximum gap is at most 1%.
- KILL: the median gap is above 1% OR the match rate is below 80% on any of these families.
- Anything else = UNDECIDED.

ANYTIME and BEST-KNOWN: at both tiers, and for all BEST-KNOWN instances (B100, C, D beyond D-small, E, swv, ta), report median, 90th percentile and maximum gap. No verdict, because the reference can be beaten and the result depends on the time limit.

Power note, to be printed: A has about 8 instances, so 95% means all of them; B40 and B50 have up to 250; D-small about 25. Small sets give coarse results.

### 4.5 Always write out, in "Not tested"
Shared crane or tooling across machines, stock coupling, food constraints, stochastic durations, real plant accuracy against execution, other time limits and worker counts, instance classes outside sections 2 and 3, set F if not run.

### 4.6 Decision-grade output requirement (a product requirement, measured here, not tested)
Every returned plan should carry: validator status, objective, lower bound, gap and solver status (OPTIMAL, FEASIBLE with gap, TIMEOUT). A plan with TIMEOUT or a gap above a chosen threshold must be flagged and never presented as optimal. B1 only reports whether the engine already provides these fields (yes or no per field).

## 5. Tasks for the repos agent (research-only CI, no committing of downloaded instance files, summaries only)

Run these first and write one JSON per task under a summaries branch or CI artifact. Stop on any license result that is not accepted and record it.

- 5.a OR-Library: download jobshop1, wt40, wt50, wt100, wtbest100a, wtbest100b from the OR-Library pages above. Confirm the number of instances and format of each file. Report whether optimal or upper-bound values are in the files or only in the documents. Write a JSON of instance name, size and reference value and status. Record the exact URLs used and file md5s.
- 5.b cicirello/scheduling-benchmarks: confirm the repository LICENSE file is MIT and that each directory (wt, wtsds) has a README license note. List the wtsds instances and best-known values. Record md5s.
- 5.c JSPLIB and fjsp-instances: read tamy0612/JSPLIB instances.json and SchedulingLab/fjsp-instances instances.json. Extract optimum or bounds per instance for the frozen lists in sections 2.D and 2.E. For every instance used in B1, find a second source (paper table or a second repository under an accepted license), record both values and log any disagreement. Do not copy GPL repositories.
- 5.d TSPLIB ATSP: fetch the ATSP optimal-solutions page and list which instances in the frozen set A list have a proven optimum, with the value. Record that the license is unstated and that files are not redistributed. Add the ftv47 value from the page.
- 5.e Lot sizing: read the LICENSE file of lemoine-or/LotSizingDataModel.Benchmarks and the Mendeley GLSP record license (if Mendeley is reachable). Record the result. Set F runs only if the license is accepted.
- 5.f Engine mapping: report which engine entry point and constraint types the Z1 harness uses (circuit, intervals, no-overlap, cumulative, other) and which of A to E each maps to on the engine side. If a family has no engine path, record it as NOT-APPLICABLE and do not adapt the engine.
- 5.g Validator: write and test the independent validator (section 4.2) and commit it before any B1 run, with its unit tests.
- 5.h Reference table: write the final table of instance, family, reference value, status (OPTIMAL or BEST-KNOWN), sources and license, and commit it before the run. Freeze it. After that, no reference may change.

## 6. Run order

1. Section 5 tasks a to h. Commit the validator, tests and the frozen reference table.
2. Run B1 in CI at the 60 s tier, then at the 600 s tier. Same engine commit for both.
3. Write results to docs/real-data-verdicts.md. Write rejected or dropped instances to docs/real-data-rejections.md.
4. Report to Main: verdict first, then numbers, then Not tested.

## 7. Sources read (this research)

- OR-Library legal and data pages: https://people.brunel.ac.uk/~mastjjb/jeb/orlib/legal.html, https://people.brunel.ac.uk/~mastjjb/jeb/orlib/wtinfo.html, https://people.brunel.ac.uk/~mastjjb/jeb/orlib/jobshopinfo.html
- https://github.com/tamy0612/JSPLIB (no license in GitHub API)
- https://github.com/SchedulingLab/fjsp-instances (MIT)
- https://github.com/cicirello/scheduling-benchmarks (MIT), https://www.cicirello.org/datasets/wtsds/ (MIT per page)
- TSPLIB: https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/, https://comopt.ifi.uni-heidelberg.de/software/TSPLIB95/atsp/ATSP-BEST.html
- Lot sizing: https://lemoine-or.github.io/LotSizingDataModel.Benchmarks/portal/index.html, https://suerie.de/testsets.html, https://data.mendeley.com/datasets/tm5kj48jfg/1
- Excluded: https://github.com/ScheduleOpt/benchmarks (CC BY-SA 4.0), https://github.com/thomasWeise/jsspInstancesAndResults (GPL-3.0), https://github.com/dmorill/FJSSP_SDST_Instances (GPL-3.0)
- Software with accepted licenses usable as independent cross-solvers: Google OR-Tools (Apache-2.0), PyJobShop (MIT), job_shop_lib (MIT).
