#!/usr/bin/env python3
"""Weights sensitivity run per PROTOCOL.md. usage: w_run.py INST CHG WID OUTJSON
Weights only via a bench-side window_solver wrapper passing weights= to the product's solve_window."""
import json, os, platform, statistics, subprocess, sys, time
inst, chg, wid, out = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
os.environ["BRAIN_LINKING_M"] = "v2"
sys.path.insert(0, "/tmp/wf/packages/brain-core"); sys.path.insert(0, "/tmp/bench/harness")
import numpy as np
import tablets_adapter as ta
import tablets_run as tr
import brain_core.rolling.two_level as tl
from brain_core.rolling.two_level import ObjectiveWeights, DEFAULT_WEIGHTS, solve_rolling, solve_window
tables = ta.load_tables("/tmp/tablets/data.xlsx")
assert ta.sha256_file("/tmp/tablets/data.xlsx") == ta.DATA_SHA256
fac, info = ta.build(tables, inst)
def sig3(v): return float(f"{v:.3g}")
mc = [r for r in tables["MaterialCost"] if r["probleminstanceid"] == inst]
sm = [r["setupcost"] for r in tables["SetupMatrix"] if r["probleminstanceid"] == inst]
GRID = {"W0": (50.0, 1000.0, 0.001), "W1": (50.0, 1000.0, 0.01), "W2": (50.0, 1000.0, 0.1), "W3": (50.0, 1000.0, 1.0),
        "W4": (sig3(statistics.median(sm)), sig3(statistics.median(r["backorder"] for r in mc)), sig3(statistics.median(r["inventoryholding"] for r in mc)))}
su, la, ea = GRID[wid]
W = ObjectiveWeights(setup=su, late=la, early=ea)
if wid == "W0": assert W == DEFAULT_WEIGHTS
real = tl.solve_mip; calls = []
def wrapped(mip, *a, **k):
    t0 = time.time(); r = real(mip, *a, **k); wall = time.time() - t0
    obj, db = r.get("objective"), r.get("dual_bound")
    calls.append({"call": len(calls), "limit_s": k.get("time_limit_s"), "wall_s": round(wall, 3), "status": str(r["status"])[-45:],
                  "objective": obj, "dual_bound": db, "gap_from_solution": r.get("gap_from_solution"),
                  "status_consistency": r.get("status_consistency"), "node_count": r.get("node_count")})
    return r
tl.solve_mip = wrapped
def ws(factory, hs, days, cap_min, chg_a, bucket_s, seq_s, **kw):
    return solve_window(factory, hs, days, cap_min, chg_a, bucket_s, seq_s, weights=W, **kw)
t0 = time.perf_counter(); err = None; res = None
try:
    res = solve_rolling(fac, info["horizon_start"], window_days=tr.WINDOW, freeze_days=tr.FREEZE, n_windows=10,
                        cap_min=info["cap_min_per_period"], chg_allowance=chg, bucket_time_s=60.0, seq_time_s=10.0, window_solver=ws)
except Exception as e:
    err = f"{type(e).__name__}: {e}"
wall = time.perf_counter() - t0
b = [c for c in calls if c["limit_s"] == 60.0]
row = {"instance": inst, "chg": chg, "weights_id": wid, "weights": {"setup": su, "late": la, "early": ea},
       "sha": subprocess.run(["git", "-C", "/tmp/wf", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
       "machine": platform.node(), "cpus": os.cpu_count(), "concurrency": "sequential, one process (G9 docs work only in parallel)",
       "total_wall_s": round(wall, 1), "error": err, "n_bucket_calls": len(b),
       "n_opt": sum("Optimal" in c["status"] for c in b), "n_limit": sum("imit" in c["status"] for c in b),
       "n_optimal_inconsistent": sum(c["status_consistency"] == "optimal-inconsistent" for c in b), "bucket_calls": b}
row["contaminated"] = row["n_optimal_inconsistent"] > 0
if res is not None:
    asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in res.assignments]
    row["seq_status"] = [w.seq_status for w in res.windows]; row["brain_validator_problems"] = list(res.problems)[:30]
    k = res.kpis; row["brain_kpis"] = k; rc = tr.raw_check(tables, inst, asg, res.days); row["raw_check"] = rc
    d = rc["dataset_cost_recomputed"]; row["dataset_cost"] = {**d, "total": sum(d.values())}
    s, bl, el = k["setups"], k["backlog_unit_days"], k["early_unit_days"]
    row["proxy_under_W0"] = 50.0 * s + 1000.0 * bl + 0.001 * el
    row["proxy_under_own"] = su * s + la * bl + ea * el
    row["proxy_default_kpi_check"] = k["proxy_cost"]
json.dump(row, open(out, "w"), indent=1, default=str)
print("DONE", inst, chg, wid, "wall", round(wall, 1), "err", err, "opt/limit/incons", row["n_opt"], row["n_limit"], row["n_optimal_inconsistent"], flush=True)
