# Brick plant changeover share (MES data)

Measured changeover share on RUNNING time: **C1 (MATERIAL CHANGEOVER rows) 6.24% of running time (D2)**; broad **C2 (all SETUPS-CHANGEOVERS) 8.46%** - the C1 figure is the one comparable to BSH/KIT. Second number beside it: **3.69% of planned time (D1)** for C1 (**5.00%** for C2). Note: a ~9% gap between denominators is unexplained - planned time D1 = 33,058 min vs running + planned stops + unplanned stops = 29,941 min (19,560 + 4,201 + 6,180).

**Label: real MES data, one brick line, 8 products, no orders. Changeover-share data point only: not a planning set, not an engine run. Product-transition pairs are INFERENCE. Stop labels are by the plant; operator-vs-machine entry is unknown.**

Source: Zenodo https://zenodo.org/records/17855209 (Kakoyiannis Bricks / University of Cyprus, MES Evocon), CC BY 4.0. Aggregates only: the raw CSVs (DowntimeDataset.csv, OEEdataset.csv) are NOT in this repo; their sha256 are recorded in the protocol. 62 shifts, 2025-09-22 to 2025-12-18.

## Contents

- `BRICK_CHANGEOVER_PROTOCOL.md`: protocol written 2026-12-03 before any share was computed (read-only descriptive statistics; no engine run, no solver, no tuning).
- `BRICK_PROTOCOL_AMENDMENT.txt`: amendment written after the schema read, before shares - the OEE file has 65 data lines of which 3 are empty, so the shift count is 62.
- `BRICK_RESULTS_aggregates.txt`: aggregate results only (event counts, minutes, shares against all four denominators D1-D4, per-product and transition-pair breakdowns).
- `README.md`: this note.

## Key aggregates (MEASURED, sums from the files)

- C1: 80 events, 1,220.1 min (mean 15.25, median 13.6, max 49.3). Shares: /D1 3.69%, /D2 6.24%, /D3 5.87%, /D4 11.75%.
- C2: 97 events, 1,654.2 min (mean 17.05, median 13.5, max 156.1). Shares: /D1 5.00%, /D2 8.46%, /D3 7.80%, /D4 15.92%.
- Duration cross-check (StopDuration vs StopEndTime - StopStartTime): 0 mismatches over 1 min.
- Transition pairs (previous code -> row code): INFERENCE - the file does not say whether the code on a changeover row is the product before or after. 16 same-code and 64 different-code pairs.
- Product-code typos present as found (e.g. Greek characters in 9KK25H).

Nothing was run in this repo; these are the source worker's aggregates. No engine run, no merge, no default change.
