# Pre-registered protocol: objective-weights sensitivity on tablets (2026-12-01)

Status: PRE-REGISTERED, committed before any run of this study. Isolated branch `bench/public-benchmarks-2026-12-01`, NEVER merged to main. MEASUREMENT ONLY. Weights are changed only through a bench-side `window_solver` wrapper that passes `weights=` to the product's own `solve_window`; product code, defaults, tolerances and DEFAULT_WEIGHTS (50/1000/0.001) are untouched. No spend, no accounts. Authorised by the parent (owner delegated), 10:47.

## 1. Question
Does the dataset cost (raw_check: setup + holding + backorder) diverge from the planner's proxy objective because holding (earliness) is priced 0.001, and how do plan quality (dataset cost, backlog, late units, shortages, setups) move under a small grid of alternative weights?

## 2. Facts read from code/data before the run (measured by reading)
- solve_rolling has no weights parameter; solve_window does and passes it to the bucket MIP and the day-level CP-SAT (two_level.py ~l.1260, 1439). The wrapper therefore changes weights at both levels, as a caller of solve_window would.
- kpis["proxy_cost"] from validate_window_plan is hard-wired to the DEFAULT weights (two_level.py ~l.1749). So proxy cost under each arm's own weights is recomputed from the KPI components: proxy_W = W.setup*setups + W.late*backlog_unit_days + W.early*early_unit_days (energy weight 0). Check: reproduces the default proxy_cost of the 10:24 runs (e.g. MODEL001 chg 0.15: 2750 + 253,900,000 + 42.3 = 253,902,792).
- Dataset unit costs (MaterialCost / SetupMatrix medians): MODEL001 hold 0.277, backorder 0.416, setup 113; MODEL002 0.0068 / 0.0102 / 169.5; MODEL003 0.150 / 0.225 / 169.5; MODEL004 0.335 / 0.502 / 226. The adapter maps one Brain day to one data period, so these are directly per unit-day. Planner default: late/early = 1e6; dataset: ~1.5.
- "Shortages": all four instances are single-level (no BOM), so there is no material-shortage KPI. Shortage is reported as backlog_units_end (raw_check and brain KPI) and "late units" as backlog_unit_days. No other shortage field is invented.

## 3. Grid (weights as setup / late / early; energy 0, all opt-in flags off, as DEFAULT)
- W0 default: 50 / 1000 / 0.001
- W1: 50 / 1000 / 0.01
- W2: 50 / 1000 / 0.1
- W3: 50 / 1000 / 1.0
- W4 dataset-proportional (per instance, computed at run time from the data and recorded): setup = median setupcost, late = median backorder, early = median inventoryholding of that instance, 3 significant figures. Judgment label: it is the weighting the dataset's own cost definition implies, not a calibrated optimum.
Cells: MODEL001-003 x chg {0.15, 0.3} x W0-W4 = 30 cells. MODEL004 x chg {0.15, 0.3} x {W0, W2, W4} = 6 cells (W1, W3 not run on MODEL004: each MODEL004 cell is about 9 minutes because 9 of 10 windows hit the 60 s limit; stated as a time-driven scope cut, not a result).

## 4. Fixed settings (identical in every cell)
- Product code: brain_core from main b755c2a (= 591dc0c code + docs; 591dc0c added only the report-only status_consistency keys, proven bit-identical on the solve path by digest). Harness: tablets_adapter ee1ab1a, tablets_run.raw_check ee1ab1a (unmerged harness), as in the v3-vs-v2 study.
- Stack: scipy 1.15.3 (bundled HiGHS 1.8.0), numpy 2.2.6, ortools 9.12.4544, Python 3.10.12, openpyxl 3.1.5.
- Class: window 10, freeze 5, 10 windows (50 periods), BRAIN_LINKING_M=v2 (default), bucket limit 60 s (the product default), seq limit 10 s, mip_rel_gap 0, threads default, no seed.
- Machine: this bench box, 2 vCPU x86_64, ~1 GB RAM; ONE process at a time, sequential.
- Order: fast cells first (MODEL001-003), MODEL004 last.

## 5. Samples and noise
- One sample per cell, plus a second fresh sample on: MODEL001-003 x chg 0.15 x {W0, W2, W4} (9 cells) and MODEL004 chg 0.15 W2 (1 cell). The earlier 10:12/10:24 v3-vs-v2 artifacts of the identical W0 cells (MODEL001-004, both chg, arm v2, f596a24, same machine and class) are used as additional samples for W0, labelled "earlier run" (same code path; digest-proven identical solve path).
- Noise band per instance: the largest relative difference of dataset cost between repeat samples of the same cell (also reported for backlog and setups). A grid delta is called "movement" only if its relative size exceeds 2x the largest noise-band value observed for that instance; below that it is "within noise". With 1-3 repeat pairs per instance the band itself is a small-sample estimate and is labelled so.

## 6. Recorded per cell
Per window (all calls): status, objective, dual bound, gap, nodes, wall, status_consistency. Per run: total wall; count of OPT / LIMIT / optimal-inconsistent bucket calls; seq statuses; Brain validator problems; raw_check problems (second checker from raw sheets: capacity incl. sequence setups, coverage, backlog); dataset cost components (setup, holding, backorder, total); backlog_units_end; backlog_unit_days; early_unit_days; setups; changeover_minutes; proxy under W0 weights and under own weights (recomputed, section 2).
- optimal-inconsistent buckets are FLAGGED in the run row; a run containing one is reported but marked "contaminated" and excluded from noise-band and movement statements (still listed). Limit-exit windows are labelled "best incumbent within limit, not proven".

## 7. Independent validation
raw_check + Brain validator on every final plan (0 problems required; any problem is reported). No bucket-level checker (windows 1-9 depend on each arm's own state; as in the v3-vs-v2 study).

## 8. Reading rules
- Plans from different weights are different problems: objectives are NOT compared across weights; only plan-quality metrics in dataset terms are compared. Never across chg classes or instances.
- Answer to the question is "not measurable" if (a) repeat noise bands exceed the movements, or (b) the cells needed are contaminated or missing. No default-change recommendation without evidence; any recommendation is labelled judgment.
- Labels: measured / hypothesis / unverified / judgment. CG stays closed. MODEL003 "224" if mentioned: "224, conditional on unit = days, unverified".

## 9. Deliverables
bench/public-2026-12-01-weights-sensitivity/results/: per-run JSON, logs, SHA256SUMS, summary; mirrored to monolith-results. ONE report.
