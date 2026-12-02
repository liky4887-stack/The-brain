# Cable S&OP real-data test

S&OP-level, no changeover, real cable manufacturer, CC BY 4.0, Pereira 2020, DOI 10.17632/kg63y3j7pd.1.

Results are measured, 80.9% unmet at bucket level, not a quality claim.

## Contents

- `cable_sop_adapter.py`: reads the public Mendeley workbook into the planner's input shape.
- `cable_sop_check.py`: independent checker for the result.
- `cable_sop_run.py`: runner (bucket level, stage 1 only, link_bom on).
- `results/cable_run_conservative.json`: conservative run.
- `results/cable_run_optimistic_sensitivity.json`: optimistic sensitivity variant.

## Reproduce in place

From the repo root, with `config/ci-requirements.txt` installed and the public workbook downloaded from
https://data.mendeley.com/public-api/zip/kg63y3j7pd/download/1 (file `Instance data.xlsx`, sha256 checked by the runner):

    python bench/cable_sop/cable_sop_run.py "Instance data.xlsx" out.json 60

The run is long (about 370 s of solver time at a 60 s window limit). `CABLE_CKPT=<file>` and `CABLE_CALL_BUDGET_S=<s>` make it stop and resume across calls.

Proven on 2026-12-02 (branch commit with the path fix): rerun in place on `Instance data.xlsx` (sha256 0dbdb4a8...dbdd6d) with the default conservative variant gave the same checker block, the same 13,014 non-zero lots and the same per-window status and objective for all windows as `results/cable_run_conservative.json`. Only `git_head`, wall time and a 1e-9 relative float noise in `backlog_units_carried_at_end` differ. The optimistic sensitivity variant (`CABLE_VARIANT=optimistic`) was not rerun. Solver time limits make results machine-dependent in principle; this match was on one machine.

## Notes

- Only the `sys.path` line in `cable_sop_run.py` was changed (path now `../../packages/brain-core`), plus formatting. Not wired into CI or the tests.
- Source data: Pereira 2020, Mendeley Data, CC BY 4.0. The workbook is not stored in this repo.
