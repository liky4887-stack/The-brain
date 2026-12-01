# SET2/SET5 re-attempt with F6 per-machine capacity, 2026-12-01 (class: M v2, link_bom=True, bom_lead_days=1, cap_min_by_line=per-machine)

Mendeley wt4s58xwj3 v5 (CC BY 4.0, anonymised real-derived). Local
runs, not CI: sandbox machine, 5 weekly buckets mapped to day buckets,
chg 0.15, 60 s bucket / 10 s sequencing, bench files from
origin/bench/set-mapping-f6 (5314b8f). Measured attempts, not
benchmark claims; no comparison to any other class or run.
Before rows: ../tablets-set2-5-linkbom-2026-12-01/ (mapping failed on
differing per-machine capacities, code main 3d665e9). After rows here:
engine main 67ccf1c (F6 merged, branch CI green on 3c64f63, run
46571126497), same data sha256
dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2,
same limits and weights.

- SET2 (set2.json): BEFORE mapping failed (OPER002 10 vs OPER006 15
  units/period). AFTER: maps with cap_min_by_line {OPER002: 14400,
  OPER006: 21600 min/day} and solves CLEAN: bucket optimal, day
  sequencing ok, validator 0 problems, 24 lot assignments, backlog 0,
  gap vs bucket relaxation 2.9e-05. Day-level produced units:
  P003 321900, P030 321900, P004 76600, P038 76600, P022 23100,
  P039 23100.
- SET5 (set5.json, productionstages=3): BEFORE mapping failed
  (OPER001/002/005 10 vs OPER006/014 15). AFTER: maps with per-line
  caps and the bucket is optimal, but day sequencing reports 5 honest
  problems: the dataset setup matrix has NO changeover rule for some
  SKU pairs the bucket mixed on a line-day (P003->P004, P004->P022,
  P073->P076, P030->P038). Nothing produced at day level; all demand
  backlog (443700 units). This is a NEW measured finding, previously
  masked by the mapping failure; it is a data/mapping gap (missing
  changeover rules), not an F6 defect: SET2 proves the per-line
  capacity path end to end.
- SET4 unchanged (orphan material P060, adapter refuses; F6 does not
  address it).
