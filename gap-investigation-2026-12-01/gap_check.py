#!/usr/bin/env python3
"""INDEPENDENT checker: numpy/scipy.sparse only, no solver imports. usage: gap_check.py RESDIR"""
import glob, json, os, sys
import numpy as np
from scipy import sparse
res = sys.argv[1]; V = {}
for f in sorted(glob.glob(os.path.join(res, "w3_*_model.npz"))):
    z = np.load(f, allow_pickle=False); A = sparse.csr_matrix((z["A_data"], z["A_indices"], z["A_indptr"]), shape=z["A_shape"])
    out = {}
    for nm in z["names"]:
        x = z[f"x_{nm}"]; iv = z["integrality"] > 0; Ax = A @ x
        viol = max(float(np.max(z["lo"] - Ax)), float(np.max(Ax - z["hi"])), float(np.max(z["lb"] - x)), float(np.max(x - z["ub"])), float(np.max(np.abs(x[iv] - np.round(x[iv])))), 0.0)
        out[str(nm)] = {"objective": float(z["c"] @ x), "max_violation": viol, "feasible_1e-6": viol <= 1e-6}
    V[os.path.basename(f)] = out
json.dump(V, open(os.path.join(res, "checker_verdicts.json"), "w"), indent=1); print(json.dumps(V, indent=1))
