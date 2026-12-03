# BSH injection-moulding plant test

real plant records (BSH), changeover times plant-derived, measurement unconfirmed.

Source: Zhang, Wang, Yao, Zhang, Zenodo https://zenodo.org/records/24548679 (concept record https://zenodo.org/records/16601167), DOI 10.5281/zenodo.24548679, licence cc-by-4.0 per the Zenodo API metadata. The source README does not say whether changeover times are measured or plant standards. Results are worded "on an injection-moulding plant with standard changeover times", never "on measured data". The raw dataset is NOT in this repo; only the protocol, mapping code and aggregate result JSONs are. Dataset.zip md5 is recorded in `BSH_PROTOCOL.md` and in each result JSON.

## Contents

- `BSH_PROTOCOL.md`: protocol written before any run, plus amendment 1 (checker bug), amendment 2 (explicit zero changeovers kept as zero-duration rules), section 2 (highest-load / highest-changeover-share selection, with amendment 2b) and amendment 3 (checker window bug on H-override runs). Its text refers to `benchmarks/` paths; here the files live in `bench/bsh_injection/`.
- `bsh_run.py`: adapter, runner and independent checker (version at amendment 3, with the H window-override argument). Only change from the received file: the `sys.path` line now points to `../../packages/brain-core`.
- `bsh_select.py`: section-2 candidate selection script (mapping only, no engine run), as received.
- `bsh_show.py`: summary printer (changeover share of used time, 26.6% arithmetic), as received.
- `bsh_diag.py`: post-hoc diagnostic from amendment 1, as received. It has hardcoded `/tmp` paths and was not rerun.
- `results/`: final aggregate result JSONs (section 1: 4M Aug, Oct, Nov; 7M Aug. Section 2: 4M_Aug_H41, 16M_Oct_H5, 7M_Aug_H3; plus select.json, the 72-candidate selection output), produced with the code at the source worker's commit 6c3fe47.
- `results/v1_superseded/`: earlier outputs from before amendments 1 and 2 (checker bug, missing zero-duration rules). **NOT QUOTABLE.** Kept only as the audit trail.
- `results/v2_superseded/`: first section-2 outputs for 4M_Aug_H41 and 16M_Oct_H5, from before amendment 3 (checker read the wrong window for H-override runs). **NOT QUOTABLE.** Kept only as the audit trail.

## Status

Not rerun in this repo: the raw dataset was not available here, so the scripts have not been run from `bench/bsh_injection/`. Results are measured by the source worker's local runs; shortfall is not an engine-quality claim. Source worker's local history (7ce2583..3aa4088) is a separate lineage and is not in this repo.
