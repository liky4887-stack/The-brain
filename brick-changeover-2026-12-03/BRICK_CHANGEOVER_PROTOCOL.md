# Protocol: measured changeover share, brick plant (Zenodo 17855209, CC BY 4.0)
Written 2026-12-03 BEFORE any share was computed. Read-only descriptive statistics. No engine run, no solver, no tuning. Raw data not stored in repo or logs.

Source: https://zenodo.org/records/17855209 (Kakoyiannis Bricks / University of Cyprus, MES Evocon). Files read: DowntimeDataset.csv (91259 B, sha256 4664bc533007cf3058759da9540b80280f681a4c71f75c703b8e7385c208950e), OEEdataset.csv (5623 B, sha256 63345e0ff79730e94b38b1b22dbc635c37680079de73632a10ec7dccd9c9dbcd). Byte-exact (UTF-8 BOM included, sha256 matches the Zenodo API copy).
Known before computing (schema only): 635 downtime rows, 65 OEE shift rows, StopGroup in {FAILURE, MATERIALS, OPERATIONAL, SETUPS-CHANGEOVERS}, SETUPS-CHANGEOVERS stops are labelled MATERIAL CHANGEOVER, OTHER CALIBRATION, WIRE ROLL REPLACEMENT. 8 product codes.

1. What counts as a changeover event
 C1 (primary) = rows with Stop = MATERIAL CHANGEOVER (product/material change, planned).
 C2 (broad) = all rows with StopGroup = SETUPS-CHANGEOVERS (adds calibration and wire roll replacement, which are equipment upkeep, not a product change).
 Both are reported. C1 is the one comparable to BSH/KIT.
2. Duration: StopDuration(min) as recorded. Cross-check against StopEndTime - StopStartTime; mismatches counted and reported, not corrected.
3. Denominators (OEE file, seconds, summed over all 65 shifts):
 D1 = Sum of plannedTime (planned production time).
 D2 = good + slow production time (running time).
 D3 = D2 + C-event time (running + changeover, analogue of "share of used time").
 D4 = all stop time in the downtime file (changeover share of stops).
 Shares: C/D1, C/D2, C/D3, C/D4 each for C1 and C2. No denominator chosen after seeing results; all are reported.
4. Handling: all 65 shifts and 635 rows are used, no exclusion. Shifts without any downtime row are counted and listed as a count. Downtime rows are joined to OEE shifts by date only. Rows whose date has no OEE shift are counted and reported, not dropped silently.
5. Per-product breakdown: Productcode on each downtime row is taken as given. Order rows by StopStartTime. A "transition" for a MATERIAL CHANGEOVER row = (Productcode of the nearest preceding row of a different date-time with a different or same code, this row's code). This is INFERENCE: the file does not say if the code on a changeover row is the product before or after. Report counts and minutes by (previous code -> row code) and also by row code alone.
6. Ambiguities to report as found: whether times are operator-entered or machine-detected (source says MES + maintenance logs, event classification is internal), whether plannedTime excludes breaks, whether changeover rows overlap other stops, time zone/date alignment, product-code typos (e.g. Greek characters in 9KK25H).
7. Labels: MEASURED = sums from the files. INFERENCE = transitions, any reading of what plannedTime includes. This is a continuous brick line (heavy clay), not an F&B multi-SKU planning plant, with no orders, demand or setup matrix. It is a measured changeover-share data point only, not a planning dataset.
