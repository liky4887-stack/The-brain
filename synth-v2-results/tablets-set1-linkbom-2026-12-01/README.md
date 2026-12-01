# SET1 link_bom mapping attempt, 2026-12-01 (class: M v2, link_bom=True)

Mendeley wt4s58xwj3 v5 (CC BY 4.0, anonymised real-derived), SET1
(two-level: finished P001/P005/P006 on OPER001 consume intermediates
P023/P027/P029 made on OPER005; ratios 4/9/9). Local run, not CI:
sandbox machine, 5 weekly buckets mapped to day buckets, chg 0.15,
60 s bucket / 10 s sequencing, branch feat/bom-window HEAD c21e296
(merged to main at 1baaec0) + bench/set-mapping benchmark files. Result: instance maps and solves (bucket optimal,
validator clean on capacity; exact 9:1 intermediate production);
5 BOM timing findings = cross-line same-day consumption, the known
stage-3b limit (sequencing does not enforce intermediate-before-parent
order between lines). Measured attempt, not a benchmark claim; no
comparison to any other class or run. SET2-5 not attempted yet.

## Stage 3b re-run, same day (code: feat/bom-precedence d680e09, merged to main at 0e502ac)

Same instance, same class, same limits; engine now enforces
intermediate-before-parent order at the minute level (partial flow).
Result: zero BOM timing findings (order enforced and measured via lot
start minutes), at an honest cost: 3 chunks (P005#0 twice + P006#0,
6000 units total) reported "could not be produced inside the horizon"
because the bucket plan's same-day produce+consume mixes are
physically impossible once order is enforced (parents consume
intermediates 9x faster than OPER005 makes them, so a parent lot
planned on the same day as its full-day intermediate lot cannot
run). The stage-3a plan "produced" these units only by violating
physics. End backlog 11100 units vs 0 in the physically impossible
3a plan. Follow-up: intermediate lead time in the bucket plan
(stage 3c) so intermediates are planned one bucket earlier.
Measured attempt, not a benchmark claim; set1-linkbom-stage3b.json.

## Stage 3c lead-time before/after, same day (code: feat/bom-lead e69d35a, merged to main at 3d665e9)

Same instance, same class, same limits; bom_lead_days is the only
difference between the two rows. lead 0: sequencing problems -
3 chunks (6000 units) honestly unproducible, end backlog 11100.
lead 1: status ok, zero problems, zero BOM timing findings, no
unproduced chunks; end backlog 7177.8 is the bucket level's own
capacity-bounded lateness choice (reported through the normal
backlog KPI), not a sequencing failure. P027 overproduction also
drops (115200 -> 97200) because fake same-day pull disappears.
Measured attempts, not benchmark claims; set1-lead0-stage3c.json,
set1-lead1-stage3c.json.
