# Mendeley six cases - reopened as PROFILING ONLY, 2026-12-07

Owner 13:29 EET: the six Mendeley cases recorded INSUFFICIENT (unreadable) during the 00:24-03:03 EET
502 outage are reopened for profiling now that the outage cleared. No engine runs on them; any run needs
its own approved spec first. All six now READABLE (research-profile CI, m6 job, head 47bbe62).

| Case | Dataset | Status | Contents (measured) |
| --- | --- | --- | --- |
| M1 vgb5k3bvpn | Bi-objective scheduling of a no-wait flexible flow | readable (543 KB zip) | instances/*.csv (orders with type, milk_kg, deadline, per-stage per-machine processing p_sX_mY and e_sX_mY columns), exact/subinstance fronts, parameters |
| M2 7x5t3rxx5f | Small bakery manufacturing line (Babor/Hitzmann 2022), BK20 | readable (25 KB zip) | xlsx: Parameters (19 rows) + BK20 (210 rows): machine_id/name/category, employee, shift start/end, product, bowl_time_WT, batches, stage_name - FOOD |
| M3 dhgbssb8ns | SME bakery production data for scheduling, BK50/BK15 | readable (51 KB zip) | xlsx x2: Description + BK50 (448 rows) and BK15 (159 rows), same schema as BK20 plus duration_PT - FOOD |
| M4 h66hb89k6z | Flexible Packaging Scheduling | readable (56 KB zip) | 6 xlsx: machine list (16 rows), process (7), routing (8), film width (8), product type (27), data order (60) |
| M5 sb2gxwmt7y | Coffee roastery hybrid flow shop FIELD production | readable (693 KB zip) | nested zip RKB_coffee_roastery_HFS_dataset.zip (705 KB) not yet opened - FOOD |
| M6 ssb5j8f5sz | Hybrid Digital Twin Dataset - Detergent Plant | readable (629 KB zip) | xlsx Prod_Det 4,613 rows: Start of Transfer, Reactor, Product, Version, Total Load, Load/Analysis Time, raw-material columns (water, triethanolamine, caustic soda, SLES, sulfonic acids) |

Notes: M1's instances carry real column names for a dairy-like flow (milk_kg) but the set is a
benchmark-style instance collection; M5's inner zip still needs a profiling pass if wanted. Everything
above is descriptive only.
