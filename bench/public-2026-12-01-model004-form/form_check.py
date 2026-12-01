#!/usr/bin/env python3
"""INDEPENDENT checker, numpy/scipy only, no solver imports. Maps the arm's x
onto the ORIGINAL v2 model, sets free cols (lo/e) to minimal row-implied values,
checks integrality/bounds/all rows, recomputes v2 objective. Constants checker-only."""
import json, os, sys
import numpy as np
from scipy import sparse
TOL = 1e-6
def main(res):
    verdicts = {}
    for arm in ("v2", "v3"):
        jp = os.path.join(res, f"arm_{arm}.json")
        if not os.path.exists(jp): continue
        row = json.load(open(jp))
        z = np.load(os.path.join(res, f"orig_v2_model_{arm}.npz"), allow_pickle=False)
        A = sparse.csr_matrix((z["A_data"], z["A_indices"], z["A_indptr"]), shape=z["A_shape"])
        c, rhs, sense, lb, ub, integ = z["c"], z["rhs"], z["sense"], z["lb"], z["ub"], z["integrality"]
        xfull, free = z["x"], z["free_cols"]
        if xfull.size == 0: verdicts[arm] = {"verdict": "SKIP", "reason": "no incumbent"}; continue
        n = A.shape[1]; x = np.array(xfull[:n], dtype=float)
        csc = A.tocsc(); errs = []
        for j in free:   # minimal lo/e implied by single-free-col rows
            need = 0.0
            for k in range(csc.indptr[j], csc.indptr[j+1]):
                i, a = csc.indices[k], csc.data[k]
                rest = float(A[i].dot(x)) - a * x[j]
                s = str(sense[i])
                if s == "G" and a > 0: need = max(need, (rhs[i] - rest) / a)
                if s == "L" and a < 0: need = max(need, (rest - rhs[i]) / (-a))
            x[j] = max(0.0, need)
        iv = integ > 0
        if np.any(np.abs(x[iv] - np.round(x[iv])) > TOL): errs.append("integer var off integral")
        if np.any(x < lb - TOL) or np.any(x > ub + TOL): errs.append("bound violation")
        Ax = A @ x
        for i in range(A.shape[0]):
            s = str(sense[i]); sc = TOL * max(1.0, abs(rhs[i]))
            if (s == "L" and Ax[i] > rhs[i] + sc) or (s == "G" and Ax[i] < rhs[i] - sc) or (s == "E" and abs(Ax[i] - rhs[i]) > sc):
                errs.append(f"row {i} ({s}) violated: {Ax[i]} vs {rhs[i]}"); break
        v2obj = float(c @ x)
        rep = row["objective"]
        v = {"verdict": "PASS" if not errs else "FAIL", "v2_objective_of_mapped_solution": v2obj,
             "arm_reported_objective": rep, "offset_reported_minus_v2": rep - v2obj, "errors": errs[:5]}
        if arm == "v2" and abs(v2obj - rep) > TOL * max(1.0, abs(rep)):
            v["verdict"] = "FAIL"; v["errors"].append("v2 objective mismatch")
        verdicts[arm] = v; print(arm, v, flush=True)
    json.dump(verdicts, open(os.path.join(res, "form_check_verdicts.json"), "w"), indent=1)
main(sys.argv[1])
