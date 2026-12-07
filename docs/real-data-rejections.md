# RD-SLICE-1 rejections and insufficient cases

Date: 2026-12-07. Rule: not-enough = INSUFFICIENT with a measured reason; never silently drop or swap a case.

| Case | Source | Status | Measured reason |
| --- | --- | --- | --- |
| Parmalat | Zenodo 10948000 | INSUFFICIENT (not used) | per frozen spec; earlier analysis: columns do not carry usable per-day demand series for the W1/M1-style backtest |
| nbsdc | NO-LICENSE | rejected | no licence; only CC0 / CC BY 4.0 allowed by the frozen rule |
| Mendeley vgb5k3bvpn | Mendeley Data | PENDING 7:00 AM freeze | host returns HTTP 502 from CI and from the workspace since 2026-12-07 00:24 EET (measured 4x); unreadable at freeze = INSUFFICIENT (unreadable) |
| Mendeley 7x5t3rxx5f | Mendeley Data | PENDING 7:00 AM freeze | same host outage |
| Mendeley dhgbssb8ns | Mendeley Data | PENDING 7:00 AM freeze | same host outage |
| Mendeley h66hb89k6z | Mendeley Data | PENDING 7:00 AM freeze | same host outage |
| Mendeley sb2gxwmt7y | Mendeley Data | PENDING 7:00 AM freeze | same host outage |
| Mendeley ssb5j8f5sz | Mendeley Data | PENDING 7:00 AM freeze | same host outage |
| W1 component-days, Feb-only components | Zenodo 22263092 | excluded from ROP, counted | 8 components with use only in Feb (no Jan history to train on) |
| M1 products 3, 4, 5 | Zenodo 7853252 | excluded from MASE, counted | zero train scale (constant train series; seasonal-naive MAE on train = 0) |
| D1 test orders with unseen cause | Zenodo 17116973 | excluded from MAE, counted | 2 of 41 test orders, cause has no train history |
