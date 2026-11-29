"""Step 7 UNKNOWN resolution measurement (no code change to the solver).

python resolve_dense.py PLANT SEQ_WORKERS BUDGET_S MAX_S OUT.json
Plants 1868 (block A, w1 d3, 120 s then UNKNOWN) and 2245 (block B, w1 d5,
UNKNOWN at 600 s). Runs the production rolling path for that plant exactly as
the step 7 shards did (same run_plant, same seeds, same window plan) with ONE
change: the dense-day exact budget start/cap (two_level.DENSE_DAY_BUDGET_S /
DENSE_DAY_MAX_S, module constants read at call time) are raised to
BUDGET_S / MAX_S. Every dense-day call (> DENSE_DAY_CHUNKS chunks) is logged:
chunks, wall, problems returned. UNKNOWN stays "undecided, not disproven";
nothing here counts a time-limit exit as infeasible."""
import json
import sys
import time

import brain_core.rolling.two_level as tl
from common import run_plant

plant, workers = int(sys.argv[1]), int(sys.argv[2])
budget, mx = float(sys.argv[3]), float(sys.argv[4])
out = sys.argv[5]
if budget > 0:   # BUDGET_S <= 0: keep the code's own defaults (the merged dense-day code)
    tl.DENSE_DAY_BUDGET_S = budget
    tl.DENSE_DAY_MAX_S = mx
    tl.VERY_DENSE_DAY_BUDGET_S = budget   # merged code routes > VERY_DENSE_DAY_CHUNKS (130) days here
    tl.VERY_DENSE_DAY_MAX_S = mx
log = []
orig = tl.solve_day_exact


def wrap(factory, chunks, day, *a, **k):
    t = time.time()
    r = orig(factory, chunks, day, *a, **k)
    if len(chunks) > tl.DENSE_DAY_CHUNKS:
        rec = {"day": day, "chunks": len(chunks),
               "wall_s": round(time.time() - t, 1), "problems": r[1],
               "n_assignments": len(r[0]),
               "time_limit_s": k.get("time_limit_s"),
               "max_limit_s": k.get("max_limit_s")}
        log.append(rec)
        print("DENSE", json.dumps(rec, default=str), flush=True)
    return r


tl.solve_day_exact = wrap
t = time.time()
r = run_plant(plant, seq_num_workers=workers)
rec = {"plant": plant, "seq_workers": workers, "budget_s": budget,
       "max_s": mx, "seed": r["seed"], "solve_s": r["solve_s"],
       "problems": r["problems"], "kpis": r["kpis"],
       "windows": r.get("windows"), "dense_days": log,
       "wall_total_s": round(time.time() - t, 1)}
json.dump(rec, open(out, "w"), indent=1, default=str)
print("RESULT", json.dumps({k: rec[k] for k in ("plant", "seq_workers", "problems",
      "dense_days", "wall_total_s")}, default=str))
