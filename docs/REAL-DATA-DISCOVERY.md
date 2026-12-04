# Real-data validation: discovery result (2026-11-30)

Documentation only. No data downloaded, no solver run, no account, no terms accepted. Fruit-drink dataset excluded (17 unresolved discrepancies). Gates: verified licence, real industrial provenance, faithful mapping with no fabricated fields.

## What The-brain needs (read from the repo at main 41c0bc8)
`domain.FactoryInput`: one machine plus orders, each with processing_time (min), due_date, weight, optional deadline. The rolling and CG paths (`docs/SOLVER-PATHS.md`) need SKUs with rates, recipes (material use per unit), demand, supplier and labor caps, a horizon of days, and costs for setup, lateness, earliness and energy (weights 50/1000/0.001). A dataset passes mapping only if it gives these without invented values.

## Candidates checked
| Candidate | Provenance | Licence / access (as seen) | Fields | Verdict |
|---|---|---|---|---|
| Zenodo 4106746, Production line dataset for task scheduling and energy optimization (GECAD, Porto), https://zenodo.org/records/4106746 | Real data from a textile (hang tag) company, 3 machines, 6 days (page text) | MIT licence, access open (Zenodo API record metadata) | Tasks with modes, machine eligibility, per-mode power profiles, products as lists of tasks with run counts, energy price sources, availability. No order quantities, due dates, weights, materials, supplier or labor caps | FAILS gate 2: due dates and weights (required by FactoryInput) and recipes/caps (required by the CG path) are absent. Filling them would be invention. |
| Zenodo 23130900, automotive component manufacturer, Thailand, https://zenodo.org/records/23130900 | Anonymized real production orders, 1,042 orders over 3 years (page text) | CC BY 4.0 (page text) | date, target_production, no_of_workers, product_ID, smv, available_min, PTA | FAILS gate 2: a single-site target-attainment table; no materials, due dates, costs, multi-day demand structure. |
| Zenodo 16601168, parallel machine workshop (Zhang et al.), https://zenodo.org/records/16601168 | Described as anonymized real data (search excerpt) | Files RESTRICTED (login required); version superseded | not accessible | FAILS gate 1: access needs a login/approval; not attempted. Later versions (10.5281/zenodo.23905971, 20093334) not checked: out of the bounded pass, listed as a follow-up. |
| nbsdc.cn, discrete manufacturing workshop scheduling dataset (CETC 38th Institute data, Nanjing Univ. of Posts and Telecommunications), https://nbsdc.cn/general/dataDetail?id=68c443d9195d2643d0293bd3&type=1 ; mirror https://www.selectdataset.com/dataset/2e6aa58abdc943e36196cdf7b5c1a56e/... | Stated as real workshop data: orders, processes, resources (mirror text) | Licence text NOT visible on the public pages; the official page returned empty metadata; download terms/account unknown | 29 MB, orders/process/resources | FAILS gate 1: licence and access terms unverified. Not downloaded. |
| Data in Brief PMC8804161, steel coil sequencing, Mendeley Data | Real-world instances | CC BY-NC-ND 4.0 | cost matrices | FAILS gate 1 (non-commercial, no derivatives) and gate 2 (cost matrices only). |
| Kaggle manufacturing sets (findi360, ziya07 and others) | Described as "real-world-style", sample, or synthetic/mock | not verified | | FAILS gate 1: provenance is synthetic or not shown real. |
| SMT2020, DIPPS dataset, 2025 IEEE Access FJSP dataset | simulation testbed / benchmark / not retrieved | | | Not real-industrial or not retrievable; benchmark data does not count. |
Not retrieved in full: IEEE Access 2025 paper (doi 10.1109/access.2025.3630184, publisher page returned no text).

## Result
No candidate passed all three gates in this bounded pass. Per the instructions the real-data run is NOT started: no smoke test, no solver run, no manifest. This is a limitation, not a failure of the solver. Open items that could change it: (a) a licence statement for the nbsdc dataset and its access terms; (b) the later Zenodo versions of the parallel-machine workshop dataset (open access check only); (c) a dataset with orders, due dates, BOM/materials and capacity together, which was not found. Any of these needs the user (terms, access) before use.

## Widened discovery and first real-derived SMOKE RUN (limited validation, not a validation stage) (2026-11-30)

Label: this is the first real-derived SMOKE RUN with limited validation. Limits that go with it: anonymised real-derived data (not raw plant data; the plant and product type are not confirmed by this work); changeover allowance 0.15 vs 0.3 is a Brain parameter from the synthetic bench, not from this data, and the rows are not a comparison result; tuning stops at these two values; MODEL004 hit the time limit in 9 of 10 windows (not proven within limit); the MODEL002 backlog cause is a hypothesis; the plan does NOT respect shelf life (MODEL003 FIFO age 224 d at allowance 0.3, if the unit is days); no generalisation.

### Candidate table (any country or industry, open licence)
| Candidate | Licence (source) | Real provenance | Fields needed | Verdict |
|---|---|---|---|---|
| Mendeley Data wt4s58xwj3 v5 (KIT, tablets CLSP/MLCLSP) | CC BY 4.0 (public API `data_licence`, DOI 10.17632/wt4s58xwj3.5) | a manufacturer per the dataset description (plant and product type not confirmed here), collected 2018/19, FULLY ANONYMISED, capacity/demand/costs rescaled by the authors | demand with delivery dates, capacity, run rates, setup matrix, BOM, lot sizes, horizon, units | PASS for MODEL001-004 (single-level), run. SET1-5 not mapped (multi-level, shelf-life rules) |
| Mendeley mfw36tn9xy (high-mix, 4 months) | CC BY 4.0 | real | no due dates | FAIL, gap documented |
| Mendeley p7g96yvvgb (aerospace anodizing) | CC BY 4.0 | real | daily demand only, no due dates/BOM | FAIL |
| Zenodo 22967319 (injection moulding) | CC BY 4.0 | real, pseudonymised | no BOM, no due dates, costs removed | FAIL |
| Mendeley dhgbssb8ns bakery | CC BY 4.0 | "slightly modified" original | not checked in depth | not used |
| Mendeley vntcx6zfc7, Zenodo 13912007, 22263092, 17493292, 3699808 | not verified | not verified | not examined | NOT EXAMINED (time) |

Licence note: the data licence is CC BY 4.0. The accompanying Data in Brief article (doi 10.1016/j.dib.2023.109440) is CC BY-NC-ND 4.0; that is the article text, not the data. Attribution: Simonis, KIT.
Label: "anonymised real-world-derived", not raw plant data.

### Manifest (run SHAs on branch `feat/tablets-real-data`, not merged)
- Source: https://data.mendeley.com/public-files/datasets/wt4s58xwj3/files/ff281dbf-063e-4ded-8867-3c3f054bb3d9/file_downloaded , data.xlsx, sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2 (verified locally and checked again inside every CI job).
- Dataset version v5 (published 2024-09-06). Tools: Python 3.11, numpy 2.2.6, scipy 1.15.3, pydantic 2.11.7, ortools 9.12.4544, highspy 1.9.0, openpyxl 3.1.5. Linking M for run1/run2: v1 (CORRECTED 2026-12-01: the run artifacts record linking_m v1; this doc and the report said v2 - that was wrong). Weights 50/1000/0.001. No seeds (deterministic data; HiGHS single thread).
- Preprocessing: `benchmarks/tablets_adapter.py`. 1 week = 1 Brain day bucket; capacity days/periods x 1440 min; run rate and setup days x 1440 min. Rolling windows 10 periods, freeze 5, 10 windows = 50 periods.
- Run1 SHA 39f866c, workflow run 46404748709 (changeover allowance 0.3). Run2 SHA 1d3d003, workflow run 46405329682 (allowance 0.15 and 0.3). Machine: GitHub Actions ubuntu-latest, one job each, 1 solver thread. Limits: bucket 60 s, sequencing 10 s per window; smoke 2 windows at 20/5 s.
- No fields invented. The allowance value is a Brain parameter copied from the synthetic benchmark, not derived from this data; both values were run and are reported.

### Deviations (not representable in the Brain; all disclosed)
Same-product setup (dataset P->P > 0) charged 0; no setup before the first lot of a period; shelf life (shelflifefix 50, unit unverified) not modelled; dataset cost fields not usable in the fixed objective, recomputed independently only; zero-quantity demand rows dropped; weekly buckets mapped to day buckets. Multi-level SET1-5 not mapped.

### Results (class: single-level instance, 10 windows, freeze 5, M v1, 50/1000/0.001, 60 s bucket / 10 s seq)
Guard: weights and M identical across all rows. Brain validator problems: none in every row. Second checker (raw sheets only, no adapter code): no capacity problems in any row.
| Inst | allow | SHA | window statuses | prod days used of cap | backlog units at end | dataset-cost recompute: setup / holding / backorder | max FIFO age (d) |
|---|---|---|---|---|---|---|---|
| MODEL001 | 0.3 | 1d3d003 | 10 x OPTIMAL | 350.0/500 | 16800 | 565 / 873 / 670315 | 105 |
| MODEL001 | 0.15 | 1d3d003 | 10 x OPTIMAL | 392.0/500 | 0 | 1864 / 24873 / 204000 | 126 |
| MODEL002 | 0.3 | 1d3d003 | 10 x OPTIMAL | 311.1/500 | 341033 | 3672 / 13615 / 22333 | 63 |
| MODEL002 | 0.15 | 1d3d003 | 10 x OPTIMAL | 327.0/500 | 129967 | 3164 / 11473 / 11542 | 49 |
| MODEL003 | 0.3 | 1d3d003 | 10 x OPTIMAL | 465.2/750 | 0 | 5198 / 60771 / 2005 | 224 |
| MODEL003 | 0.15 | 1d3d003 | 10 x OPTIMAL | 465.2/750 | 0 | 3164 / 67562 / 0 | 84 |
| MODEL004 | 0.3 | 1d3d003 | 9 x TIME LIMIT (not proven within limit), 1 x OPTIMAL | 348.0/750 | 0 | 18476 / 1060141 / 0 | 63 |
| MODEL004 | 0.15 | 1d3d003 | 9 x TIME LIMIT, 1 x OPTIMAL | 344.3/750 | 29800 | 19097 / 987696 / 48716 | 63 |
(MODEL004 0.3 also run1 39f866c: same status pattern, 348.0 d, backlog 0.) Smoke (MODEL001, 2 windows): OPTIMAL, validators clean.

### Failure analysis and honest reading
- MEASURED: the pipeline runs end to end on this data with valid plans (no capacity violation by two independent checkers). Window MIPs are OPTIMAL within their window on MODEL001-003; MODEL004 hits the 60 s limit in 9 of 10 windows, so those incumbents are not proven.
- MEASURED: backlog at the end of the horizon depends strongly on the allowance, and in MODEL001/002 the plan leaves demand unmet although total demand is below capacity (MODEL001 demand needs 392 of 500 days). Per window "OPTIMAL" is not horizon-optimal: rolling freezes 5 periods and the lateness weight 1000 vs setup 50 is per unit, which is not the dataset's cost ratio.
- MEASURED: shelf life 50 is violated by FIFO stock age in several rows if the unit is days (unit unverified), so plan quality for pharma shelf-life is NOT claimed.
- HYPOTHESIS (untested): the backlog in MODEL002 comes from the day-bucket mapping (weekly capacity 10 d in one bucket with chunked lots and setup allowance) rather than from the data; not tested, no run done.
- NOT SUPPORTED: any comparison with the dataset authors' optimum or costs (cost fields are not the Brain objective); any generalisation claim from one anonymised dataset; any merge of the adapter. No weights, solver or model changes were made to fit the data.

## Full-data run, 2026-12-01 (class: M v2, everything else as above)

Owner instruction 2026-12-01 1:21 AM: hold ALL the data, then run and measure. Manifest: dataset v5 (latest, published 2024-09-06) holds exactly one file, data.xlsx (261,199 bytes, sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2, verified against the Mendeley public API record and in every CI job). 9 sheets: Material, Capacity, ProblemInstance, SimulationInstance, Demand, MaterialCost, SetupMatrix, BOMHeader, BOMItem. All 9 instances are in hand. Licence CC BY 4.0 (data); attribution: Michael Simonis, KIT, DOI 10.17632/wt4s58xwj3.5.

Run: branch tablets/run3, SHA ee1ab1a, workflow tablets run 46537455441 (success), linking M v2 pinned in the workflow (BRAIN_LINKING_M=v2; run1/run2 did not pin it and recorded v1). Weights 50/1000/0.001. Class: single-level instance, 10 windows, freeze 5, M v2, 60 s bucket / 10 s sequencing, GitHub Actions ubuntu-latest, one job per instance-allowance pair, 1 solver thread. This class differs from run1/run2 (M v1); the rows are not comparable, though the measured values happen to coincide on every row.
[NOTE 2026-12-04: pinned on purpose for run3, not the code default (v1, two_level.py line 203). Evidence: `BRAIN_LINKING_M: v2` in .github/workflows/tablets.yml lines 25 and 54 at SHA ee1ab1a (`git show ee1ab1a:.github/workflows/tablets.yml`). Run1/run2 correction already stated above (v1).]

| Instance | Allowance | SHA | Windows | Backlog units at end | Dataset costs (setup/holding/backorder) | FIFO max age (shelf 50, unit unverified) |
|---|---|---|---|---|---|---|
| MODEL001 | 0.3 | ee1ab1a | 10 x OPTIMAL | 16800 | 565 / 873 / 670315 | 105 |
| MODEL001 | 0.15 | ee1ab1a | 10 x OPTIMAL | 0 | 1864 / 24873 / 204000 | 126 |
| MODEL002 | 0.3 | ee1ab1a | 10 x OPTIMAL | 341033 | 3672 / 13615 / 22333 | 63 |
| MODEL002 | 0.15 | ee1ab1a | 10 x OPTIMAL | 129967 | 3164 / 11473 / 11542 | 49 |
| MODEL003 | 0.3 | ee1ab1a | 10 x OPTIMAL | 0 | 5198 / 60771 / 2005 | 224 |
| MODEL003 | 0.15 | ee1ab1a | 10 x OPTIMAL | 0 | 3164 / 67562 / 0 | 84 |
| MODEL004 | 0.3 | ee1ab1a | 9 x TIME LIMIT (not proven within limit), 1 x OPTIMAL | 0 | 18419 / 1064083 / 0 | 63 |
| MODEL004 | 0.15 | ee1ab1a | 9 x TIME LIMIT, 1 x OPTIMAL | 29800 | 19097 / 987696 / 48716 | 63 |

Guards: the Brain validator and the second raw-sheet checker report zero problems in all 8 full rows and the smoke row. SET1-5 (multi-level, BOMHeader/BOMItem) remain unmappable in the current model - a measured limit, not run. Shelf-life ages above 50 (the dataset's shelflifefix, read as days, unit unverified) appear in 7 of 8 rows; plan quality against shelf life is not claimed, and the new opt-in shelf_days bound (F1) exists exactly for this.
