# Matrix summary (SYNTHETIC, invented company 'Nordvik Metalworks')

Strict rerun = run5 (CI run 46496103420, code SHA 5a7f19b; run4 46495004826 at 6c68d62 has identical explain numbers). Strict rule = equal line count AND |total explain units - audit units| < 1. Per-line detail: whole-unit-equal = explain's printed whole number equals round(audit units).

| scenario | explain lines / audit lines | whole-unit-equal lines | max abs diff per line (unrounded) | total diff (explain - audit) | STRICT | assignments d06d0d5 == head | assignments head == head again | bucket statuses/obj/gap equal base vs head |
|---|---|---|---|---|---|---|---|---|
| base-u80-s11-w14 | 1 / 1 | 1 of 1 | 0.133 | +0.133 | PASS | True | True | True |
| base-u80-s11-w7 | 14 / 14 | 12 of 14 | 0.500 | +0.467 | PASS | True | False | True |
| base-u80-s12-w14 | 1 / 1 | 1 of 1 | 0.143 | -0.143 | PASS | False | False | True |
| calprobe-u80-s11-w14 | 1 / 1 | 1 of 1 | 0.133 | +0.133 | PASS | True | True | True |
| onhandprobe-u80-s11-w14 | 1 / 1 | 1 of 1 | 0.133 | +0.133 | PASS | True | True | True |
| over-u115-s11-w14 | 31 / 31 | 31 of 31 | 0.400 | -1.896 | FAIL | True | True | True |
| tight-u100-s11-w14 | 20 / 20 | 20 of 20 | 0.333 | +1.855 | FAIL | True | True | True |

STRICT result: 5 of 7 pass, 2 FAIL (tight-u100-s11-w14 +1.855, over-u115-s11-w14 -1.896). In both, line sets are identical and every line equals the audit after whole-unit rounding; the totals differ because explain prints whole units per line. Treated as a MISMATCH under the strict rule, as the user decided. In base-u80-s11-w7, 2 of 14 lines differ by 1 printed unit from the audit (audit values ending .5, e.g. 160.5 and 1710.5; float noise in explain's subtraction moves them across the tie) although the total passes.

Solver digest: same code run twice gives different assignment digests in base-u80-s11-w7 (head vs again) and base-u80-s12-w14, so the solve is not bit-reproducible run to run in those two (CP-SAT multi-worker ties, and a 60 s wall limit for the w14 row). This was true before the change (d06d0d5 code) and is not caused by it. d06d0d5 vs head assignments are identical in 6 of 7 scenarios; the exception is base-u80-s12-w14, which also differs head vs head again. KPIs match to 1e-9 in all 7; exact string equality fails by 1 ulp in backlog_units_end in some rows (set-order float sum).

Static import proof (benchmarks/synth_v2_imports.py): no brain_core module outside explain/ and copilot/ imports them; none from rolling, solvers, compiler, jobshop, lotsizing, staffing, ingest, decompose, guards, validation.

CI runs: run1 46491626490 (e4adcfa), run2 46492126676 (330e247), run3 46492899077 (2bc06dd), run4 46495004826 (6c68d62), run5 46496103420 (5a7f19b).
