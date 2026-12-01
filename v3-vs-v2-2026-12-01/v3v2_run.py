#!/usr/bin/env python3
"""v3 vs v2 rolling run per PROTOCOL.md. usage: v3v2_run.py INST CHG ARM(v2|v3) OUTDIR
Wraps solve_mip to RECORD each call (return dict passed through unchanged)."""
import json, os, platform, subprocess, sys, time
inst, chg, arm, out = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
os.environ["BRAIN_LINKING_M"] = arm
os.environ["TABLETS_CHG"] = str(chg)
sys.path.insert(0, "/tmp/wm/packages/brain-core"); sys.path.insert(0, "/tmp/bench/harness")
os.makedirs(out, exist_ok=True)
import numpy as np
from scipy import sparse
import tablets_adapter as ta
import tablets_run as tr
import brain_core.rolling.two_level as tl
from brain_core.rolling.two_level import solve_rolling, build_bucket_mip, DEFAULT_WEIGHTS
real_solve = tl.solve_mip
calls = []
fac = info = None

def dump(path, mip, x, extra):
    A = sparse.csr_matrix(mip.A)
    np.savez_compressed(path, A_data=A.data, A_indices=A.indices, A_indptr=A.indptr, A_shape=A.shape,
        c=np.asarray(mip.c), rhs=np.asarray(mip.rhs), sense=np.asarray(list(mip.sense)),
        lb=np.asarray(mip.lb), ub=np.asarray(mip.ub), integrality=np.asarray(mip.integrality),
        x=np.asarray(x) if x is not None else np.asarray([]), **extra)

def wrapped(mip, *a, **k):
    t0 = time.time(); res = real_solve(mip, *a, **k); wall = time.time() - t0
    obj, db = res.get("objective"), res.get("dual_bound")
    rec = {"call": len(calls), "limit_s": k.get("time_limit_s"), "size": list(mip.A.shape),
           "n_integer": int(np.sum(np.array(mip.integrality) > 0)), "wall_s": round(wall, 3),
           "status": str(res["status"]), "objective": obj, "dual_bound": db,
           "gap_primary": None if (obj is None or db is None) else (obj - db) / abs(obj) if obj else 0.0,
           "gap_secondary": None if (obj is None or db is None) else (obj - db) / max(1.0, abs(db)),
           "node_count": res.get("node_count")}
    if len(calls) == 0:   # window 0: dump ORIGINAL v2 model for the independent checker
        prev = os.environ["BRAIN_LINKING_M"]; os.environ["BRAIN_LINKING_M"] = "v2"
        mip2, maps2 = build_bucket_mip(fac, info["horizon_start"], tr.WINDOW, info["cap_min_per_period"], chg, weights=DEFAULT_WEIGHTS)
        os.environ["BRAIN_LINKING_M"] = prev
        act = set(maps2["active"])
        lo = [j + 1 for (s, t), j in maps2["y"].items() if s in act]
        ee = [j + 2 for (s, t), j in maps2["y"].items() if s in act]
        w0 = os.path.join(out, "w0chk"); os.makedirs(w0, exist_ok=True)
        dump(os.path.join(w0, f"orig_v2_model_{arm}.npz"), mip2, res["x"], {"free_cols": np.array(sorted(lo + ee))})
        json.dump({"objective": obj}, open(os.path.join(w0, f"arm_{arm}.json"), "w"))
    calls.append(rec)
    return res
tl.solve_mip = wrapped

tables = ta.load_tables("/tmp/tablets/data.xlsx")
assert ta.sha256_file("/tmp/tablets/data.xlsx") == ta.DATA_SHA256
fac, info = ta.build(tables, inst)
err = None; res = None
t0 = time.perf_counter()
try:
    res = solve_rolling(fac, info["horizon_start"], window_days=tr.WINDOW, freeze_days=tr.FREEZE, n_windows=10,
                        cap_min=info["cap_min_per_period"], chg_allowance=chg, bucket_time_s=60.0, seq_time_s=10.0)
except Exception as e:
    err = f"{type(e).__name__}: {e}"
wall = time.perf_counter() - t0
row = {"instance": inst, "arm": arm, "chg": chg, "linking_m": tl.linking_m_version(),
       "sha": subprocess.run(["git", "-C", "/tmp/wm", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
       "machine": platform.node(), "cpus": os.cpu_count(), "concurrency": "sequential, one process",
       "class": {"window": tr.WINDOW, "freeze": tr.FREEZE, "windows": 10, "chg": chg, "bucket_limit_s": 60.0, "seq_limit_s": 10.0,
                 "weights": [DEFAULT_WEIGHTS.setup, DEFAULT_WEIGHTS.late, DEFAULT_WEIGHTS.early]},
       "total_wall_s": round(wall, 1), "error": err, "solve_mip_calls": calls}
if res is not None:
    asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in res.assignments]
    row["window_status"] = [{"bucket_status": w.bucket.status if w.bucket else None, "seq_status": w.seq_status,
                             "problems": w.problems[:5]} for w in res.windows]
    row["brain_validator_problems"] = list(res.problems)[:30]
    row["brain_kpis"] = res.kpis
    row["raw_check"] = tr.raw_check(tables, inst, asg, res.days)
json.dump(row, open(os.path.join(out, f"run_{inst}_chg{chg}_{arm}.json"), "w"), indent=1, default=str)
print("DONE", inst, chg, arm, "wall", round(wall, 1), "err", err, "ncalls", len(calls), flush=True)
