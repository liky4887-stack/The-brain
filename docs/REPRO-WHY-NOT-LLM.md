# Reproducibility, and why the plan does not come from an LLM

Status of every statement below: MEASURED (with the test or file that shows it), or JUDGMENT (labelled). Data: SYNTHETIC.

## What was measured (tests/test_planlab_repro.py, docs/planlab-evidence/repro.json)
- The synthetic generator with the same seed gives the same factory (hash equal).
- Same input, 3 solves: the bucket-stage quantities hash is identical every time.
- Sequencing with the engine DEFAULT worker count: the lot order differed between runs on this machine (same KPIs, different plan hash).
  Found by this work. Not fixed: the default is not changed (decision for the owner, see DECIDE list).
- Sequencing with the existing parameter `seq_num_workers=1`: identical plan hash in 3 of 3 runs (tested on the 40-SKU, 5-day synthetic plant).
- A hash changes when any lot changes (test).

## What is NOT guaranteed
- Results that end at a time limit are not guaranteed to repeat ("not proven within the limit"). Only runs where the solver finished were checked.
- One machine (Linux x86_64, 2 CPUs, Python 3.10) and one plant class. Different machines, solver versions or thread counts were not measured.

## Why an operations-research plan, not an LLM plan (JUDGMENT, with the measured parts above)
- A MILP/CP plan is a set of numbers (lots, quantities, sequences) that an independent program can recompute: the validator and the replay
  simulator re-check capacity, changeovers and coverage from the records alone and agree on every measured case (tests/test_planlab.py).
  A plan from an LLM has no such check unless one is bolted on, and then the checker is doing the planning work of judging feasibility.
- The same input with the repro settings gives the same plan hash (measured above). A language model sampling text gives no such guarantee by default.
- An LLM can sit ON TOP of the plan: read the validated numbers and explain them in words, or help a planner phrase a what-if. It does not decide
  quantities, and the explanation layer here is template-based on measured numbers for that reason (planlab/explain.py).

## Limits of that claim
- Deterministic and checkable is not the same as optimal: statuses are shown as returned, and "optimal" is the solver's word, with a consistency
  check, never a proof the UI adds (docs/HIGHS-OPTIMAL-INCONSISTENT.md).
- The validator and the replay only check what they model. Materials/BOM, calendars, shifts and downtime are not replayed.
- This note makes no claim about any specific LLM's ability to plan; it was not measured.
