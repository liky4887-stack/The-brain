# BK bakery datasets - deep profile (2026-12-07)

Source: Mendeley 7x5t3rxx5f (BK20) and dhgbssb8ns (BK50 + BK15), Babor M., Hitzmann B. 2022, real bakery production data. Files fetched 2026-12-07 via cloud browser (sandbox IP got HTTP 403 on the public-files endpoint; cloud browser fetched 200 with exact expected byte sizes: BK20 30,263 / BK15 25,999 / BK50 32,537). PROFILING ONLY - no engine run without an approved spec.

## Structure (measured from the xlsx files)

Each file has a description sheet (column semantics) and one data sheet. Each data sheet holds TWO blocks: a machine registry (machine_id, name, category, one row per machine) and the stage rows (one row per product-stage). Merged cells mean most columns need forward-filling only within their block. The stage's resource is given as a machine CATEGORY in the `machines_employees_ME` column (value `Manual` = employee-only stage); the registry's `machine_category` says which machines are interchangeable ("machines of the same functionalities ... one of them can be chosen" - description sheet, read). So machine choice exists at category level, not per stage row.

Measured per file:

| | BK20 | BK50 | BK15 |
|---|---|---|---|
| stage rows | 210 | 448 | 159 |
| products (group, product) pairs | 27 | 76 | 21 |
| product groups | 20 | 40 | 15 |
| machines | 10 | 24 | 10 |
| employees | 6 | 10 | 3 |
| stages per product (min/med/max) | 2 / 8 / 13 | 2 / 5 / 15 | 1 / 8 / 13 |
| duration_PT min (min/med/max) | 1 / 10 / 120 | 1 / 12 / 300 | 1 / 10 / 120 |
| bowl_time_WT > 0 rows | 4.3% (max 199) | 11.2% (max 215) | 3.8% (max 86) |
| batches > 1 rows | 2.4% | 40.2% | 3.1% |
| stage-name variants | 26 distinct | 57 distinct (casing/whitespace duplicates, e.g. "Baking"/"Baking ", "DIviding") | 23 distinct |

Employee shifts are in minutes from production start: BK20 6 employees covering 0-600; BK50 10 employees covering 0-1750 (three staggered shift waves, ~29 h); BK15 3 employees covering 0-700. BK20 extras: Fixed_position = 1 on all rows; Employee_required = Yes on 2 rows; extended_time nonzero on 2 rows (max 25).

## What the data does and does not have (measured)

Has: multi-stage routings (row order within a product = routing order; the same stage name can repeat up to 3x per product), per-stage processing times, wait/bowl times, batch counts, machine-category alternatives (interchangeable machines per registry), employee shift windows, manual vs machine stages, product groups (internal dependency grouping per the description sheet).
Does NOT have: due dates (no due-date column anywhere), sequence-dependent changeover/setup matrices, stock/inventory, executed schedule timestamps, demand quantities beyond batch counts, food-safety constraints. So a BK run measures makespan-style job-shop scheduling with resource alternatives and shift-limited labor - NOT due-date priority, NOT sequencing changeovers, NOT stock-outs.

## Data-quality flags for any future harness

stage_name strings need normalization (trailing spaces, casing, one typo "DIviding", "Doug rest"/"Dough Rest"); 'nan' literal rows from merged cells; WT semantics (bowl time) only partially documented in the Parameters sheet; BK50 stage durations up to 300 min vs shifts of 450-500 min - long stages cross shift boundaries; machine registry ids skip numbers (BK20 has no machine 3/5/6; BK50 none above 25, missing 20).
