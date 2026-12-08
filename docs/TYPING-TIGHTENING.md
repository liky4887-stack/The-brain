# Typing and lint tightening (11-30): what was fixed, what is suppressed

Baseline on main 1446304 (local tools: ruff 0.17.6, mypy 2.4.1, pinned in CI): ruff F 107 findings, mypy 144 errors in 25 files
(CI measured 145 with its environment before this work).

## Result (wording fixed 11-30 after the user's review)
- ruff F (all pyflakes rules): 107 to 0. This IS a real fix: unused imports and unused variables removed (side-effecting right-hand sides kept as bare
  statements), `__all__` added to 8 re-export packages. No other code change.
- mypy (`mypy packages --ignore-missing-imports`): 144 errors REPORTED before, 0 REPORTED now, with 68 lines SUPPRESSED by `# type: ignore[code]` (82 until 2026-12-04, see the update below).
  This is NOT "zero errors" and NOT "fixed": about 9 errors were repaired by annotation, the other ~80 are hidden, not repaired.
- CI (`ci` workflow) runs ruff F (zero required), mypy (zero REPORTED required; suppressions are not counted as errors) and a rule on suppressions (below).

## Rule: a new `type: ignore` needs a written reason
`verify/check_type_ignore.py` runs in the `types` job. A `# type: ignore[...]` line passes only if it carries `# reason: <text>` after it, or if it is
one of the 68 recorded lines in `verify/type_ignore_baseline.txt`. Any other new ignore fails CI. Editing a baseline line takes it out of the baseline:
give it a reason or fix it. The baseline is a debt list, it is not meant to grow.

## Known debt: the 68 suppressions (82 until 2026-12-04)
They stay as known debt. They are to be resolved one by one, and only with a bit-identical check for each path touched (the None paths in ilp/,
network/flows.py and solvers/highs_mip.py first). That work is NOT open now (user decision, 11-30).

## What the mypy work is, honestly
It is NOT 144 individual type repairs. A few were fixed by annotation (`x: dict = {}`, `float | None = None` defaults, `dict[str, Any]` for two
mixed-value result dicts). The rest are 68 `# type: ignore[code]` comments on the lines mypy flagged (82 until 2026-12-04). Every change is runtime-neutral:
`benchmarks/ast_equiv.py` parses the file before and after, strips annotations and `typing` imports, and the trees are IDENTICAL for all 25 changed files.
No type error was resolved by changing a statement. Suppressed errors are therefore RECORDED DEBT, some of which may hide a real None path
(Optional values used without a check in ilp/, network/flows.py, solvers/highs_mip.py, bio/species.py); others are one variable name reused for
different types (records/store.py, records/frepple_map.py, rolling/two_level.py, copilot/qa.py). Which is which has not been analysed line by line.
Fixing a real None path changes behaviour and, in solve paths, needs the bit-identical standard first.

### Suppressions by mypy error code
- arg-type: 18
- attr-defined: 17
- assignment: 16
- operator: 9
- index: 8
- var-annotated: 6
- misc: 3
- call-overload: 2
- union-attr: 2
- return-value: 2
- no-redef: 1

### Suppressions by file
- rolling/coupled_dw.py: 13
- rolling/two_level.py: 12
- records/store.py: 7
- records/frepple_map.py: 7
- ilp/branch_and_bound.py: 6
- ilp/cutting_planes.py: 6
- network/flows.py: 5
- jobshop/cpm.py: 3
- synthetic/fnb_factory.py: 3
- rolling/coupled.py: 2
- backtest/harness.py: 2
- jobshop/disjunctive.py: 2
- cockpit/api.py: 2
- copilot/qa.py: 1
- forecast/holt_winters.py: 1
- guards/progress.py: 1
- routing/cvrp.py: 1
- solvers/highs_mip.py: 1
- solvers/commercial.py: 1
- bio/networks.py: 1
- bio/species.py: 1
- staffing/roster.py: 1
- explain/why.py: 1
- lotsizing/uls_backlog.py: 1
- lotsizing/uls.py: 1

## Verification of "no behaviour change": what was and was not covered
- AST check (benchmarks/ast_equiv.py): the 25 type-pass files are identical to the pre-pass versions apart from annotations and typing imports. Covers every file.
- Test suite: passes in CI on the same SHA.
- Solution digest (every lot with its order, KPIs, per-window MIP status, objective, gap) on the SYNTHETIC company, current vs main, 4 scenarios x 2 repeats,
  run locally: all identical. This covers the rolling path on that one synthetic company ONLY.
- NOT verified neutral by digest: the coupled, CG, ilp and flows paths (and every other solve path). They rest on the AST check and the tests only.
  They are not to be called "neutral" as a proven fact until covered by their own bit-identical check.

## Update 2026-12-04: 82 -> 68 baseline lines
`records/store.py` and `records/frepple_map.py`: 14 suppressions removed by renaming loop variables that were reused with a different type (`r` rule then resource, `m` matrix then material; now `res` and `om`). No annotation weakened, no guard changed. Checked: AST of each file is identical to main's after mapping `res`->`r` and `om`->`m`; mypy clean; `verify/check_type_ignore.py` clean; the records/store/frepple tests pass. Remaining 68 are unchanged (solve paths in `ilp/`, `rolling/` untouched).
