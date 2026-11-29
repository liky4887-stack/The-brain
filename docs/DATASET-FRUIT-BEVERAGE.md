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

## Second pass: the 17 findings, G4, Table 2, Table 5 (read-only)

Source text: Pineros et al., Data in Brief 35:106810 (PMC7875836), as fetched on 2026-11-29. Script: `benchmarks/verify_fruit_dataset_2.py`; result: `docs/fruit-dataset-verify2-result.json`. No model was built. The dataset is kept as a benchmark and is NOT used for any model or claim until the "unexplained" items below are resolved. "Explained by the source" means the article text supports it. A guess about cause is not an explanation.

### The 12 triangle-inequality findings: all 12 UNEXPLAINED
The article says b^I and b^II "were generated ensuring the validity of the triangular inequality". The files break that for b^II (not b^I, not c) in instances 21, 22, 23, identically in G1, G2, G3 and G4 (b^II is the same in all four groups). Measured violations (excess = b_ij - b_ik - b_kj, in minutes):
- G1/G2/G3/G4-21: 2 triples, max excess 3, example (i,j,k) = (5,4,13).
- G1/G2/G3/G4-22: 1 triple, excess 7, (2,5,16).
- G1/G2/G3/G4-23: 2 triples, max excess 28, (12,3,14).
No sentence in the article allows an exception. Status for each of the 12 (3 instances x 4 groups): unexplained. Likely a single source defect copied into all groups, but that is an inference, not measured.

### The 5 G3 h- findings: 4 EXPLAINED by the source, 1 UNEXPLAINED
Article Table 8: h- = 20 x h+ + Max[c_ij]. The article does not say over which indices Max runs. My first reading (max over the instance's cost matrix) gave 5 mismatches (G3-3 item 3, and 4 items in G3-6). Test of two readings, allowing for the rounding of the published h+ and h- (h+ is shown with 2 or 8 decimals):
- Max = 10 (the c_ij scale constant of Table 5, c_ij = 10 x b/max b): fits 164 items together with the matrix reading, and all 4 G3-6 items. In G3-6 the largest c is 8.6, but h- fits 20 h+ + 10 (implied Max 9.9995 to 10.0042). So G3-6 items 1-4: explained only under reading "Max = 10 (the scale of c_ij)"; this is a reading the article does not state, and I label it so.
- G3-3 item 3: h+ 1.98665427, h- 45.2233345, implied Max = 5.49. Not 10, not the matrix max (10), not any c value. UNEXPLAINED.
Also: G3-16 and G3-17 (17 items) differ from 20 h+ + 10 by up to 0.1; this is within the rounding of h+ (2 decimals x 20), so explained by rounding. G4 has identical h+ and h- to G3 (same counts, same single unexplained item G4-3 item 3).

### Backorder-cost (c_ij) items, Table 5, G1: results
Formula checked as written: c_ij = 10 x (b^I+b^II) / max over all pairs of (b^I+b^II), 1 decimal.
- Matches for every off-diagonal pair: instances 3, 4, 5, 9, 10, 14 to 23.
- Real instances 7, 8, 12: h+=10, h-=100, c_ij=1, ct=1 hold (as Table 5 says). Not a mismatch.
- Instance 6: 0 of 12 pairs match (largest c is 8.6, not 10). UNEXPLAINED.
- Instance 11: 1 of 20 match (largest c 9.8). UNEXPLAINED.
- Instance 13: 14 of 30 match (largest c 9.9). UNEXPLAINED.
- Instances 1 and 2: c is at most 4, 0 of 6 match. UNEXPLAINED (see Table 2 below).
Reading "max over J without i0" was also tested; it fits fewer instances (it does not fit 3, 4, 5, 10, 20, 22).
h- = 10 x h+ holds for all non-real G1 instances within rounding; h+ lies in [10, 20] there.

### Table 2 (real data)
- Article: tc^I=50, tc^II=300, te^I_max=1445, te^II_max=2885, "real for all instances". Files: instances 3 to 23 match. Instances 1 and 2 have tc^I=10, tc^II=50, te^I_max=150, te^II_max=300, pt=20, rho=2.4, h+=10, h-=100. These contradict the article statement. UNEXPLAINED.
- Instances 7, 8, 12 (the real ones): rho=2.4 for all items and cap=8550 hold; b^I and b^II are sequence-independent (one off-diagonal value) in all three.
- Q^I and Q^II: ceil(cap/te) in all instances except 1, 2, 7, 8, 12, where the stored value is the floor (for example 5 and 2 at cap 8550). The article gives no rounding rule: unexplained, small.
- O_mt: the article formula gives a value that no rounding (floor, ceil, round) reproduces in 249 of 322 (m,t) cells; the stored value is higher, by about 1 to 4 lots (G1-1: 12 stored vs 10.44). UNEXPLAINED. Inputs read from the sheet are rounded integers (s_m, ub), which cannot be shown to explain it.
- Generated parameters (rho, ub, lb/ub ratio, s_m, h+): ranges checked only as plausibility against Table 4 and Table 5 distributions; all lie inside the stated ranges. This does not show they were drawn from the stated distributions.
- Cannot be told from the data: which parameters are real in instances 1 to 6, since Table 2 marks them all generated.

### G4 (Table 7 / Table 8)
G4 = G1 with cap x 0.9 and h+, h- of G3. Measured over all 23 instances: cap equals 0.9 x G1 cap (tolerance 1), demand and the b and c matrices equal G1, and h+, h- equal G3, h+ within [0.5, 2]. 0 differences. (Caveat: G4 inherits G3's unexplained h- item and the b^II defect.)
