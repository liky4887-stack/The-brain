# Head-to-head benchmark protocol: The-brain vs open baselines

Status: PROTOCOL ONLY. Nothing in this file has been run. Written before any result exists. Pinned inputs are committed with it (instances.json, env.json, runorder.json). After the owner approves it, the harness code is committed and its SHA recorded BEFORE the first run. After that this file changes only through a dated "Amendments" section at the bottom; old text is never edited.

All data is SYNTHETIC. No spend, no accounts, no external keys. No solver, weight, limit or default of the product is changed: the product is called as it is.

## 1. Question
On the same synthetic instances, with the same wall-clock budget, the same machine and the same judge, how does the product's pipeline compare with plain open solvers on a plain formulation of the same problem?

## 2. Who is in, who is out
In (open, free, runnable here):
- A: The-brain `solve_window` with product defaults (weights 50/1000/0.001, linking M v2, engine-default sequencing workers).
- A-w1: same call, `seq_num_workers=1` passed as a parameter. Extra row for repeatability only. It is not a default change.
- B1: plain HiGHS through `highspy` 1.9.0 on the baseline formulation F (section 4).
- B1s: the same formulation F through `scipy.optimize.milp`, which runs the HiGHS bundled in scipy 1.15.3. This row exists because the product path uses the scipy-bundled HiGHS, not highspy 1.9.0, so B1 alone mixes two effects (solver version and our layers).
- B2: plain CP-SAT, `ortools` 9.12.4544, on the same formulation F.
Out: closed competitors (e.g. Makkook, commercial APS products). They cannot be benchmarked: no access to the software, their terms bar it or we hold no licence, and marketing numbers are not measurements. No competitor figure from any website, video or deck is used or compared. This protocol says nothing about them.

## 3. Pinned inputs (committed with this file)
- Environment (env.json, measured now): highspy 1.9.0, ortools 9.12.4544, scipy 1.15.3, numpy 2.2.6, Python 3.10.12, Linux x86_64, 2 vCPU (Intel Xeon), 1982 MB RAM. The run records the same JSON again and aborts if any version differs.
- Instances (instances.json, 25 SYNTHETIC factories from `generate_fnb_factory`, families DAIRY+BAKERY, each with a content digest; regeneration must reproduce every digest or the run aborts):
  - Class S: seeds 101-110; 2 lines, 12 SKUs, 6 days, utilisation 0.5, 4 raw materials.
  - Class M: seeds 201-210; 4 lines, 30 SKUs, 7 days, utilisation 0.65, 8 raw materials.
  - Class L: seeds 301-305; 6 lines, 60 SKUs, 7 days, utilisation 0.8, 12 raw materials.
  - Capacity per line-day: 1440 min (the generator's value, recorded per instance).
- Wall budget per run, same for every system: S 30 s, M 120 s, L 300 s. System A splits its budget bucket 80 % / sequencing 20 % (the 20 s / 5 s ratio used so far). Baselines get the whole budget for one solve. Model build time counts inside the budget for every system.
- Seeds: solver random seed 1 for HiGHS and CP-SAT. System A uses its engine defaults and records them. Instance seeds as above.
- Repetitions: class S is run 3 times per system (variance), M and L once.
- Run order: runorder.json (225 runs: 5 systems x 25 instances, class S three times, shuffle seed 20261201), interleaved across systems so that machine drift hits all systems alike. One run at a time, each in a fresh process, hard kill at budget + 30 s. Status "killed" is recorded, never retried silently.
- Threads: solver thread settings are set explicitly and written into every row. Primary class: every system gets the 2 threads the machine has. Where the product's own stages choose their own threading, that is recorded as found, not changed.
- Estimated total wall time (ESTIMATE, upper bound, solves can stop earlier): 3,600 s per system x 5 systems = about 5 hours.

## 4. Baseline formulation F (the "plain layers-off" model)
Written here, before code, from the factory records only: no linking-M tuning, no decomposition into bucket then sequencing, no column generation, no product code.
- Data: eligible (SKU, line) pairs and minutes per unit, setup states and the sequence-dependent changeover matrix per line, demands with due day, opening stock, capacity C per line-day.
- Variables: quantity q[k,l,d] >= 0; run indicator y[k,l,d]; stock and backlog per SKU and day from the cumulative walk; sequence and changeover minutes within each line-day (circuit constraints in CP-SAT, an MTZ-style ordering in the MIP).
- Constraints: line-day minutes (production + sequence-dependent changeover) <= C; eligibility; q <= big-M * y with the tightest M derivable from C and the rate; demand covered FIFO by due day through the stock walk.
- Objective: the product's default terms and weights, read from `DEFAULT_WEIGHTS` at run time and recorded: setup count x 50, late unit-days x 1000, early unit-days x 0.001, energy x 0.001. The same formula for all baselines.
- Known differences from the product (stated, not hidden): the product splits quantities into several lots per line-day and a baseline makes at most one lot per (SKU, line, day); the product's sequencing stage is exact per day, the baselines sequence inside the one model. F is our own writing, so it can carry our own bias; mitigations are in section 8.

## 5. The judge (same for all systems)
Every system returns lots (line, day, SKU, quantity, sequence position). Each result is judged by two code paths that do not use the solver being judged:
1. `validate_window_plan` (the product's independent validator) and the independent replay in `planlab/replay.py`.
2. Verdict first: a plan with validator findings is INVALID for that run. It stays in the table with its raw status and does not count as a plan.
Common scale: the validator's `proxy_cost` at default weights, whatever weights the system optimised.

## 6. Metrics and decision rules (fixed now)
Primary, per instance: (1) valid or invalid; (2) among valid plans, `proxy_cost`, lower is better.
Secondary: units late at the end, setups, changeover minutes, backlog unit-days, wall seconds at termination, peak memory (ru_maxrss), solver status string verbatim, solver-reported gap (shown, labelled unverified, never used as proof), thread settings.
Time to first valid plan: reported only where the solver exposes it (CP-SAT callback, highspy callback). It is "not measured" for B1s and A, and is never compared across systems.
Rules:
- A tie is a relative `proxy_cost` difference <= 1e-4. An invalid plan or no plan loses to any valid plan. Two invalid results tie.
- Results are reported per class (S, M, L) and per system, as paired win / tie / loss counts plus the full per-instance table. No pooling across classes, no averages across classes, no cross-class ranking.
- Median and worst case are reported per class. Class S repeats are shown as spread, not averaged away.
- "Better" is only ever about the judged result under this budget. It is never "optimal", "proven" or "best possible". A limit exit is "not proven within the limit".
- Every outcome is reported, including ones where the product loses.

## 7. Raw logs
Per run, saved to the branch: the full solver log, the system's returned status, the raw lots as JSON, the validator output, thread settings, peak memory, wall time, the SHA of the harness and of the product code, the instance digest and the environment JSON. Result tables are generated from these files only. No number appears in a report that is not traceable to a raw file.

## 8. Threats to validity and how they are handled
- Authorship bias: the baselines are our code. Mitigation: formulation F is fixed in this file before code; the same formulation text feeds all three baselines; harness and model code are committed before the first run; the judge is independent of every solver; if a baseline is later found wrong or weak, the fix is an amendment, that system is rerun in full, and BOTH result sets are reported.
- Version confound: B1 vs B1s separates the highspy version from the product's layers.
- Tuning after the fact: instances, budgets, seeds, order, tie rule and metrics are pinned here and cannot change after the first run except by a dated amendment that is reported with its reason.
- Machine noise: 2 vCPU shared sandbox; interleaved order, one run at a time, wall times labelled as this machine only.
- Synthetic data: results say nothing about a real plant. Results on S, M, L are not a claim about other sizes.
- Memory: 1982 MB total; a killed run is recorded as killed.

## 9. Not covered
Closed competitors; real customer data; sizes outside S, M, L; materials/BOM timing, shifts and downtime (the engine and F do not model them); warm starts and solver-behaviour changes (not allowed); hosted or paid solvers.

## 10. Open choices for the owner (defaults stated)
- Budget: default is the 5-hour plan above. A smaller option is S and M only with 5 seeds each (about 1.5 hours, estimate). The pinned files cover the full plan, so the smaller option is a subset declared before the run.
- Whether to drop the extra A-w1 row (saves about 1 hour, estimate).

## Amendments
Amendment 1 (before the owner saw the protocol, no run executed): the run count was written as 125; the correct count in runorder.json is 225 (150 S + 50 M + 25 L). The time estimate already used 225 runs and is unchanged.

Amendment 2 (2026-12-01, before any run, no run executed): CI on 6575022 failed the pyflakes gate on three unused imports in env_pins.py and gen_instances.py. They were removed (one kept with a noqa marker). Behaviour-neutral: the regenerated env JSON and instances.json are byte-identical to the pinned files. No pinned value, instance, seed, budget or order changed.

Amendment 3 (2026-12-01, before any run, no run executed): section 4 says "energy x 0.001". The product's DEFAULT_WEIGHTS.energy is 0.0, and the protocol also says weights are read from DEFAULT_WEIGHTS at run time. The code value governs: energy weight 0.0 for all systems, so the energy term is absent from every objective. The "0.001" in section 4 was a writing error. The old text is left unedited.

Amendment 4 (2026-12-01, harness committed before any run; disclosure of harness choices, no pinned value changed): (a) F makes at most one lot per (SKU, line, day); CP-SAT quantities are integers, minute coefficients are rounded up, demands rounded up (pessimistic, so model-feasible plans pass the judge). (b) SKUs with no demand in the window are not modelled in F (they cannot lower cost). (c) F uses the full line-day capacity with no changeover allowance, as the judge does; system A runs with its product default 15 % changeover allowance reserved in its bucket stage. This favours the baselines on capacity and is a known confound, not a tuning. (d) Time to first plan is recorded for CP-SAT only (callback); the highspy callback was not implemented, so it is "not measured" for B1. (e) scipy.optimize.milp exposes no thread or seed setting; recorded as such. (f) Model build time counts inside the budget; the solver time limit is the budget minus build time (minimum 1 s). (g) Smoke runs on S-101 for each system were done while writing the harness to test it; they are not benchmark rows and are not in the results.

Amendment 5 (2026-12-01, after the previous worker's sandbox died with 11 of 225 runs pushed; harness hardening only, no pinned value changed): the sandbox died mid-run, so only run_all.py was changed (run_one.py, models.py, instances, env.json, runorder.json, budgets, seeds, thresholds and all solver settings are untouched). Harness SHAs: before = 85cb51c5376fe427b65bdfd6d7801e5bbbb22d08 (the 11 rows already pushed carry it); after = ad5411fd1993cc488d229137a3f72141a5540ff0 (every row from this resume on carries it; the harness code is the same except run_all.py). Changes: (a) push after every single run (commit and push of that run's row, log and lots; per-run commits carry [skip ci], the final commit does not); (b) resume-on-start: the runner fetches the branch and treats a run as finished only if its row, raw log and lots file are on the pushed branch and the row passes verification; unfinished or unpushed runs are deleted and redone, finished runs are never rerun; same fixed order, each run in a fresh process; (c) a run counts only after its row is checked for raw log, lots file, instance digest equal to instances.json, env block equal to env.json (highspy, ortools, scipy, numpy, python) and an accepted harness SHA; a failed check or failed push stops the run; (d) a killed or crashed run still gets a recorded row, now carrying the pinned instance digest, the measured env and a fallback_row flag; (e) heartbeat file and a stall flag after 15 minutes without a verified run. Environment of the resume: Python 3.10.12, 2 vCPU, 1982 MB, numpy 2.2.6, scipy 1.15.3, highspy 1.9.0, ortools 9.12.4544 (the protocol and env.json already state the exact build, not only 9.12; the installed build equals it), pydantic 2.11.7 and pyvrp 0.11.3 as in config/ci-requirements.txt. env_pins.py output is byte-identical to env.json and all 25 instance digests regenerate as pinned. A new sandbox is a different VM from the one used for the first 11 rows; the pinned class (2 vCPU Xeon, same versions) is the same, wall times stay labelled as this machine only.

Amendment 6 (2026-12-01, during the resume; harness SHA unchanged at ad5411fd1993cc488d229137a3f72141a5540ff0; approved by the owner as drafted): (a) A logging-only sampler outside the harness code records every 2 s MemAvailable, used memory and the RSS of the running run_one.py process to a CSV. It does not alter, limit or kill any run. Its own CPU use was measured at 3 clock ticks per 60 s (about 0.05 % of one core, 12 ticks in the first 200 s), so it does not shift timings in any way we can measure. It was started at 19:42 EET, after the first resumed run; rows before that have no sampler data. (b) Before the sampler, an external kill-on-RSS watchdog was started for about one minute (19:41 to 19:42) and stopped on owner instruction; it killed nothing (its log is empty) and no row was affected. (c) Disclosure of earlier rows: L-302-B1s-r1 and L-305-B1s-r1 ended with exit -9 and no row (not the harness timeout), recorded as "killed on this machine, cause not established"; L-301-B1-r1 was killed by the harness hard kill at budget plus 30 s. Memory exhaustion is a theory, not shown by any log. Any later exit -9 row gets the same label. No solver, default, weight, time-limit, seed, budget or instance change, and no kill guard.

Amendment 7 (2026-12-01, disclosure only, found after the 225 runs; no row, harness or pinned value changed; recorded on branch feat/bench-diagnostic-backlog, code state at 16eb995; the main results branch text is not edited): section 2 says the product default linking M is "v2". The product code default is v1: packages/brain-core/brain_core/rolling/two_level.py line 203, os.environ.get("BRAIN_LINKING_M", "v1"), and the docstring at lines 183-184 says "default v1". BRAIN_LINKING_M was unset in every run, so all A and A-w1 rows used v1 ("as found", the stated product-as-found rule). The "v2" in section 2 was a writing error. See diagnostic/DIAGNOSTIC.md for a DIAGNOSTIC arm with v2 (not a benchmark row).
