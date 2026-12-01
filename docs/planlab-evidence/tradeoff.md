# Scenario comparison (SYNTHETIC data)

Class: data=SYNTHETIC; seed=5; days=5; base_cap_min=1440.0; bucket_time_limit_s=20.0; sequencing_time_limit_s=5.0; seq_num_workers=1; code_sha=299ac8296b9706b89dc1ac7ddee6094302d540f7; machine=Linux x86_64; python=3.10.12; cpu_count=2; concurrency=1; kpi_scale=validator proxy at DEFAULT weights (common scale)

| Scenario | like-for-like | setups | changeover min | late units end | backlog unit-days | early unit-days | proxy cost | bucket status | consistency | replay=validator | plan hash |
|---|---|---|---|---|---|---|---|---|---|---|---|
| base (default weights) | yes | 37 | 1890 | 0 | 0 | 306840 | 2157 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | d7a50eb778 |
| Sales first | yes | 38 | 1650 | 0 | 0 | 269456 | 2169 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | 62e9cb979a |
| Production first | yes | 37 | 1890 | 0 | 0 | 306840 | 2157 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | 687f18a805 |
| Warehouse first (low stock) | yes | 55 | 1230 | 0 | 0 | 202567 | 2953 | Optimization terminated successfully. (HiGHS Status 7: Optimal) | consistent | yes | cbcc95f8ee |
| what-if: capacity -10% | what-if (different capacity) | 37 | 1410 | 33224 | 56044 | 265150 | 56046021 | Time limit reached. (HiGHS Status 13: Time limit reached) | not-checked | yes | 084c065b88 |

Deltas vs the first scenario (base):

| Scenario | d setups | d changeover min | d late units | d backlog unit-days | d proxy cost |
|---|---|---|---|---|---|
| Sales first | +1 | -240 | +0 | +0 | +13 |
| Production first | +0 | +0 | +0 | +0 | +0 |
| Warehouse first (low stock) | +18 | -660 | +0 | +0 | +796 |
| what-if: capacity -10% | +0 | -480 | +33224 | +56044 | +56043864 |

Inputs per scenario:

- base (default weights): weights {'setup': 50.0, 'late': 1000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15. engine defaults
- Sales first: weights {'setup': 20.0, 'late': 5000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15. lateness 5x, changeover 0.4x
- Production first: weights {'setup': 400.0, 'late': 1000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15. changeover weight 8x
- Warehouse first (low stock): weights {'setup': 50.0, 'late': 1000.0, 'early': 5.0, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1440 min, changeover allowance 0.15. earliness weight 5000x; stock held is a proxy only
- what-if: capacity -10%: weights {'setup': 50.0, 'late': 1000.0, 'early': 0.001, 'energy': 0.0, 'safety_weight': 0.0}, capacity 1296 min, changeover allowance 0.15. different input (capacity), not like-for-like

Notes:
- Statuses are the solver's strings as returned. Gap from the returned plan: not computed (the window result does not carry the dual bound). The solver-reported gap is unverified and not used.
- KPIs use one common scale (default proxy weights). A scenario's own weights shape its plan; they do not change how it is scored here.
- A limit exit means not proven within the limit. Nothing here claims optimality unless stated by the solver and the consistency check.
- Timing and plan hashes are from this machine and run only.

Not modeled:
- Finance / cash cycle: not modeled in the engine.
- Warehouse capacity: not modeled; early unit-days is only a proxy for stock held.
- Materials: BOM availability is not part of this comparison.
