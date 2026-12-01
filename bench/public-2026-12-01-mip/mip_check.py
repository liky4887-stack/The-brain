#!/usr/bin/env python3
"""INDEPENDENT checker for multidimensional-knapsack MIP solutions.
No solver imports. Re-parses the raw instance file; verifies x binary,
all capacity rows, and recomputed objective equality. Numerical constants
below are checker-only (stated in PROTOCOL section 8), not product tolerances."""
import json, os

XTOL = 1e-6
CTOL = 1e-6
OTOL = 1e-6

def parse_mknap(path, take=None):  # independent re-implementation
    toks = open(path).read().split()
    i = 0
    K = int(toks[i]); i += 1
    probs = []
    for k in range(K):
        n, m, opt = int(toks[i]), int(toks[i+1]), float(toks[i+2]); i += 3
        p = [float(x) for x in toks[i:i+n]]; i += n
        r = [[float(x) for x in toks[i+j*n:i+(j+1)*n]] for j in range(m)]
        i += m * n
        b = [float(x) for x in toks[i:i+m]]; i += m
        probs.append({"n": n, "m": m, "embedded_opt": opt, "p": p, "r": r, "b": b})
    return probs if take is None else probs[:take]

def check(prob, sol):
    if sol["x"] is None:
        return {"verdict": "SKIP", "reason": "no solution claimed"}
    errs = []
    x, n, m = sol["x"], prob["n"], prob["m"]
    if len(x) != n:
        return {"verdict": "FAIL", "errors": [f"x length {len(x)} != n {n}"]}
    for j, v in enumerate(x):
        if v < -XTOL or v > 1 + XTOL or abs(v - round(v)) > XTOL:
            errs.append(f"x[{j}]={v} not binary")
            break
    xb = [round(v) for v in x]
    for i in range(m):
        lhs = sum(prob["r"][i][j] * xb[j] for j in range(n))
        if lhs > prob["b"][i] + CTOL:
            errs.append(f"constraint {i}: {lhs} > b={prob['b'][i]}")
            break
    obj = sum(prob["p"][j] * xb[j] for j in range(n))
    if abs(obj - sol["objective"]) > OTOL:
        errs.append(f"objective mismatch: recomputed {obj} vs reported {sol['objective']}")
    return {"verdict": "PASS" if not errs else "FAIL", "recomputed_objective": obj,
            "errors": errs[:10]}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--results", required=True)
    args = ap.parse_args()
    jobs = [(os.path.join(args.data, "mknap1.txt"), None, [f"mknap1-{k+1}" for k in range(7)]),
            (os.path.join(args.data, "mknapcb1.txt"), 5, [f"5.100-0{k}" for k in range(5)])]
    verdicts = {}
    for path, take, names in jobs:
        probs = parse_mknap(path, take)
        for prob, name in zip(probs, names):
            sol = json.load(open(os.path.join(args.results, f"mip_{name.replace('.','_')}.json")))
            v = check(prob, sol)
            v["instance"] = name
            verdicts[name] = v
            print(name, v["verdict"], v.get("recomputed_objective", "-"), flush=True)
    json.dump(verdicts, open(os.path.join(args.results, "mip_check_verdicts.json"), "w"), indent=1)
