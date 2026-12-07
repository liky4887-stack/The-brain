# RD-SLICE-1 rejections and insufficient cases

Date: 2026-12-07. Rule: not-enough = INSUFFICIENT with a measured reason; never silently drop or swap a case.

Freeze note (owner instruction, 2026-12-07): the freeze reference was 7:00 AM EET as agreed; the owner actually lifted the freeze at 3:02 AM EET ("start the work now, no need to wait for 7:00"). The Mendeley retry below ran at 3:02-3:03 AM EET, after that lift.

| Case | Source | Status | Measured reason |
| --- | --- | --- | --- |
| Parmalat | Zenodo 10948000 | INSUFFICIENT (not used) | per frozen spec; earlier analysis: columns do not carry usable per-day demand series for the W1/M1-style backtest |
| nbsdc | NO-LICENSE | rejected | no licence; only CC0 / CC BY 4.0 allowed by the frozen rule |
| Mendeley vgb5k3bvpn | Mendeley Data | INSUFFICIENT (unreadable) | retry at 2026-12-07 03:02-03:03 EET after the owner lifted the freeze at 3:02: public-api/zip download ends at HTTP 502 (16-byte error body); 502 from CI and workspace since 00:24 EET, measured 6x total |
| Mendeley 7x5t3rxx5f | Mendeley Data | INSUFFICIENT (unreadable) | retry at 2026-12-07 03:02-03:03 EET after the owner lifted the freeze at 3:02: public-api/zip download ends at HTTP 502 (16-byte error body); 502 from CI and workspace since 00:24 EET, measured 6x total |
| Mendeley dhgbssb8ns | Mendeley Data | INSUFFICIENT (unreadable) | retry at 2026-12-07 03:02-03:03 EET after the owner lifted the freeze at 3:02: public-api/zip download ends at HTTP 502 (16-byte error body); 502 from CI and workspace since 00:24 EET, measured 6x total |
| Mendeley h66hb89k6z | Mendeley Data | INSUFFICIENT (unreadable) | retry at 2026-12-07 03:02-03:03 EET after the owner lifted the freeze at 3:02: public-api/zip download ends at HTTP 502 (16-byte error body); 502 from CI and workspace since 00:24 EET, measured 6x total |
| Mendeley sb2gxwmt7y | Mendeley Data | INSUFFICIENT (unreadable) | retry at 2026-12-07 03:02-03:03 EET after the owner lifted the freeze at 3:02: public-api/zip download ends at HTTP 502 (16-byte error body); 502 from CI and workspace since 00:24 EET, measured 6x total |
| Mendeley ssb5j8f5sz | Mendeley Data | INSUFFICIENT (unreadable) | retry at 2026-12-07 03:02-03:03 EET after the owner lifted the freeze at 3:02: public-api/zip download ends at HTTP 502 (16-byte error body); 502 from CI and workspace since 00:24 EET, measured 6x total |
| W1 component-days, Feb-only components | Zenodo 22263092 | excluded from ROP, counted | 8 components with use only in Feb (no Jan history to train on) |
| M1 products 3, 4, 5 | Zenodo 7853252 | excluded from MASE, counted | zero train scale (constant train series; seasonal-naive MAE on train = 0) |
| D1 test orders with unseen cause | Zenodo 17116973 | excluded from MAE, counted | 2 of 41 test orders, cause has no train history |

## B1 benchmark (spec docs/b1-benchmark-spec.md, frozen reference table bench/b1/reference_table.json)

| What | Source | Verdict | Why |
| --- | --- | --- | --- |
| B1 abz9 (family D) | JSPLIB instances.json vs job_shop_lib (MIT) | DROPPED | sources disagree: JSPLIB bounds ub 679 / lb 661 (unproven) vs job_shop_lib optimum 678 (proven); dropped per the B1 reference rule |
| B1 e-la22 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [880, 880] vs B&G [832, 882, 887]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 e-la24 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [908, 908] vs B&G [881, 909, 913]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 e-la25 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [936, 936] vs B&G [894, 941, 955]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 e-la34 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [1599, 1599] vs B&G [1592, 1604, 1609]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 e-la38 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [1141, 1141] vs B&G [1019, 1144, 1146]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 e-la40 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [1144, 1144] vs B&G [1034, 1150, 1174]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 r-la02 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [529, 529] vs B&G [529, 530, 534]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 r-la24 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [775, 804] vs B&G [775, 808, 818]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 r-la27 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [1085, 1090] vs B&G [1085, 1091, 1101]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 r-la36 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [1023, 1023] vs B&G [1016, 1030, 1034]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 r-la38 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [954, 954] vs B&G [943, 962, 973]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 r-la39 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [1011, 1011] vs B&G [966, 1024, 1018]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 mk10 (family E) | fjsp-instances.json vs Behnke & Geiger 2012 | DROPPED | sources disagree: json [175, 197] vs B&G [165, 197, 214]; family E itself NOT-APPLICABLE (no FJSP engine path) |
| B1 family F (lot sizing) | lemoine-or / suerie.de / Mendeley tm5kj48jfg | NOT-TESTED-LICENSE | lemoine-or keeps upstream data licenses (NOASSERTION, not verified accepted); suerie.de states no license; Mendeley record is CC BY 4.0 (accepted) but the spec requires EACH source license accepted and forbids swapping the set |
| B1 family A (ATSP) | TSPLIB | NOT-APPLICABLE | no faithful engine path: Z1 circuit is an open path from a fixed initial state with a free return arc plus a drop option; ATSP needs a closed tour; cvrp path is symmetric; engine not adapted per spec |
| B1 family C (WT+SDST) | cicirello wtsds (MIT) | NOT-APPLICABLE | no engine path: solve_cpsat has tardiness but no setups; Z1 harness has setups but a weighted-completion objective; engine not adapted per spec |
| B1 family E (FJSP) | SchedulingLab/fjsp-instances (MIT) | NOT-APPLICABLE | no engine path: brain_core.jobshop has fixed routes (classic JSP); FJSP needs per-operation machine alternatives; engine not adapted per spec |
