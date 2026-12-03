# SYNTHETIC BENCHMARK size test (PROPOSAL, nothing downloaded, nothing run)
Line one label: SYNTHETIC BENCHMARK. Not real plant data. Setup times are random numbers. This is NOT evidence on the 26.6% changeover claim. It only tests how the engine behaves in time and quality as the number of jobs grows.

## Source (only one passes)
DNWFFSP-SDST, Sadki and Aqil, https://data.mendeley.com/datasets/8kkj2n43kg/1 (DOI 10.17632/8kkj2n43kg.1). Licence read live from the Mendeley public API: CC BY 4.0. 96 instances, n in {40,80,...,320} jobs, F in {4..7} factories, g in {5,6,7} stages, 3 to 5 unrelated parallel machines per stage. Processing times U{10..49}, setup times U{5..25} (page-stated: generated, uniform random). Eight zips, Instances_n40.zip ... Instances_n320.zip (n120 = 2.87 MB, n160 = 4.59 MB, n200 = 6.69 MB, from the API file list).
File format read on 3 Dec 2026 from Instances_n40.zip (sha256 cbd6041988617e156562e7577328898ec41487459dae0144c90506b5423d1d43): per instance params.csv, P_stageK.csv (machine x job), S_stageK.csv (job x job, one per stage), d_minus_Fk.csv / d_plus_Fk.csv (job-level, per factory), initial populations. 12 instances in the n40 zip.

## Limits of this set (stated now)
- Maximum 320 jobs. The 1000-job end of the owner's range is not covered by any verified source. If wanted, it needs a generator written by us (a separate labelled synthetic set, same random rules, declared before use).
- The problem is a distributed no-wait flexible flow shop. The engine plans one stage per run. So the test uses a reduction (below), and the results say nothing on the original problem's objective.

## Reduction (written before any run)
1. One instance per size n = 40, 80, 160, 320 (the folder 40x4x5 for n40; F only changes delivery-window files and g the number of stages, neither is used by the stage-1 reduction), stage 1, factory 1's first machine only. Unrelated-machine times are not representable (the engine has one duration per item), so a single machine avoids any averaging.
2. Items = the jobs assigned to that machine in the data (if the data has no per-machine assignment, all n jobs; this is read from the files and written in the report). One item per job, one demand line of 1 unit.
3. Duration per unit = the dataset's processing time for that job on that machine (minutes, 1 unit of the dataset = 1 minute: HYPOTHESIS, the data has no unit). Setup = the dataset's stage-1 job x job matrix (one matrix per stage, shared by the stage's machines; asymmetric; nonzero diagonal not used by the engine; same unit). Missing pairs are not filled.
4. Horizon and due dates are not in the stage data. Declared now, not tuned: horizon 10 days, every demand due on day 10; day capacity set so that the load ratio (sum of processing time / (10 days x capacity)) equals 0.6 and, in a second pass, 0.9. Capacity is the only free parameter and it is a HYPOTHESIS, which is why two loads are run.
5. Setup between consecutive jobs only; the engine charges no setup before a day's first job and none from a job to itself.

## Load-ratio gate (before any result is read)
Report required processing minutes / capacity minutes per instance. Include the setup minutes of an index-order sequence as a second ratio. If ratio including index-order setup is above 1.0, the run is shown but not used for a quality reading.

## Runs and metrics
- Engine defaults, no change in solver, weights or tolerances. Time limits declared before the run: bucket 30 s, sequence 8 s (as BSH/KIT), plus a second pass with 120 s sequence limit on the largest size only, reported as a labelled sensitivity.
- Metrics (MEASURED): wall time, engine status and gap, jobs scheduled, capacity violations by an independent checker, setup minutes in plan vs index order vs mean of 200 seeded random orders, final shortfall with its cause (load, time limit, engine) separated.
- Scale curve: wall time and plan quality vs n = 40, 80, 160, 320 (scope of the first step: n40 only; larger n only on the owner's later word). No claim beyond 320.
- Report opens with the label and the line "not evidence on the 26.6% claim".

## CP-SAT comparison (optional)
OR-Tools CP-SAT is free (Apache-2.0; to be confirmed on its live page before use). Same reduced single-machine instance, same time limit as the engine's total, 2 workers (2 CPUs here), sequence-dependent setup as circuit constraint. Report its setup minutes and whether it proves optimality. Runs only after the owner's go; no paid solver, no Hexaly.

## Compute
Free only: 2 CPUs on this box, one run at a time for timing runs (concurrent runs would distort time limits). Rough budget: 4 sizes x 2 loads x about 1 to 3 minutes.

## Amendment 1 (chosen AFTER reading the n40 files, 3 Dec 2026, post-hoc; the original scenario below stays the primary one)
Reason: item 4 invented a due day. The files hold d_minus_F1.csv / d_plus_F1.csv per job. What they mean is NOT confirmed: params.csv and the Mendeley description call them "delivery windows" (generated with delta- = 0.55, delta+ = 0.75) but the files themselves do not say so, and their unit is not stated. Scenario B (SENSITIVITY, run next to the original, never instead of it): due = d_minus of factory 1 for each job, in the same assumed unit (minutes, HYPOTHESIS), horizon = ceil(max due / day capacity) days. Capacity is still not in the data and stays a declared hypothesis (load 0.6 and 0.9). If d_minus turns out not to be a due date, scenario B is meaningless and only the original scenario A counts.
Scope: n40 (instance 40x4x5) only, scenario A and B, loads 0.6 and 0.9 = 4 runs plus the gate, nothing larger until the owner says so.

## Before the owner's go
The n40 zip is downloaded (format check only). Nothing is run until the owner gives his own word.
