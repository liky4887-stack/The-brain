# Loom set, engine run on a subset (smoke run, limited; NOT validation)

Label: real-derived (origin by the authors' description, plant not named), subset (5 largest typesettings, machines 0-79; LG has 0 orders on these machines, so 4 types / 871 orders), no demand or due dates in the source. Source: figshare 4982237, CC BY 4.0, Eroglu D.Y., Ozmutlu H.C., J. Textile Institute 2017, DOI 10.1080/00405000.2017.1316177. The 40.8% changeover figure is a theoretical ceiling only. Raw data and the derived subset file are NOT in this repo (the workflow downloads and hash-checks the source in the job); only aggregates are.

## Run
Engine defaults: `solve_window(...)` with default weights, chg_allowance 0.15, bucket_time_s 60, seq_time_s 10. No solver, default, weight or tolerance change. Two reps on free GitHub runners (4 vCPU, same image), workflow `loom-run` on branch `loom/run` (copy: `results/loom-run.workflow.yml.txt`). Results: `results/loom_run_rep1.json`, `rep2.json`. Runner code SHA of the run: af2ee05 (= bench commit 96c80fc plus the workflow file).

## Mapping deviations (all disclosed)
1. Engine rate is per SKU, not per (SKU, machine). Rate = the order's BEST-machine time on every eligible machine. The checker re-scores with TRUE per-machine times: true production 2,582,716.6 min vs 2,520,767 at engine rate.
2. Unit = 1 minute of best-machine processing. The engine chunks long orders (max half a machine-bucket) and may place chunks on several machines: 13 orders split into chunks, on more than one machine. The "no splitting" limit of the protocol is NOT held by the engine.
3. Bucket capacity per machine = 47,054 min (authors' max load), one bucket, all orders due at its end (no real due dates). Declared before the run, not tuned.
4. Same-type diagonal (1 min) is not modelled by the engine (same type costs 0). Checker treats it the same way.
5. Source subset: the engine run uses the 871 orders from the amendment; 9 orders have a best time above 47,054 min and cannot run unsplit inside that bucket.

## Measured
See `results/`. Both reps give identical aggregates (only wall time differs: 877.9 s and 755.8 s). Checker: 0 ineligible, 0 forbidden transitions, all 871 orders seen. 10 orders were produced short (qty mismatch): the engine's bucket plan caps one SKU at one machine's effective capacity; backlog 510,588.5 min of 3,031,355.5. These are the oversized orders. Result is therefore NOT a complete plan of the subset.
