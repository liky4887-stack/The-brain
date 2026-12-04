# RESULT: bucket-model BUCKET_CHG_MODEL=state vs flat, fresh seeds 121-130 (SYNTHETIC; numbers only)

Spec: docs/BUCKET-MODEL-SPEC.md rev 3 (branch docs/bucket-model-spec fad3f43, CI success run 47329078939). Flag code: feat/bucket-changeover-flag 5239709, CI success run 47329954082. Harness: feat/bucket-chg-ab. Digests for 121-130 pushed before any run. Same box (2 vCPU), fresh process per run, 30 s budget (bucket 24 s, seq 6 s), linking-M v1 default, margin 0.15, one rep. Raw rows: rows.jsonl.

Late-lot definition fixed before the run: a demand line is late when cumulative production of its SKU by the end of its due day is below cumulative FIFO demand of that SKU up to that line.

Per seed (late demand lines flat/state; repair moves flat/state):
- 121: late 0/0; moves 0/0; seq ok/ok; wall 0.58/0.20 s
- 122: late 0/2; moves 0/2; seq ok/sequencing problems; wall 0.35/0.30 s
- 123: late 0/0; moves 0/0; seq ok/ok; wall 0.94/0.42 s
- 124: late 0/2; moves 0/2; seq ok/ok; wall 0.47/0.54 s
- 125: late 0/0; moves 0/0; seq ok/ok; wall 0.54/0.45 s
- 126: late 0/3; moves 0/3; seq ok/sequencing problems; wall 0.42/0.27 s
- 127: late 0/2; moves 0/2; seq ok/ok; wall 0.71/0.37 s
- 128: late 1/1; moves 0/0; seq ok/ok; wall 0.53/0.74 s
- 129: late 0/3; moves 0/2; seq ok/sequencing problems; wall 0.30/0.25 s
- 130: late 0/5; moves 0/4; seq ok/ok; wall 0.42/0.97 s

Criteria (fixed before the run) applied:
- P1 total late lots lower under B (state): flat 1, state 18 -> FAILS.
- P2 B worse on at most 1 seed: B worse on 6 seeds [122, 124, 126, 127, 129, 130] -> FAILS.
- P3 repair moves lower on at least 6 seeds: lower on 0 -> FAILS.
- KILL rule: P1 fails, and B worse on 3 or more seeds -> KILL.
- Secondary S1 (median wall ratio state/flat): 0.84; secondary, does not decide.
Seeds where state was better: [].
VERDICT: KILLED by the pre-stated criteria on the fresh seeds. No cause is claimed. Review-only seeds (106,107,109,110,111-120) were NOT run, since the spec makes the fresh seeds decisive and the gate failed.
Limits: 10 synthetic S instances, one rep each. A gate failure is written "the state model as implemented did not meet the criteria", not as a statement about the hypothesis in general.

## CORRECTION (dated 2026-12-04, added after the verdict above; the original verdict text is left unchanged)
- Spec section 4 of docs/BUCKET-MODEL-SPEC.md (identical in 115f1f2 and fad3f43) also says: "If the baseline A has 0 late lots on most of 121-130 the test has no power; that is reported as INCONCLUSIVE (no headroom), not as confirm." This was missed when the verdict above was written.
- Both rules apply: the KILL criteria are met (P1 failed, state worse on 6 seeds) AND the no-headroom clause is met (baseline flat had 0 late lots on 9 of 10 seeds; late only on seed 128, 1 lot).
- The spec is silent on which rule takes precedence. No precedence is chosen now, because choosing it after seeing the result would be post-hoc.
- MEASURED: flat 1 late lot total (seed 128 only), state 18; state worse on 6 seeds, better on 0.
- What can be said: the state model as built does not help on these seeds. What cannot be said: that the hypothesis is refuted, since these seeds gave the baseline no headroom.
- Approval: the owner's own typed "موافق" on WhatsApp at 1:55 PM EET on 2026-12-04 (after the clause "exactly 2 worse = INCONCLUSIVE" was pushed).
- The late-lot count uses a definition fixed by the worker in code before the run (FIFO cumulative production by due day), not the validator's.
