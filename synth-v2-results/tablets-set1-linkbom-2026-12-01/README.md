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
