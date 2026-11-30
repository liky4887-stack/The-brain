"""Round 2 diagnostic (n=1): is the converged CG value D the true Dantzig-Wolfe LP value?
python benchmarks/cg_round2.py SEED OUT.json MR_DIR  (env as cg_h2_material.py; CMP_LABOR_BIND=1 for labor-only)
Measures, on the FINAL restricted master (no solver change):
  D_default (repo master solve), the same columns re-solved with HiGHS ds / ipm,
  presolve on and off (pure LP, same rows), the minimum reduced cost over the master's own
  columns for each, the support of the optimal lambda (columns with weight > 1e-9)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc
from cg_integer_master import find_ref
from brain_core.guards.weights_guard import ComparisonRefused, require_comparable
from brain_core.rolling import coupled_dw as cdw
from brain_core.rolling.coupled_dw import column_generation
from scipy.optimize import linprog


def main(seed, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "1"))
    src, ref = find_ref(mr_dir, seed)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early, "energy": cc.WEIGHTS.energy}}
    try:
        wv = require_comparable(mine, ref, "cg_round2")
    except (ComparisonRefused, Exception) as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w")); return 2
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    bind = set(os.environ["CMP_ONLY_MATERIAL"].split(","))
    sup = {k: (v if k[0] in bind else v * 1e6 / 0.9) for k, v in sup.items()}
    if os.environ.get("CMP_LABOR_BIND") != "1":
        lab = {k: v * 1e6 / 0.9 for k, v in lab.items()}
    facs = [p.factory for p in ps]
    dw = column_generation(facs, hs, cc.DAYS, cap, seed_qtys=None, supplier_cap=sup,
                           labor_cap=lab, max_iter=400, time_limit_s=30.0,
                           wall_s=900.0, tol_rel=0.0, weights=cc.WEIGHTS)
    pools, caps = dw._pools, dw._caps
    res = {"seed": seed, "n": n, "labor_bind": os.environ.get("CMP_LABOR_BIND") == "1",
           "only_material": os.environ["CMP_ONLY_MATERIAL"], "weights_verdict": str(wv),
           "cg_status": dw.status, "certified": dw.bound_certified, "iterations": dw.iterations,
           "D_cg": dw.master_series[-1], "columns": [len(c) for c in dw._colsets],
           "n_pool_rows": len(pools)}
    m = cdw._solve_master(dw._colsets, pools, caps)
    res["D_default_master"] = m[0]; res["artificial_final"] = m[3]
    lam = np.asarray(m[5]); res["support"] = int((lam > 1e-9).sum())
    res["lambda_top"] = sorted([float(x) for x in lam if x > 1e-9], reverse=True)[:8]
    cols = [(p, c["cost"], np.array([c["mat"].get(k, 0.0) + c["lab"].get(k, 0.0) for k in pools]))
            for p, cs in enumerate(dw._colsets) for c in cs]
    cost = np.array([c for _p, c, _u in cols]); scale = 1.0 / max(abs(cost).max(), 1.0)
    A_ub = np.array([u for _p, _c, u in cols]).T
    A_eq = np.zeros((len(dw._colsets), len(cols)))
    for j, (p, _c, _u) in enumerate(cols): A_eq[p, j] = 1.0
    res["resolves"] = []
    for method, pre in (("highs-ds", True), ("highs-ds", False), ("highs-ipm", True), ("highs", False)):
        opts = {"presolve": pre}
        r = linprog(cost * scale, A_ub=A_ub, b_ub=np.array(caps, float), A_eq=A_eq,
                    b_eq=np.ones(len(dw._colsets)), bounds=(0, None), method=method, options=opts)
        row = {"method": method, "presolve": pre, "status": int(r.status)}
        if r.status == 0:
            rc = cost * scale - A_ub.T @ np.asarray(r.ineqlin.marginals) - A_eq.T @ np.asarray(r.eqlin.marginals)
            row.update(obj=float(r.fun) / scale, min_rc=float(rc.min()) / scale,
                       rel_diff_vs_cg=(float(r.fun) / scale - dw.master_series[-1]) / abs(dw.master_series[-1]))
        res["resolves"].append(row)
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), sys.argv[2], sys.argv[3]))
