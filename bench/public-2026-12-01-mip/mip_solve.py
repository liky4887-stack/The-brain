#!/usr/bin/env python3
"""Thin benchmark adapter: solve OR-Library multidimensional-knapsack MIPs
via scipy.optimize.milp (HiGHS) — The-brain's production solve path.
Settings per bench/public-2026-12-01-mip/PROTOCOL.md: time_limit=60,
mip_rel_gap=0.0, disp=False. Objective recomputed from returned x.
Measurement only; isolated bench branch; never merged to main."""
import json, os, time

LIMIT = 60.0

def parse_mknap(path, take=None):
    toks = open(path).read().split()
    i = 0
    K = int(toks[i]); i += 1
    probs = []
    for k in range(K):
        n, m, opt = int(toks[i]), int(toks[i+1]), float(toks[i+2]); i += 3
        p = [float(x) for x in toks[i:i+n]]; i += n
        r = []
        for _ in range(m):
            r.append([float(x) for x in toks[i:i+n]]); i += n
        b = [float(x) for x in toks[i:i+m]]; i += m
        probs.append({"n": n, "m": m, "embedded_opt": opt, "p": p, "r": r, "b": b})
    return probs if take is None else probs[:take]

def solve(prob):
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, milp
    n, m = prob["n"], prob["m"]
    c = -np.array(prob["p"])            # maximize p.x  ==  minimize -p.x
    A = np.array(prob["r"])
    b = np.array(prob["b"])
    t0 = time.time()
    res = milp(c, integrality=np.ones(n), bounds=Bounds(np.zeros(n), np.ones(n)),
               constraints=LinearConstraint(A, -np.inf, b),
               options={"time_limit": LIMIT, "mip_rel_gap": 0.0, "disp": False})
    wall = time.time() - t0
    out = {"status_code": int(res.status), "status_message": str(res.message),
           "wall_s": round(wall, 3),
           "solver": "scipy.optimize.milp (HiGHS as bundled in scipy 1.15.3)",
           "params": {"time_limit": LIMIT, "mip_rel_gap": 0.0, "disp": False,
                      "threads": "library default (not exposed via scipy 1.15.3)", "seed": "none exposed"},
           "n": n, "m": m,
           "objective": None, "dual_bound_max": None, "mip_gap": None,
           "node_count": getattr(res, "mip_node_count", None), "x": None}
    if res.x is not None:
        x = [float(v) for v in res.x]
        obj = float(np.dot(np.array(prob["p"]), np.array(x)))   # recomputed, never fun
        db = getattr(res, "mip_dual_bound", None)
        out["objective"] = obj
        out["dual_bound_max"] = -float(db) if db is not None else None  # min-problem dual -> max upper bound
        out["mip_gap"] = getattr(res, "mip_gap", None)
        out["x"] = x
    return out

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    jobs = [(os.path.join(args.data, "mknap1.txt"), None, "mknap1", [f"mknap1-{k+1}" for k in range(7)]),
            (os.path.join(args.data, "mknapcb1.txt"), 5, "mknapcb1", [f"5.100-0{k}" for k in range(5)])]
    for path, take, fam, names in jobs:
        probs = parse_mknap(path, take)
        for prob, name in zip(probs, names):
            res = solve(prob)
            res["family"] = fam
            res["instance"] = name
            res["class"] = "public-benchmark-mip"
            with open(os.path.join(args.out, f"mip_{name.replace('.','_')}.json"), "w") as f:
                json.dump(res, f, indent=1)
            print(fam, name, res["status_code"], res["objective"], res["dual_bound_max"], f"{res['wall_s']}s", flush=True)
