#!/usr/bin/env python3
"""INDEPENDENT checker for the unified tablets bucket runs. numpy/scipy only,
NO solver imports. Recomputes every row check from the dumped MIP and the
returned x. Constants below are checker-only (PROTOCOL section 5)."""
import json, os, sys
import numpy as np
from scipy import sparse

TOL = 1e-6

def check(npz_path, row):
    z = np.load(npz_path, allow_pickle=False)
    A = sparse.csr_matrix((z["A_data"], z["A_indices"], z["A_indptr"]), shape=z["A_shape"])
    c, rhs, sense = z["c"], z["rhs"], z["sense"]
    lb, ub, integ, x = z["lb"], z["ub"], z["integrality"], z["x"]
    if x.size == 0:
        return {"verdict": "SKIP", "reason": "no incumbent claimed"}
    errs = []
    if x.shape[0] != c.shape[0]:
        return {"verdict": "FAIL", "errors": [f"x length {x.shape[0]} != cols {c.shape[0]}"]}
    iv = integ > 0
    if np.any(np.abs(x[iv] - np.round(x[iv])) > TOL):
        errs.append("integer variable off integral by >1e-6")
    if np.any(x < lb - TOL) or np.any(x > ub + TOL):
        errs.append("bound violation >1e-6")
    Ax = A @ x
    for i in range(A.shape[0]):
        s = str(sense[i])
        if s == "L" and Ax[i] > rhs[i] + TOL * max(1.0, abs(rhs[i])):
            errs.append(f"row {i} (L): {Ax[i]} > {rhs[i]}"); break
        if s == "G" and Ax[i] < rhs[i] - TOL * max(1.0, abs(rhs[i])):
            errs.append(f"row {i} (G): {Ax[i]} < {rhs[i]}"); break
        if s == "E" and abs(Ax[i] - rhs[i]) > TOL * max(1.0, abs(rhs[i])):
            errs.append(f"row {i} (E): {Ax[i]} != {rhs[i]}"); break
    obj = float(c @ x)
    rep = row["objective"]
    if rep is None or abs(obj - rep) > TOL * max(1.0, abs(rep)):
        errs.append(f"objective mismatch: recomputed {obj} vs reported {rep}")
    return {"verdict": "PASS" if not errs else "FAIL", "recomputed_objective": obj,
            "errors": errs[:5]}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    args = ap.parse_args()
    verdicts = {}
    for fn in sorted(os.listdir(args.results)):
        if fn.startswith("bucket_") and fn.endswith(".json"):
            row = json.load(open(os.path.join(args.results, fn)))
            inst = row["instance"]
            npz = os.path.join(args.results, f"bucket_{inst}.npz")
            if not os.path.exists(npz):
                v = {"verdict": "SKIP", "reason": "no MIP dump (instance not buildable)", "instance": inst}
                verdicts[inst] = v
                print(inst, "SKIP (not buildable)", flush=True)
                continue
            v = check(npz, row)
            v["instance"] = inst
            verdicts[inst] = v
            print(inst, v["verdict"], v.get("recomputed_objective", "-"), flush=True)
    json.dump(verdicts, open(os.path.join(args.results, "bucket_check_verdicts.json"), "w"), indent=1)
