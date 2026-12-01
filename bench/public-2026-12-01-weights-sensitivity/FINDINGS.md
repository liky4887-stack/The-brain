# Weights sensitivity on tablets: findings (measured unless labelled)

Class: anonymised real-derived tablets data (NOT real plant validation), v2 default
formulation, scipy 1.15.3 / HiGHS 1.8.0, 60 s default limit, code SHA b755c2a, machine
e2b.local (2 cpus), runs sequential; light pytest/git/render work ran in parallel with the
fast all-optimal MODEL001-003 cells only (the run rows' "G9 docs work only in parallel" is
slightly loose: it was light, and not during MODEL004 W0 limit-exit cells except one
single-thread G9 measurement script on the second core). Weights changed only through the
bench wrapper, never product code. Full table: `summary.txt`; rows: `results/`.
Weights (setup/late/early): W0 50/1000/0.001, W1 .../0.01, W2 .../0.1, W3 .../1.0, W4 per-instance
dataset medians. 46 runs, 0 errors, 0 raw_check/validator findings in any run.

## Contamination (excluded from movement claims)
Runs with an optimal-inconsistent bucket: MODEL001 chg 0.15 W0, W2, W3, W4 (1 bucket each) and
MODEL002 chg 0.3 W4. Therefore MODEL001 chg 0.15 has NO clean W0 to compare against (only W1 is
clean): no movement statement for that cell. MODEL001 chg 0.3 and MODEL002 chg 0.15 are clean.

## Noise (measured)
All 10 repeat pairs (MODEL001-003 chg 0.15 W0/W2/W4 and MODEL004 W2) are bit-identical in dataset
cost, setups, early and backlog unit-days: noise 0 for optimal-proof cells. The earlier v3-vs-v2
W0 v2-arm artifacts reproduce MODEL001-003 exactly. MODEL004 W0 is a limit-exit cell (9 of 10
buckets at the limit): the earlier-run sample had total 1,042,307 (123 setups) vs 1,114,671 here
(122 setups): noise band >= 72,364 (6.9%) on that cell. No repeat of MODEL004 W0 itself.

## Does dataset cost diverge from the proxy because holding is priced ~0.001? (measured)
At W0, dataset holding is the dominant dataset-cost term on MODEL003 (95.6%: 67.6k of 70.7k) and
MODEL004 (97.7%: 1.09M of 1.11M chg 0.15), 44% on MODEL002 chg 0.15, and ~0.1% on MODEL001
chg 0.3 (backorder dominates there, 99.7%). The proxy prices early at 0.001 so it barely sees
that term: confirmed as a divergence where holding dominates.

## Movement vs W0 (dataset total, all clean unless noted; delta beyond noise = movement)
- MODEL003 chg 0.15: W1 -27,756 (-39%), W2 -39,410 (-56%), W3 -36,784, W4 -44,470 (-63%, but
  9,450 end-backlog units appear). Setups 60 -> 76/125/148/109. chg 0.3: W1 -10,277, W2 -17,412
  (-26%), W3 -15,851, W4 -29,592 (-44%, 15,900 end-backlog units appear; W2/W3 late unit-days
  9,284 -> 11,912).
- MODEL004 chg 0.15: W2 -1,051,052 (-94%) and W4 the same; chg 0.3: W2 -881,721 (-93%), W4
  -881,521. Setups 122-131 -> 317-319. CAVEAT (label: judgment): W0 is a limit exit while W2/W4
  reach proven optimal in 2-6 s, so the gain mixes the weights effect with leaving the limit
  regime. The size (-93/94%) is far above the 6.9% noise band.
- MODEL002 chg 0.15: W1 -851, W2 -539, W3 -794 (all -2..-3%, setups 62 -> 86-92), W4 +2,664
  (+10%, backlog end 129,967 -> 217,800). Deltas are mixed in sign and small: no consistent
  gain. chg 0.3: W1 +2,081, W2 -68, W3 +836 (within +-5%); W4 contaminated, excluded.
- MODEL001 chg 0.3 (clean): W2/W3 -3,982 (-0.6%), W4 -24,866 (-3.7%), W1 +3,420. Backorder
  dominates; small movement.
- Plan quality trade (measured): raising the early weight cuts early unit-days a lot (MODEL003
  chg 0.15 431,060 -> 108,363 at W2) and raises setups (60 -> 125). End backlog is unchanged at
  W1-W3 on MODEL003 chg 0.15, MODEL001 chg 0.3 and MODEL002 chg 0.15, and +0.8% on MODEL002
  chg 0.3 (341,033 -> 343,733); it gets worse at W4 (dataset-median weights).

## Not measurable / limits
MODEL004 W1/W3 not run (time-driven scope cut); MODEL004 W0 not repeated; MODEL001 chg 0.15 W0
contaminated; each cell is one instance, one machine, one limit, so no generalisation.

## Judgment (labelled, not a measured claim)
No default change is recommended from this data. Evidence for a larger early weight is strong on
the two holding-dominated instances (MODEL003, MODEL004) and weak or mixed on MODEL001/002, and
the best value differs by instance. W4 (copying dataset medians) is the worst choice on backlog.
If anything is considered, an opt-in switch, not a default, and only with a wider instance set.
