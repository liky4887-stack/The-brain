# Pre-registered protocol: linking-M v3 vs v2, all windows, tablets instances (2026-12-01)

Status: PRE-REGISTERED. Committed and pushed before any run. Isolated branch `bench/public-benchmarks-2026-12-01`; NEVER merged to main. No product/solver/default/tolerance/weight change (default stays v2; v3 is the existing opt-in env switch BRAIN_LINKING_M=v3). No spend, no accounts. Authorised by the parent (owner agrees), 10:00.

## 1. Question
Does BRAIN_LINKING_M=v3 (exact extended reformulation, same optimum as v2) change bucket proofs AND plan quality across every window of the rolling plan, on every tablets instance whose configuration v3 accepts? Stop rule (parent): if v3 closes windows but plan quality is worse, record it and keep v2. A faster proof alone is not a win.

## 2. Scope and eligibility
- Dataset: Mendeley wt4s58xwj3 v5 (CC BY 4.0, anonymised real-derived, never "real plant validation"), sha256 dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2 (verified at run start).
- In scope (v3 accepts the config): MODEL001, MODEL002, MODEL003, MODEL004 under the rolling harness (tablets_run.py path: default weights, no shelf_days, link_bom False). Verified by reading two_level.py: v3 rejects only priority_weighting, enforce_maxlateness, safety_weight>0, shelf_days, link_bom; DEFAULT_WEIGHTS has none of these.
- SET1-SET5: their measured configuration is link_bom=True (tablets_set_adapter, 5c28af7/5314b8f). v3 rejects link_bom. Listed as "unmeasured: flag conflict (link_bom)". Not worked around, product not edited. Each gets a recorded one-shot build attempt under v3 that must raise the documented NotImplementedError (evidence of the conflict), no solve.
- Note: the v3 docstring says inv0/extra_due_day0 must be empty, but the code (two_level.py ~l.382-395) handles opening stock and backlog (FIFO), so later rolling windows are buildable. If any window raises, it is recorded as "unmeasured: v3 raises" with the message.

## 3. Pinned configuration (identical both arms)
- Product code: brain_core from main f596a24; this branch = f596a24 + bench/ only.
- MODEL factory: tablets_adapter.py @ ee1ab1a (feat/tablets-real-data, UNMERGED harness, file sha256 bbcc6406...); rolling driver and raw_check imported from tablets_run.py @ ee1ab1a (file sha256 ae7b2d80...). Bench wrapper only records data; it patches nothing that changes a result (see 4).
- Stack: venv numpy 2.2.6 / scipy 1.15.3 (bundled HiGHS 1.8.0, the one the product path runs; highspy 1.9.0 is not used by the product path) / ortools 9.12.4544 / pydantic 2.11.7 / openpyxl 3.1.5 (not pinned by The-brain), Python 3.10.12.
- Rolling class: window 10, freeze 5, 10 windows (50 periods), chg_allowance {0.15, 0.3} (both classes the earlier full runs used; 0.15 = Brain default), weights 50/1000/0.001, mip_rel_gap=0.0, threads = HiGHS default, no seed, ONE sample per arm/instance/chg.
- Time limits: bucket 60 s per window (the product default, stated), sequencing 10 s (CP-SAT, as the earlier runs). Same for both arms. No 600 s rerun in this task (optional per instruction; not done unless a v2 limit-exit window needs it and time allows; if done, labelled separately).
- Machine: this bench box, 2 vCPU x86_64, ~1 GB RAM. Runs SEQUENTIAL, one process at a time, so wall times within this table are comparable to each other only. Not comparable to the 4-CPU GitHub-runner rows.
- Arm order per (instance, chg): v2 then v3, alternating nothing else; nothing else runs concurrently.

## 4. Recording
- Per window (both arms): bucket status, objective (product-recomputed), dual bound, gap (primary (obj-bound)/|obj|, secondary (obj-bound)/max(1,|bound|), same definition as the 9:59 formulation study), HiGHS node count, bucket wall time, MIP size. Captured by a bench wrapper that wraps solve_mip (recording its return dict and timing, then returning it unchanged), applied identically to both arms.
- Window 0 has identical data in both arms, so its bucket numbers are directly comparable. Windows 1-9 start from each arm's own carried inventory/backlog: bucket numbers there are measured per arm, but the objectives are NOT a like-for-like comparison (different state); only status/bound/gap/nodes/wall and the end-of-run plan quality are compared.
- Plan quality per run (identical data, whole 50 periods): rolling brain validator problems and KPIs (res.kpis incl. backlog_units_end, any late/shortage KPIs it emits), seq statuses, and raw_check from tablets_run.py (second checker reading the raw sheets, no adapter or solver code: capacity incl. sequence setups, demand coverage, backlog units, dataset-cost recomputation setup/holding/backorder, FIFO age). Late units are reported as measured from raw_check backorder terms/backlog and brain KPIs; I will state exactly which fields exist and not invent any.
- Independent feasibility: raw_check covers feasibility of each final plan against the ORIGINAL raw data (v3 plans included). The bucket-level checker (bucket_check.py) is additionally run on window 0 of each instance (original v2 model, v3 x mapped as in the 9:59 study) if the dump succeeds.
- Checksums: SHA256SUMS over all result files; raw logs kept.

## 5. Verdict rules (fixed now)
- v3 "better" only if: windows proven at least as often, AND on raw_check no worse on backlog_units_end and no worse on dataset total cost (setup+holding+backorder) for that instance/chg, AND no new validator problems. Mixed or worse plan quality => record and keep v2.
- Differences of rolling plans between arms are single-sample; CP-SAT/HiGHS limit-exit runs are not bit-reproducible, so small deltas are stated as within an unmeasured noise band, not as wins.
- Labels: measured / hypothesis / unverified / judgment. CG stays closed; MODEL003 "224" if mentioned: "224, conditional on unit = days, unverified". SET4/P060 is an orphan material, neither produced nor consumed.

## 6. Deliverables
bench/public-2026-12-01-v3-vs-v2/results/: per-run JSON (per-window rows + plan quality), logs, window-0 checker verdicts, SHA256SUMS, summary; mirrored to monolith-results. ONE report.
