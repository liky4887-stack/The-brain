# Pre-registered protocol: public-benchmark validation (2026-12-01)

Status: PRE-REGISTERED. Committed and pushed before any solver run of this bench. Any deviation found later is reported as a deviation, not edited away.

## 1. Scope and isolation

- Measurement only, on this isolated branch `bench/public-benchmarks-2026-12-01`. NEVER merged to main.
- No solver, default, tolerance, weight, or benchmark change anywhere in the product. The only new code is the thin benchmark adapter and the independent checkers under `bench/public-2026-12-01/`.
- No spend, no accounts, no contacting anyone. GCG and every other framework from the research report stay deferred.
- Branch name `bench/**` triggers no CI (only main, fix/**, feat/**, docs/** do). This branch produces measurement artifacts, not merge candidates.

## 2. Instance-set license/terms verdicts (checked 2026-12-01, primary sources)

| Set | Verdict | Evidence |
|---|---|---|
| OR-Library (JSP `jobshop1.txt`) | INCLUDE | people.brunel.ac.uk/~mastjjb/jeb/orlib/legal.html: "All of the material available from OR-Library is freely available for use. As such the MIT licence, reproduced below, applies" (full MIT text on that page). |
| PSPLib (RCPSP j30/j60) | INCLUDE, evaluation use only | om-db.wi.tum.de/psplib/library.php: "The data sets may be used for the evaluation of solution procedures … Researchers may download the benchmark sets to evaluate their algorithms". No redistribution right is granted, so instance files are NOT committed to git; only their SHA256 hashes and the results are committed. |
| MIPLIB 2017 | SKIP, terms unclear | Bounded search of miplib.zib.de pages (main/About, Download, FAQ, History, News, Help, Imprint) found no license or terms-of-use grant for the instance data (footer: "© by Zuse Institute Berlin"). A GitHub search surfaced only third-party mirrors, which do not license the official set. Per the task gate ("if terms unclear, flag and skip that set") MIPLIB is skipped and flagged. Consequence, stated honestly: the HiGHS/scipy-milp solve path has NO licensed benchmark vehicle in this round; only the CP-SAT path is measured. This is a no-impact finding for HiGHS, not a result. |

## 3. Data inventory (downloaded 2026-12-01; SHA256 recorded here, files NOT committed)

| File | SHA256 | Source URL |
|---|---|---|
| j30.sm.tgz | c18202a56588e3cdf3c1aebc5fa59d06b22ee634c74ddf554b6df6bc100044ff | om-db.wi.tum.de/psplib/download_dataset.php?set=j30&mode=sm&format=tgz |
| j60.sm.tgz | 45e5e13393bf925466f57dc3beb757e221faf107695f134cebd78fa4848d7f6f | om-db.wi.tum.de/psplib/download_dataset.php?set=j60&mode=sm&format=tgz |
| j30opt.csv (optima) | 9036456d909d5d2102975c13dd6fe36fe503b3ed1df5b91fa652aa7dc9648ee3 | om-db.wi.tum.de/psplib/download_solution.php?set=j30&mode=sm&type=opt |
| j60lb.csv (lower bounds) | a4107cb3cfc23ecc7880ab2324b94b060e28721f4d62b12f3de44b05c292c528 | om-db.wi.tum.de/psplib/download_solution.php?set=j60&mode=sm&type=lb |
| j60hrs.csv (best-known UB, heuristic) | 20d9a9ef4525bf7c50d34895a4b9b4f89f2a4dcf5fec4b31fab03fa8a31b6d1e | om-db.wi.tum.de/psplib/download_solution.php?set=j60&mode=sm&type=hrs |
| jobshop1.txt | 7f36d103332f94cfdeb76358e40927a57cfa7a426ebeaabd4de666350c69f028 | people.brunel.ac.uk/~mastjjb/jeb/orlib/files/jobshop1.txt |
| jsplib-instances.json (JSP optima, SECONDARY) | 4abd54035bc7762ec96b81527f49ca372031466911408d66ff12762fe7882c97 | raw.githubusercontent.com/tamy0612/JSPLIB/master/instances.json |

## 4. Pinned instance list and reference values

### RCPSP, PSPLib j30 (10 instances) — optima from j30opt.csv (primary)
j301_1=43, j301_2=47, j301_3=47, j301_4=62, j301_5=39, j301_6=48, j301_7=60, j301_8=53, j301_9=49, j301_10=45

### RCPSP, PSPLib j60 (5 instances) — LB from j60lb.csv, best-known UB from j60hrs.csv (both primary; UB is heuristic, Kolisch/Drexl 1996, labelled heuristic not proven optimal)
j601_1: LB=77 UB=77; j601_2: LB=68 UB=68; j601_3: LB=68 UB=68; j601_4: LB=91 UB=91; j601_5: LB=73 UB=73

### JSP, OR-Library (6 instances) — OR-Library's file carries NO best-known values (stated); optima below are from the SECONDARY aggregator jsplib-instances.json (labelled secondary wherever used)
ft06=55 (6x6), ft10=930 (10x10), la01=666 (10x5), la02=655 (10x5), la16=945 (10x10), orb01=1059 (10x10)

## 5. Environment (exact pins from config/ci-requirements.txt @ f596a24)

- Python 3.10.12 (system), fresh venv at /tmp/bench/venv
- numpy==2.2.6, scipy==1.15.3, ortools==9.12.4544, highspy==1.9.0 (installed and import-verified)
- Machine: this bench box — 2 vCPU x86_64, ~1 GB RAM; /proc/cpuinfo model captured into results at run time.

## 6. Solver settings (adapter-pinned, NOT product defaults)

CP-SAT via ortools 9.12.4544, identical settings for every instance:
- num_workers = 1 (determinism-of-search choice; the box has 2 cores; The-brain itself leaves num_workers unset/auto — this is an adapter choice for reproducibility, not a product default change)
- random_seed = 42
- max_time_in_seconds = 60 per instance (wall limit)
- no solution hints, no assumptions, default search parameters otherwise
Note (measured earlier, monolith-results fb18024): CP-SAT results are not bit-reproducible across runs even on identical code due to tie-breaking; this bench reports each run as one sample, never as a proven reproducible value.

## 7. Metrics per instance row

- family (rcpsp-j30 / rcpsp-j60 / jsp-orlib), instance, size (jobs/machines or jobs/resources)
- class: public-benchmark (never compared with synthetic or real-derived classes)
- solver status (OPTIMAL / FEASIBLE / UNKNOWN), objective (makespan), solver best bound (CP-SAT BestObjectiveBound), wall time s
- gap_to_bound = (objective - bound) / max(1, bound)
- deviation vs reference = (objective - reference) / reference, reference = optimum (j30, JSP) or best-known UB (j60, labelled heuristic)
- adapter SHA (git commit of this branch at run time), seed=42, limit=60 s, machine id, num_workers=1
- limit/UNKNOWN exits are reported as "not proven within limit"; every run row is reported, none dropped.

## 8. Independent checkers (separate scripts, no solver imports)

- `rcpsp_check.py`: re-parses the raw .sm file, takes the solution JSON (job start times), verifies precedence relations and renewable-resource capacity at every time unit, recomputes the makespan, and requires it to equal the solver-reported objective exactly.
- `jsp_check.py`: re-parses the raw jobshop1.txt instance block, verifies each job's operation order, no overlap on any machine, recomputes the makespan, requires equality with the reported objective.
- Any mismatch or unverifiable claim is a FAILED row and is reported, never hidden.

## 9. Deliverables and reporting

- `results/` on this branch: per-instance raw JSON + solver log excerpts, checker verdicts, SHA256SUMS over everything.
- Results mirrored to the monolith-results branch (evidence store) after commit here.
- ONE complete report to the parent at the end; main-CI failures (unrelated to this branch) would be reported immediately.

## 10. Labels and honesty rules

- Every claim labelled measured / hypothesis / unverified / judgment.
- JSP reference values are SECONDARY (aggregator); PSPLib j30 values are primary optima; j60 UBs are heuristic best-knowns, not proven optima.
- No-impact and not-measurable findings are stated as such (HiGHS path this round: no licensed vehicle).
- MODEL003 "224" figure, where mentioned: written as "224, conditional on unit = days, unverified" per owner instruction. Checked this run: the results artifact (monolith-results synth-v2-results/tablets-full-run-mv2-2026-12-01/MODEL003-0.3.json) names the AGE field `raw_check.fifo_max_age_days` (P015 = 224), so the age is labelled days inside our own artifact; the shelf-life LIMIT field (`raw_check.shelflife_fields` = AFFINE_LINEAR, 50) carries no unit; the Mendeley source dataset page (data.mendeley.com/datasets/wt4s58xwj3/5, CC BY 4.0, fetched this run) describes the sheets but states no unit. Unit remains unverified.

## 11. Reproduce

```
python3 -m venv venv && venv/bin/pip install numpy==2.2.6 scipy==1.15.3 ortools==9.12.4544 highspy==1.9.0
# download the seven data files from the URLs in section 3, verify against the SHA256 there
venv/bin/python bench/public-2026-12-01/rcpsp_solve.py --data <dir>   # per-instance JSON to results/
venv/bin/python bench/public-2026-12-01/jsp_solve.py --data <dir>
venv/bin/python bench/public-2026-12-01/rcpsp_check.py --data <dir>   # independent verification
venv/bin/python bench/public-2026-12-01/jsp_check.py --data <dir>
```
