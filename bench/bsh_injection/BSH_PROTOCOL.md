# BSH injection-moulding plant set: protocol (written and committed BEFORE any run)
LABEL (on every report): "real plant records (BSH), changeover times plant-derived, measurement unconfirmed".
Results are worded "on an injection-moulding plant with standard changeover times", never "on measured data".
Data: Zhang, Wang, Yao, Zhang, Zenodo https://zenodo.org/records/24548679 (concept record https://zenodo.org/records/16601167), licence cc-by-4.0 (Zenodo API metadata). DOI 10.5281/zenodo.24548679. Dataset.zip md5 7b61808dfba811506e20f152b302d545, README.pdf md5 318f4d7f398086dcdffc8259ab671d64.
Raw data is NOT committed and not printed in logs. Committed: this protocol, mapping code, result summaries, DOI and hashes.
Engine: main c3dda1e7 defaults untouched (chg_allowance 0.15, bucket 30 s, day stage 8 s). No solver, weight, default or tolerance change. No tuning. Nothing merged.

## What the source says (README.pdf) and what it does not
- Says: "derived from real-world industrial production records", identifiers anonymized, changeover_time.npy = component-to-component sequence-dependent changeover time in minutes, matrix[i][j] = destination i, preceding j; time axis is production seconds (non-production periods excluded); 14-calendar-day window = rolling_window_mapping_verified.csv; demand rows at a snapshot are selected inside the window inclusive of both ends; identical (product, time) rows are separate records and are NOT deduplicated.
- Does not say: whether changeover times are directly measured or plant standards. INFERENCE/HYPOTHESIS only: the matrix has 33 distinct values over 17,292 off-diagonal cells, so it is probably composed from categories (mold change, material purge) rather than one reading per pair. Not fact.

## Instances (fixed now)
Primary: scope_4M (39 products, 4 machines M006 M007 M010 M012), period Aug, snapshot epoch 0, window [0, 864000] s = 10 engine days.
Pre-declared extras, same mapping, nothing else varies: scope_4M Oct epoch 0, scope_4M Nov epoch 0, scope_7M Aug epoch 0 (window end from rolling_window_mapping_verified.csv; if the 7M scope mapping needs a rule not written here, it is reported as not run, not improvised).
One engine day = 86400 production seconds, capacity 1440 min per machine-day (production-seconds axis is continuous by the README).

## Mapping decisions (each with its reason, fixed before outcomes)
1. Items = components (Lp...), not products. Reason: README "each component type corresponds to a product type in the DRL formulation"; cycle time, tooling and the changeover matrix are per component.
2. Product demand netted per product against initial stock: cumulative required R_p(t) = max(0, cumulative demand_p up to day t - stock_p), increments per day; a component receives the summed increments of all parent products (shared components aggregate). Reason: stock is given per product, README says expected in-process output is already in stock. Products absent from initial_stock file: stock = 0 and listed in the report (INFERENCE, not stated in README).
3. Demand due: row with req_time_sec s is due at end of engine day ceil(s/86400), minimum 1. Only rows with req_time_sec <= window end (inclusive) are used. Later rows are known but outside the window and dropped (counted in the report). Reason: README window rule; whole-day buckets are the engine's resolution.
4. Components with NO eligible machine in the scope are excluded, as the README states for out-of-scope components; they are listed. Their parent products are still planned for the components that remain. Reason: README sec 2.1. Eligibility: tooling's Available_Machines intersect scope machines, and machine Material Type >= component Material Type (README: Type-1 machines support both types, Type-0 only Type-0).
5. Processing rate: cycle time (sec per piece) / 60 = minutes per piece, identical across eligible machines (README states p_j,m = p_j).
6. Changeover: rule from=a to=b duration = matrix[b][a] minutes (destination row, predecessor column), diagonal and zero entries omitted. Reason: README indexing note.
7. Two-cavity co-production: scope_4M has no two-cavity pairs (checked, none in scope); not applicable. If a scope has them, they are treated as independent items and the instance is reported with that deviation.
8. NOT modelled (deviation list, reported): machine earliest_release_time and last_component (no carry-over setup from the initial state, machines assumed free at t=0); prerequisite-component safety stock (excluded components); outsourcing and profit terms (the engine does not plan them; the dataset's profit objective is not evaluated); the dataset's own cost objective; crane occupancy; rolling re-planning at later epochs (one window only).
9. Stock handling for the part of required quantity covered by stock: no production planned for it.

## Metrics (independent checker reads only the raw files plus the plan lots)
Capacity violations per machine-day, final shortfall vs required (units and share), changeover minutes in the plan vs the same lots in component-index order vs mean of 200 seeded random orders (seed 0), engine problems, bucket status, wall time. Changeover counted only between consecutive lots inside one machine-day.
Shortfall: not presented as engine evidence until separated into causes: capacity (pooled required machine-minutes vs available), mapping (items dropped), time limit, engine behaviour. The pooled required vs capacity ratio is computed from the raw files BEFORE interpreting any shortfall.
All numbers tagged MEASURED / INFERENCE / HYPOTHESIS. One process at a time, tool calls kept active, a run is INVALID if elapsed exceeds solve time by more than 10 s (then re-run, invalid kept and marked).
The 26.6% changeover result is not claimed or tested here; this is a new, separate real-plant check.

## Amendment 1 (checker bug, found on the first primary run 4M Aug, before any other run)
The first run (git 0c8e0b9) reported final shortfall 8,790 of 38,625 required units. The independent checker had not applied protocol item 4: it counted components without an eligible machine in scope as required. Mapping BUG in my checker versus the stated protocol, not an engine result. Diagnosis (MEASURED, post-hoc script, engine plan unchanged): engine-mapped required units 29,835, all produced; LP bound with eligibility and capacity (no due dates, no changeovers) can serve all 29,835; pooled required/available machine minutes 0.472. Fix: checker skips components with no eligible machine (eligibility recomputed from raw files). The first output is kept as 4M_Aug_v1_checker_bug.json and labelled; the 38,625 / 8,790 figures must not be quoted as engine shortfall. Nothing else changed: same engine settings, same mapping.

## Amendment 2 (mapping bug, found on the pre-declared extra run 7M Aug; written before the rerun)
Protocol item 6 said zero entries are omitted. The engine treats a missing rule between two components on one machine-day as "no changeover rule" and drops that machine-day sequence (7M Aug: 2 machine-days, problems M001 day 4 and day 7, component pair Lp0040 -> Lp0041, an explicit 0 in the matrix). That is my mapping bug: an explicit 0 minute changeover is data, not "no rule". Fix (only change): every off-diagonal pair gets a rule, zero-duration where the matrix says 0 (the model allows duration >= 0). Reruns: 4M Aug, 4M Oct, 4M Nov, 7M Aug with the fix; v1 outputs (git 7b34684) are kept in v1/ and labelled. The 7M Aug v1 figures (required 75,392; shortfall 37,790; bucket time limit reached) must not be quoted as engine evidence: cause not yet separated.
Item 7 stands: 7M has ten two-cavity products (Up0049 Up0050 Up0051 Up0052 Up0046 Up0047 Up0122 Up0123 Up0048 Up0175) treated as independent items (deviation, reported).

## Results files
benchmarks/results/bsh/*.json (final, after amendments 1 and 2, git 6c3fe47 code); v1_superseded/ holds the earlier outputs (checker bug and missing zero rules), labelled and not to be quoted. benchmarks/bsh_diag.py is the post-hoc diagnostic from amendment 1 (reads the plan, does not change it). Aggregates only; no raw dataset rows.
