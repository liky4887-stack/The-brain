# Real-data run spec (PROPOSAL, nothing run)

Status: written spec only. No run starts until the owner replies "موافق" in chat (his rule, 2026-12-01). Real data only: anonymised/rescaled public datasets already in the repo; no synthetic plants, no invented fields, no solver/limit/default change, free GitHub Actions only. Criteria below are fixed BEFORE any run; changing them after seeing results is post-hoc and must be disclosed.

Common question: does the unchanged planner, reading the data through the own master-data layer (MasterDataStore), produce plans that the independent validator accepts and that keep backlog/lateness at or below the already-measured reference rows?
Common checks (all datasets): (C1) importing the dataset tables into MasterDataStore and pulling back gives the same Factory as the direct adapter (snapshot hash recorded); (C2) data-quality findings equal the direct adapter's findings; (C3) validator problems = 0 and the second independent checker finds no capacity violation; (C4) weights, M version and limits recorded and identical to the reference run; (C5) dataset sha256 + licence recorded.
Common kill: any of C1-C5 fails, or a window changes status from the reference (OPTIMAL to time limit) with no input difference.

## D1 Tablets (KIT, Mendeley wt4s58xwj3 v5, CC BY 4.0), MODEL001-003
- Question: do the stored plans equal the already measured reference (tablets/run3) when the data enters via the own layer?
- Metric: backlog units at end, window statuses, plan lines hash vs reference rows (MODEL001 0.3: backlog 16800; 0.15: 0; MODEL002 0.3: 341033; 0.15: 129967; MODEL003: 0 both; from REAL-DATA-DISCOVERY.md).
- Confirm: identical backlog and statuses on every row (deterministic data, single HiGHS thread). Kill: any row differs by one unit or status.
- MODEL004 excluded: 9 of 10 windows hit the time limit, not proven.
## D2 Cable factory S&OP (Mendeley, Pereira 2020, CC BY 4.0 per dataset page)
- Question: same layer-equivalence question; label "S&OP, no changeover".
- Metric: shortfall % vs the recorded reference run (~80.9% shortfall recorded; hypothesis only for its cause).
- Confirm: shortfall equals the reference run within 0 units. Kill: any difference. No new cause analysis in this run.
## D3 Car seats CLSP (Zenodo, Colmenar 2024)
- Origin real-vs-generated UNCONFIRMED: results are labelled "dataset of unconfirmed origin", never "real plant". Run only layer equivalence (C1-C5) against the v2 reference; no business claim.
- Confirm/kill as D2.
## Out of scope until a licence/access answer exists
nbsdc.cn workshop data (licence not visible), restricted Zenodo 16601168, anything without due dates or BOM (REAL-DATA-DISCOVERY.md).
## Parallelism
D1-D3 are independent CI jobs (separate runners, one solver thread each). Compute: free GitHub Actions only; if a job exceeds limits it is recorded as a measured limit.
## Not claimed
Equivalence is a data-plumbing check, not a new accuracy result. "Accurate, not probabilities" = validator-checked plans on the data above; no savings forecast, no claim about any real plant.
