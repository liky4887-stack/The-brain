# P1-1 experiment result: inventory-state reformulation + (l,S) cover rows

Date: 2026-12-08. Spec: p1-specs-2026-12-08.md (owner-approved 18:19). Branch: feat/inv-state @ d1d23b5 (on main 46a973f). Flag: BRAIN_INV_STATE, default off.

## Verdict (as written before the numbers)

CONFIRM, per the pre-stated criteria: root LP bound improved on a majority of the measured instances (4 of 5), integer objective never worse, no instance slower than 2x, default-path bit-identity unit-tested. The branch is proposed for the owner's merge decision (merge still needs his own explicit line; the flag defaults off either way).

## Criteria (stated before the run, unamended)

- CONFIRM if ALL: (a) root LP relaxation bound smaller (gap) on a majority of instances; (b) objective never worse on any instance; (c) no instance >2x slower; (d) default-path bit-identity.
- KILL if ANY fails.

## Measured (synthetic constructed instances; 7-day bucket MIP, HiGHS, mip_rel_gap=0, time_limit 60s, Python 3.10 local, CI pins)

| Instance | Rows added | Root LP bound off | Root LP bound on | LP improved | Integer obj off = on | Slowdown (on/off) |
|---|---|---|---|---|---|---|
| d1-c0 (seed 0, util 0.5) | 333 | 1449.8066 | 1667.0771 | YES (+15.0%) | 1735.820 = 1735.820 | 0.06x |
| d1-c1 (seed 1, util 0.5) | 294 | 1354.2212 | 1518.0456 | YES (+12.1%) | 1540.530 = 1540.530 | 0.64x |
| tight-11 (seed 11, util 0.9) | 63 | 444.9291 | 450.4723 | YES (+1.2%) | 498.708 = 498.708 | 1.35x |
| tight-22 (seed 22, util 0.95) | 64 | 7011687.5862 | 7011687.5967 | no (within 1e-6 rel) | 7011787.605 = 7011787.605 | 0.85x |
| mid-33 (seed 33, util 0.6) | 63 | 399.9659 | 405.6531 | YES (+1.4%) | 405.660 = 405.660 | 0.42x |

Raw JSON: /tmp/p11_results.json (script /tmp/p11_measure.py, both preserved).

## Facts, no inferred causes

- The reformulation adds per-day balance rows (x_t + e_{t-1} - lo_{t-1} + lo_t - e_t = dem_t) and cover rows (x_t <= R_t y_t + lo_{t-1}, R_t = remaining demand from day t), one row per SKU-day each; row counts above.
- LP improvement is largest on the two high-SKU D1 configs (+15.0%, +12.1%) and small but positive on tight-11 and mid-33; on tight-22 the bound moved +0.0105 absolute (inside the 1e-6 relative tolerance, scored not-improved).
- Integer objectives identical on all five; solve times 0.06x-1.35x (sub-second measurements; the 0.06x is noise-level in absolute terms).
- Default-path bit-identity: unit test asserts flag-unset and flag="0" build the identical model (row count, cost vector, RHS) on three plants.
- Exactness with inv0/extra_due_day0 (the rolling-window case v3 rejects) is unit-tested: same integer optimum with opening stock 30% and backlog 5% on three SKUs.
- One defect was found and fixed during development before any measurement: the first balance-row draft omitted the -lo_{t-1} term (outstanding shortfall), which cut served-shortfall plans; caught by the same-optimum test on seed 22, fixed, all 4 tests + 17 neighboring tests green after.

## Scope notes and deviations from the spec's letter

- The spec described cover cuts "generated only at the root, only for violated fractional points, capped at a fixed cut budget". Implemented as STATIC rows instead: our HiGHS wrapper builds the model once and has no lazy-constraint callback surface. The family is the same and small (one per SKU-day). Disclosed per the no-silent-deviation rule.
- Instance set: 5 constructed synthetic configs (2 D1-measurement configs, 2 capacity-tight, 1 mid). The 19 benchmark stage-gate tests are not bucket-MIP instances and were not re-run as data for this criterion. Unit gate: 4/4 new tests + 17/17 neighboring linking/shelf-life tests.
- Criteria were not changed after seeing data. No default, solver, or limit touched; the flag defaults off.
