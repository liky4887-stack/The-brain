# Car-seat CLSP changeover test

CLSP car-seat set, Colmenar et al. 2024, licence cc-by-4.0 per the Zenodo record only (https://zenodo.org/records/13912007); ORIGIN OF INSTANCES UNVERIFIED, do not call them real plant data; results measured, shortfall is not an engine-quality claim; engine plan changeover equals part-index order in every run.

## Contents

- `clm_parse.py`: parser for the instance text files.
- `clm_run.py`: runner (engine defaults, one dataset period = one engine day; baselines are part-index order and the mean of 200 seeded random orders; independent checker reads the raw file only).
- `results/`: result JSONs (`CLM-01` to `CLM-20` subset as received, plus `sens030_*` and `sens050_*` sensitivity runs).

## Reproduce in place

From the repo root with `config/ci-requirements.txt` installed, using the instance files from the GitHub copy of the code (https://github.com/jmcolmenar/CLSP, folder `instances/`; the Zenodo zip itself was not downloadable from this environment, so identity with the Zenodo copy is shown only by the sha256 stored in each result JSON, which matches the GitHub file):

    python bench/clm_carseat/clm_run.py CLSP-main/instances/CLM-01.txt out.json

Proven on 2026-12-02: reruns of CLM-01 and CLM-02 in place gave result JSONs identical to the committed ones except `git_head` (checker block and lot counts equal). The other instances and the sensitivity runs were not rerun.

## Notes

- Only the `sys.path` line in `clm_run.py` was changed (`../../packages/brain-core`). Not wired into CI or the tests.
