# Plan lab (additive layer, SYNTHETIC demo data)

Branch `feat/g9-explain-scenarios`. Nothing here changes a solver, model, weight default, limit or
tolerance; it calls `solve_window` and `validate_window_plan` as they are. Package:
`packages/brain-core/brain_core/planlab/`. Run everything: `python -m brain_core.planlab --out DIR --sha SHA`.
Committed evidence: `docs/planlab-evidence/`.

## What each part does and its limits

| Part | Module | What it is | Limits (stated, not hidden) |
|---|---|---|---|
| Plan explanation | `planlab/explain.py` `explain_structured` | Binding line-days (replayed minutes within 0.05 of capacity), near-binding (>95%), changeover share, late orders, plain statements. Measured from records and returned lots. | Capacity only. Not covered: BOM/materials, calendars, downtime. It says what is full, not why a solver chose a lot. |
| Runner-up scenarios | `explain.py` `runner_ups` | Measured re-solves with one stated change (changeover x4, lateness x0.2, capacity +10%), ranked at the common proxy scale among like-for-like scenarios. | A runner-up is the best measured alternative within the time limits, not a proven second best. The capacity variant is a different input and is listed separately, never ranked. |
| Scenario runner + report | `planlab/runner.py` | Named scenarios (weights, capacity, changeover allowance) -> solve, validate, replay, hash. JSON + Markdown report with the full class (data label, seed, limits, machine, concurrency, `seq_num_workers`, SHA). | KPIs use ONE common scale (validator proxy at default weights), so a scenario's own weights shape its plan but not its score. Wall times and hashes are per machine/run. |
| Independent simulator | `planlab/replay.py` | Replays lots minute by minute per line-day from records only (does not call the validator or solver helpers), FIFO order coverage, KPIs, and `crosscheck` against `validate_window_plan`. | Not replayed: BOM/material availability, calendars, line downtime, minute-level BOM precedence. Agreement means the two implementations agree on what both check. |
| Reproducibility | `planlab/repro.py`, `tests/test_planlab_repro.py` | Canonical hash of the returned lots (and of bucket quantities). | See below. |
| Trade-off demo | `planlab/tradeoff.py` | Departments as settings of the EXISTING sliders on one synthetic plant. | Sales/Production/Warehouse are slider settings, not department models. Finance/cash cycle and warehouse capacity: NOT modeled. Early unit-days is a stock proxy only. |
| Exchange schema | `brain_core/exchange/`, `docs/EXCHANGE-SCHEMA.md` | Generic import (field map -> existing tolerant loader) and export (`brain-exchange-plan/1`) with FAKE ERP/MES samples. | Invented column names. No vendor field names verified; nothing run against a live system. |

## Reproducibility, measured (not a guarantee)

Same input, 3 solves each, this machine (see `docs/planlab-evidence/repro.json`):
- Bucket stage (quantities per SKU/day/line): identical hash in every run.
- Sequencing with the engine default worker count: the lot order sometimes differed between runs
  (same KPIs, different plan hash). This was found by this work, it is NOT fixed (solver untouched).
- With the existing parameter `seq_num_workers=1`: identical plan hash in every run.
The scenario runner takes `seq_num_workers` (default: engine default) and records it in the class. The
demo and the reproducibility tests use 1. Limit exits stay not guaranteed repeatable: "not proven within the limit".

## Solver status and gap

Statuses are shown as the solver returned them. The gap from the returned plan is "not computed" (the
window result does not carry the dual bound); the solver-reported gap is stored only as
`solver_reported_gap_unverified` and is not used.

## Evidence

`docs/planlab-evidence/` was produced by `python -m brain_core.planlab --out docs/planlab-evidence --sha 299ac8296b9706b89dc1ac7ddee6094302d540f7`
(the code commit; the evidence/docs commit that follows changes no code). Files: `tradeoff.{json,md}`, `explanation.json`,
`runner_ups.{json,md}`, `replay.json`, `repro.json`, `exchange/` (fake samples in, plan export, work orders, import summary).
Class: SYNTHETIC, generator seed 5 (3 lines, 40 SKUs, 5 days, utilization 0.8), 1440 min per line-day, bucket limit 20 s,
sequencing limit 5 s, `seq_num_workers=1`, concurrency 1, machine Linux x86_64 / 2 CPUs, Python 3.10.12.
