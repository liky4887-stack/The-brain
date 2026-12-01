#!/usr/bin/env python3
"""usage: gap_repro.py ARM(v2|v3) OUTDIR. Captures MODEL001 chg0.15 window 3 MIP, re-solves variants, dumps solutions for the checker."""
import os, sys, json
arm, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
os.environ["BRAIN_LINKING_M"] = arm; os.environ["TABLETS_CHG"] = "0.15"
sys.path.insert(0, "/tmp/wm/packages/brain-core"); sys.path.insert(0, "/tmp/bench/harness")
import numpy as np
from scipy import sparse
from scipy.optimize import Bounds, LinearConstraint, milp
import tablets_adapter as ta
import brain_core.rolling.two_level as tl
real = tl.solve_mip; n = [0]; cap = {}
def w(mip, *a, **k):
    r = real(mip, *a, **k)
    if n[0] == 3: cap["mip"], cap["ret"], cap["kw"] = mip, r, k
    n[0] += 1; return r
tl.solve_mip = w
fac, info = ta.build(ta.load_tables("/tmp/tablets/data.xlsx"), "MODEL001")
tl.solve_rolling(fac, info["horizon_start"], window_days=10, freeze_days=5, n_windows=4, cap_min=info["cap_min_per_period"], chg_allowance=0.15, bucket_time_s=60.0, seq_time_s=10.0)
mip, ret = cap["mip"], cap["ret"]
c, A, rhs, sense, lb, ub, integ = mip.c, sparse.csr_matrix(mip.A), mip.rhs, np.array(mip.sense), mip.lb, mip.ub, mip.integrality
lo = np.where(sense == "G", rhs, -np.inf); hi = np.where(sense == "L", rhs, np.inf); eq = sense == "E"; lo[eq] = hi[eq] = rhs[eq]
sols = {"product_return": ret["x"]}
R = {"arm": arm, "cell": "MODEL001 chg0.15 rolling window index 3", "stack": "scipy 1.15.3 / HiGHS 1.8.0", "kw_product": {k: v for k, v in cap["kw"].items()},
     "product_return": {"status": ret["status"], "objective_c@x": ret["objective"], "dual_bound": ret["dual_bound"], "gap_field": ret["gap"], "nodes": ret["node_count"]}}
def run(name, **opt):
    r = milp(c, integrality=integ, bounds=Bounds(lb, ub), constraints=LinearConstraint(A, lo, hi), options=opt)
    R[name] = {"status": r.message, "fun": r.fun, "c@x": float(c @ r.x), "dual_bound": r.mip_dual_bound, "mip_gap_field": r.mip_gap, "nodes": r.mip_node_count}
    sols[name] = r.x
run("milp_direct_gap0", time_limit=60.0, mip_rel_gap=0.0)
run("milp_default_gap", time_limit=60.0)
run("milp_presolve_off_gap0", time_limit=60.0, mip_rel_gap=0.0, presolve=False)
run("milp_gap1e-9", time_limit=60.0, mip_rel_gap=1e-9)
lb2, ub2 = lb.copy(), ub.copy(); rr = np.round(ret["x"]); lb2[integ > 0] = rr[integ > 0]; ub2[integ > 0] = rr[integ > 0]
la = milp(c, bounds=Bounds(lb2, ub2), constraints=LinearConstraint(A, lo, hi)); R["fixed_int_LP_of_product_x"] = {"status": la.status, "fun": la.fun}
import highspy
h = highspy.Highs(); h.setOptionValue("output_flag", False); lp = highspy.HighsLp(); m, nn = A.shape; Ac = A.tocsc()
lp.num_col_, lp.num_row_ = nn, m; lp.col_cost_ = c; lp.col_lower_ = lb; lp.col_upper_ = ub; lp.row_lower_ = lo; lp.row_upper_ = hi
lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise; lp.a_matrix_.start_ = Ac.indptr; lp.a_matrix_.index_ = Ac.indices; lp.a_matrix_.value_ = Ac.data
lp.integrality_ = [highspy.HighsVarType.kInteger if v else highspy.HighsVarType.kContinuous for v in integ]
h.passModel(lp); h.setOptionValue("mip_rel_gap", 0.0); h.run(); inf = h.getInfo(); xs = np.array(h.getSolution().col_value)
R["highspy_1.9.0_gap0"] = {"version": h.version(), "status": h.modelStatusToString(h.getModelStatus()), "obj_info": inf.objective_function_value, "c@x": float(c @ xs), "dual_bound": inf.mip_dual_bound, "mip_gap_info": inf.mip_gap}
sols["highspy_gap0"] = xs
np.savez_compressed(os.path.join(out, f"w3_{arm}_model.npz"), A_data=A.data, A_indices=A.indices, A_indptr=A.indptr, A_shape=A.shape, c=c, lo=lo, hi=hi, lb=lb, ub=ub, integrality=integ,
                    names=np.array(list(sols)), **{f"x_{k}": v for k, v in sols.items()})
json.dump(R, open(os.path.join(out, f"w3_{arm}.json"), "w"), indent=1, default=str)
print(json.dumps(R, indent=1, default=str))
