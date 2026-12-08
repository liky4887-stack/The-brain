# P1-2 experiment result: disaggregated per-line setup linking

Date: 2026-12-08. Spec: p1-specs-2026-12-08.md (owner-approved 18:19). Branch: feat/disagg-linking @ 5335e4a (on main 733c1b9). Flag: BRAIN_DISAGG_LINKING, default off.

## Verdict (as written before the numbers)

KILL, per the pre-stated criteria: the root LP bound did not improve on a majority of the measured instances (0 of 4 improved; the rows only exist on 2 of the 4). All other criteria held. The code stays on its feature branch, flag default off; it is not proposed for merge.

## Criteria (stated before the run, unamended)

- CONFIRM if ALL: (a) root LP relaxation bound improves on a majority of instances; (b) objective never worse on any instance; (c) no instance >2x slower; (d) default-path bit-identity.
- KILL if ANY fails.

## Measured (synthetic constructed instances; 7-day bucket MIP, HiGHS, mip_rel_gap=0, time_limit 60s, Python 3.10 local, CI pins)

| Instance | Rows added | Root LP bound off | Root LP bound on | LP improved | Integer obj same | Slowdown (on/off) |
|---|---|---|---|---|---|---|
| d1-c0 (seed 0, util 0.5) | 0 | 1449.806588 | 1449.806588 | no | yes | 0.97x |
| d1-c1 (seed 1, util 0.5) | 0 | 1354.221206 | 1354.221206 | no | yes | 1.05x |
| tight-11 (seed 11, util 0.9) | 42 | 444.929069 | 444.929069 | no | yes | 1.03x |
| tight-22 (seed 22, util 0.95) | 63 | 7011687.586152 | 7011687.586152 | no | yes | 0.60x |

Raw JSON: /tmp/p12_results.json (script /tmp/p12_measure.py, both preserved).

## Facts, no inferred causes

- On the two demand-bound instances (util 0.5) U == M for every line, so no rows are added; the flag is a no-op there.
- On the two capacity-tight instances 42 and 63 rows are added; the root LP bound is unchanged within 1e-6 relative tolerance on both.
- Integer objectives are identical on all four; solve times within noise (0.60x-1.05x; the 0.60x is a sub-second measurement).
- Default-path bit-identity: unit test asserts flag-unset and flag="0" build the identical model (row count, cost vector, RHS) on three plants.

## Scope notes

- Instance set: 4 constructed synthetic configs (the two D1-measurement configs + two capacity-tight configs chosen so the rows actually trigger). The 19 benchmark stage-gate tests are not bucket-MIP instances; they were not re-run as data for this criterion. Unit gate for the branch: 3/3 new tests plus neighboring linking/rolling tests green (11/11 on test_linking_v3 + test_shelf_life_constraint).
- Criteria were not changed after seeing data. No default, solver, or limit touched.
