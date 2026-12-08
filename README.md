# The Brain

Factory planning engine: turns factory data (the Map), explicit rules (the
Rulebook) and one clear objective (the Goal) into a validated plan (the
Result). frePPLe holds data and screens; this repo is the optimization
brain. See docs/DECISIONS.md for the rules this build does not break.

## Status

Stages 0-4 of the ground-zero blueprint (docs/notes-03) are built and
tested: the engine core, a rolling two-level planner, validators and
guards, plus modules distilled from the owner's reference books
(docs/BOOKS.md). The owner's stage framing and path forward are in
docs/ROADMAP.md. What is measured, and what is not, is in docs/RUNS.md,
docs/HANDOFF.md and docs/COMPETITOR-COMPARISON.md section 17.

Not built yet (stated plainly): live ERP/MES connections (connector
contract and local adapters exist, mock-tested only), a licence file, and any
run on real customer data. A local planner web UI exists on main
(`brain_core/web` + `apps/web`; docs/G9-WEB.md, docs/G9-WEB-PREMIUM.md; `apps/api` is still a placeholder). One anonymised
real-derived smoke run exists (docs/REAL-DATA-DISCOVERY.md, limited
validation).

## Layout

- `docs/` - specs, model spec, decisions, honesty note, measurements
  and run records; `docs/skills/` holds the distilled book skills
- `packages/brain-core/` - the engine (Python package `brain_core`)
  - `records/` - canonical factory records (frePPLe-shaped, pydantic)
  - `rolling/` - two-level rolling planner (bucket MIP, exact day
    sequencing), coupled and Dantzig-Wolfe paths, `why_late`
  - `reschedule/`, `explain/`, `cockpit/`, `copilot/` - local re-solve,
    plain-words explanations, planner API functions, Q&A
  - `guards/` - weights, pool identity, manifests, invariants,
    independent data checks, watchdogs
  - `ingest/` - CSV ingestion with a data report
  - `solvers/`, `validation/`, `exhaustive.py` - solver adapters, the
    independent validator and a brute-force baseline
  - `scheduling/`, `lotsizing/`, `jobshop/`, `propagation/`,
    `modeling/` - book-derived modules
  - also `forecast/`, `staffing/`, `routing/`, `decompose/`, `lns/`,
    `simtwin/`, `shadow/`, `audit/`, `tenancy/`, `synthetic/`
- `serving/` - the brain behind a durable job queue (SQLite or
  Postgres), stdlib HTTP API and worker; see serving/README.md
- `benchmarks/` - labelled runs and verifiers; every result row records
  SHA, seed, limit, machine, concurrency and class
- `data/` - hand-computed examples and locked golden scenarios
- `tests/` - the suite; `.github/workflows/` holds CI and bench runs
- `apps/`, `deploy/` - placeholders and a compose file

## Run the tests

```bash
pip install -r config/ci-requirements.txt
PYTHONPATH=packages/brain-core pytest tests -q -m "not benchmark"
```

## Honesty

What works is exactly what the test suite proves (see docs/DECISIONS.md).
Reference-material availability is stated in docs/BOOKS.md.
