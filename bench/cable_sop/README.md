# Cable S&OP real-data test

S&OP-level, no changeover, real cable manufacturer, CC BY 4.0, Pereira 2020, DOI 10.17632/kg63y3j7pd.1.

Results are measured, 80.9% unmet at bucket level, not a quality claim.

## Contents

- `cable_sop_adapter.py`: reads the public Mendeley workbook into the planner's input shape.
- `cable_sop_check.py`: independent checker for the result.
- `cable_sop_run.py`: runner (bucket level, stage 1 only, link_bom on).
- `results/cable_run_conservative.json`: conservative run.
- `results/cable_run_optimistic_sensitivity.json`: optimistic sensitivity variant.

## Notes

- The scripts were written to live in `benchmarks/` (their docstring and `sys.path` lines point to `../packages/brain-core`). They are stored here unchanged except for formatting, and are not wired into CI or the tests. To rerun, copy them into `benchmarks/` or adjust the path.
- Source data: Pereira 2020, Mendeley Data, CC BY 4.0. The workbook itself is not stored in this repo.
- Only formatting was changed from the files as received.
