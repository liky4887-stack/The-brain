# Scenario comparison (SYNTHETIC data)

Class: data=SYNTHETIC; seed=5; days=5; base_cap_min=1440.0; bucket_time_limit_s=20.0; sequencing_time_limit_s=5.0; seq_num_workers=1; code_sha=299ac8296b9706b89dc1ac7ddee6094302d540f7; machine=Linux x86_64; python=3.10.12; cpu_count=2; concurrency=1; kpi_scale=validator proxy at DEFAULT weights (common scale)

| Scenario | like-for-like | setups | changeover min | late units end | backlog unit-days | early unit-days | proxy cost | bucket status | consistency | replay=validator | plan hash |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base (default weights) | yes | 37 | 1890 | 0 | 0 | 306840 | 2157 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | d7a50eb778 |
| changeovers x4 | yes | 37 | 1890 | 0 | 0 | 306840 | 2157 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | 50e1836ce4 |
| lateness x0.2 | yes | 37 | 1890 | 0 | 0 | 306840 | 2157 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | 9487283058 |
| capacity +10% | what-if (different capacity) | 37 | 1230 | 0 | 0 | 284130 | 2134 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | ead865ec20 |

Deltas vs the first scenario (base):

| Scenario | d setups | d changeover min | d late units | d backlog unit-days | d proxy cost |
|---|---|---|---|---|---|
| changeovers x4 | +0 | +0 | -0 | -0 | -0 |
| lateness x0.2 | +0 | +0 | +0 | -0 | -0 |
| capacity +10% | +0 | -660 | -0 | -0 | -23 |

Inputs per scenario:

- base (default weights): weights {'setup': 50.0, 'late': 1000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15
- changeovers x4: weights {'setup': 200.0, 'late': 1000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15. setup weight 4x default
- lateness x0.2: weights {'setup': 50.0, 'late': 200.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15. lateness weight 0.2x default
- capacity +10%: weights {'setup': 50.0, 'late': 1000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1584 min, changeover allowance 0.15. capacity raised 10% (different input, what-if)

Notes:
- Statuses are the solver's strings as returned. Gap from the returned plan: not computed (the window result does not carry the dual bound). The solver-reported gap is unverified and not used.
- KPIs use one common scale (default proxy weights). A scenario's own weights shape its plan; they do not change how it is scored here.
- A limit exit means not proven within the limit. Nothing here claims optimality unless stated by the solver and the consistency check.
- Timing and plan hashes are from this machine and run only.

Ranking (like-for-like): ['changeovers x4', 'lateness x0.2', 'base (default weights)']
Ranking is by validator proxy cost at default weights, among scenarios with the same capacity. 'Runner-up' = best measured alternative within the time limits, not a proven second best.
