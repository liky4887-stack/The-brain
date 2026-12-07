# Z1-RUN-3 spec - frozen 2026-12-07 before any run

Approval basis: owner delegation 1:29 PM Dec 7 ("You decide instead of me. If you agree, then approved") and 2:58 PM Dec 7 ("Start, find the cause, fix all the errors... re-run only under a NEW spec written before the run with criteria fixed in advance"). I agree; approved under that delegation. The original Z1-RUN-1 KILL (run 47815588479) and the Z1-RUN-2 KILL (run 47827744598) STAND as recorded and are NOT replaced by this run; Z1-RUN-3 is a new, separate verdict on the harness with fixes 1-3.

## 1. What changes relative to Z1-RUN-2

Only the harness encoding fixes of branch fix/z1-circuit-drop (head pinned at run time in the workflow run page), fixes 1-2 per docs/z1-noschedule-diagnosis-2026-12-07.md plus fix 3 (ceil fractional machine releases) found in Z1-RUN-2:
1. end-within-horizon enforced only for produced components;
2. circuit source-node self-loop (a machine may produce nothing);
3. machine releases ceiled, not rounded (evaluator compares raw float releases; M002 Oct = 43862.4 s caused Z1-RUN-2's only violation cell).
Nothing else: same data (Dataset.zip md5 7b61808dfba811506e20f152b302d545), same evaluator (A6, unchanged), same baselines (B1/B2, unchanged), same objective including the POST-HOC WSETUP queueing multiplier disclosed in Z1-RUN-1 (kept unchanged so the runs differ only by the fixes), same time limits 10/20/30 s, workers=1, seed=42, same scopes x repeats (3 scopes x 3 repeats x 68 epochs = 612 run-cells, 204 per repeat).

## 2. Criteria (fixed before any number is seen; identical to the frozen 4.6 of Z1-RUN-1 and the Z1-RUN-2 spec)

CONFIRM (all must hold): zero hard-constraint violations in all 68 x 3 epoch-scope runs; AND the engine has lower weighted tardiness than B1 in at least 75% of epoch-scope runs (sign test, report p, labelled optimistic - epochs overlap), with median relative reduction of at least 10%; AND the engine's median total changeover minutes is not above B2's by more than 10%.
KILL (any one): any hard-constraint violation; OR the engine's weighted tardiness is worse than B1 in 50% or more of runs; OR the engine fails to return a schedule in any run.
UNDECIDED: everything else, reported as undecided.

Repeat rule (same as Z1-RUN-1): 3 repeats; bit-identity of recorded metrics is checked and reported; if repeats are not bit-identical (time-limited CP-SAT is not timing-deterministic) that is disclosed and the verdict uses the per-repeat verdicts, all of which must agree, otherwise UNDECIDED.

## 3. Labels and disclosures carried on the result

REAL-PART-MODIFIED, value-scaling UNKNOWN; crane figures INFERRED-STANDARD (5 distinct values); changeover matrices measured NOT templated (33 distinct time / 98 distinct cost off-diagonal values). Dropped components are scored fully late (weight 0) and counted; over-horizon components (duration > H) can only be dropped - disclosed. A1-A9 harness disclosures of Z1-RUN-1 carry over unchanged. Post-hoc items: the WSETUP queueing multiplier was chosen after a 3-epoch 4M smoke test before Z1-RUN-1 (POST-HOC, unchanged here); the fix was validated on the failing cells before this spec (diagnostic, not criteria tuning).

## 4. Not tested (frozen list, unchanged)

food or beverage sequencing; processing-time variability; lead-time variability; comparison with what the plant actually did (no executed schedule); real stock-outs; BOM change over time.
