# Dataset #1: fruit-based beverage lot sizing (download and verification only)

User decision (10:05 PM Nov 29, via the parent): use dataset #1 only; licence confirmed from the source before use and recorded verbatim; scope is download and verify against the description. No planning model, no G7 to G10.

## Source and licence (read 2026-11-29)
- Article: Piñeros, Toscano, Ferreira, Morabito, "Datasets for lot sizing and scheduling problems in the fruit-based beverage production process", Data in Brief 35:106810, 2021. https://pmc.ncbi.nlm.nih.gov/articles/PMC7875836/ . The PMC record reads: `License: http://creativecommons.org/licenses/by/4.0/` (this is the article's licence).
- Data: Mendeley Data, DOI 10.17632/j2x3gbskfw.1, https://data.mendeley.com/datasets/j2x3gbskfw/1 . The HTML page as fetched by the tool shows no licence text. The same repository's own public record (https://data.mendeley.com/public-api/datasets/j2x3gbskfw) carries, verbatim: `"data_licence": {"url": "http://creativecommons.org/licenses/by/4.0", "category": "Creative", "short_name": "CC BY 4.0", "full_name": "Creative Commons Attribution 4.0 International"}`. So the data licence is CC BY 4.0, from the source's own metadata, not from a third party.
- Attribution is required for reuse. The data files are not copied into this repo (re-download from the DOI); only the verification script and its result are.

## Download
Four files, sizes and sha256 equal to the values the Mendeley record lists (all four matched):
Dataset_G1.xlsx 108179 B sha256 8f06954c2c88850041888cc0eb97ee25b8116661a0b7f3fe78c68c37d6fdb009; Dataset_G2.xlsx 108358 B 2a57450a568832709803daa88e6fed99a7ffd80f610a6f67bd8f4c3761c1ba33; Dataset_G3.xlsx 110075 B 4a5044591a30466aaba6f12c83b3ca59192446dd0028e09e6a8e2a736ee674e7; Dataset_G4.xlsx 110158 B f274a23989a6b6fa3c19709e18597d9f4ecfa5dd5facf1778f6d6534acdf4490.

## Verification against the article (benchmarks/verify_fruit_dataset.py, result docs/fruit-dataset-verify-result.json)
Measured, all 92 sheets read:
- 92 instances = 4 groups x 23, as the article states. Each group is one workbook with 23 sheets named G<g>-<n>.
- |J|, |M|, |T| of every instance equal the article's Table 3 for the same instance number (all 92). Block shapes match |J|, |M|, |T| in every sheet.
- G2 capacity equals 0.9 x G1 capacity (within 1 minute of rounding) and demand and changeover data equal G1, for all 23 instances (article Table 8).
- G3 capacity and demand equal G1; every G3 h+ lies in [0.5, 2].
- Zero diagonals on all three changeover/cost matrices, non-negative demand.
Deviations from the description (measured, 17 findings, not explained here):
- Triangle inequality: the article says the changeover times satisfy it. Stage-II changeover times b^II violate it in instances 21, 22 and 23 of every group (12 findings: G1-21 at items (5,4,13), G1-22 at (2,5,16), G1-23 at (12,3,14), and the same in G2, G3, G4). b^I and the costs c pass in all 92.
- G3 backorder cost: the article gives h- = 20 h+ + Max[c_ij]. With Max taken over the whole cost matrix of the instance, 195 of 200 G3 items match within 0.5; 5 do not (G3-3: 1 item, G3-6: 4 items, differences 0.6 to 5.5). The reading "Max over the whole matrix" is my interpretation; per-row and per-column maxima matched only 61 and 63 of 200.
Not checked, with reasons: G4 relations to G1 (not run), the real-versus-generated classification of parameters in Table 2 (cannot be told from the data), the article's Table 5 penalties (not run). No planning model was built or solved on this data.
