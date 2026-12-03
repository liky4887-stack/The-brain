# Amendment 1 to PROTOCOL-loom-real-derived.md (written 2026-12-03 18:12 EET, BEFORE any run)
Set: figshare 4982237, CC BY 4.0, real-derived, origin by authors' description (plant not named). Nothing committed. No run has happened.

## Why the subset changed (disclosed)
- Owner-approved first subset: largest 5 typesettings, first 20 machines. It FAILED the load gate: sum of best-machine processing time 3,107,715 min / (20 x 47,054) = 330% (gate 40 to 90%). MEASURED.
- Fix per protocol section 3: add machines, times unchanged. Owner approved option (a) on 2026-12-03 at about 18:11 EET (relayed by Main): top-5 typesettings, first 80 machines (ids 0 to 79), no splitting.

## Amended subset (MEASURED, from adapter.py 80)
- Typesettings: A 494, R 211, D 135, LG 78, IK-A 31 orders. 871 orders have at least one eligible machine among ids 0 to 79; only those are kept.
- Sum of best-machine processing time = 3,031,355.5 min. Gate ratio = 3,031,355.5 / (80 x 47,054) = 80.5% (inside 40 to 90%). Production-only makespan lower bound = 37,892 min.
- Each order runs unsplit on one eligible machine. Split counts are ignored (deviation, stated). Processing times and setup values untouched. Forbidden cells (100000) are infeasible transitions, never costs. Diagonal 1 min kept.

## Changeover upper bound, first (this subset)
- Max finite setup among the top-5 types is 1440 min. A hard ceiling cannot be stated without a schedule length; the full-set ceiling stays 40.8% (ceiling, not a result).
- Baseline on the same subset: authors' schedule restricted to rows on machines 0 to 79 whose order is in the subset: 1,173 rows, 1,094 consecutive pairs, 160 type changes, 0 forbidden, setup 122,760 min = 5.45% of (production + setup). INFERENCE: row order per machine = processing order. NOTE: the docx is titled "The Last Schedule / Utilizing proposed GA", so it is the authors' GA output, not a plant schedule. It also uses splitting, and its rows include orders also placed on machines 80+ (restriction is not the same instance). Whole-set figure 4.4% is not the subset figure. Use as an indicative reference only.
- The docx has mixed number formats ("138,50" and "1 150.00"); parsed as comma-decimal and space-thousands/dot-decimal. Parsing assumption, stated.

## Run rules (from owner, unchanged)
Engine defaults. Free runners only. Independent checker (baseline_checker.py: sched_cost) on every output: eligibility, forbidden transitions = 0, coverage of all 871 orders exactly once, setup recomputed from the matrix. Any mapping or checker bug is disclosed and affected outputs marked NOT QUOTABLE. Report makespan and setup share against the 5.45% reference with the caveats above. Label: "real-derived smoke run, limited", never validation. Expand (more typesettings, splitting, full 1100 x 133) only if this holds and only after reporting to the owner.
Attribution: Eroglu D.Y., Ozmutlu H.C., J. Textile Institute 2017, DOI 10.1080/00405000.2017.1316177; data DOI 10.6084/m9.figshare.4982237.v1; CC BY 4.0.
Input hashes (SHA-256): RealData.xlsx e0440c57c3632def5691f5a2ac357ace2af092d18f5578d6ddb5d28bdd49c955; LastSchedule.docx 9dce041e40ff99c45e4bb45ab9bf0a1c6fb5d81d4c7c7eb745beb959cea58483.
