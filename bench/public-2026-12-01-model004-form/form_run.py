#!/usr/bin/env python3
"""MODEL004 formulation study arm. usage: form_run.py ARM(v2|v3) OUTDIR
Always dumps the ORIGINAL v2 model (for the independent checker); for v3 also
builds+solves the v3 model. 600 s bench-only limit, disp=True."""
import json, os, sys, time
sys.path.insert(0, "/tmp/wm/packages/brain-core"); sys.path.insert(0, "/tmp/bench/harness")
LIMIT, CHG = 600.0, 0.15

def load_tables(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True); out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True)); hdr = [str(c) for c in rows[0]]
        out[ws.title] = [dict(zip(hdr, r)) for r in rows[1:] if any(c is not None for c in r)]
    return out

def dump(path, mip, x, extra):
    import numpy as np
    from scipy import sparse
    A = sparse.csr_matrix(mip.A)
    np.savez_compressed(path, A_data=A.data, A_indices=A.indices, A_indptr=A.indptr, A_shape=A.shape,
        c=np.asarray(mip.c), rhs=np.asarray(mip.rhs), sense=np.asarray(list(mip.sense)),
        lb=np.asarray(mip.lb), ub=np.asarray(mip.ub), integrality=np.asarray(mip.integrality),
        x=np.asarray(x) if x is not None else np.asarray([]), **extra)

def main():
    import numpy as np
    arm, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
    import tablets_adapter as ta
    from brain_core.rolling.two_level import build_bucket_mip, DEFAULT_WEIGHTS
    from brain_core.solvers.highs_mip import solve_mip
    fac, info = ta.build(load_tables("/tmp/tablets/data.xlsx"), "MODEL004")
    def build(v):
        os.environ["BRAIN_LINKING_M"] = v
        return build_bucket_mip(fac, info["horizon_start"], 10, info["cap_min_per_period"], CHG, weights=DEFAULT_WEIGHTS)
    mip2, maps2 = build("v2")
    act = set(maps2["active"])
    lo = [j + 1 for (s, t), j in maps2["y"].items() if s in act]
    ee = [j + 2 for (s, t), j in maps2["y"].items() if s in act]
    free = np.array(sorted(lo + ee))
    if arm == "v2":
        mip, ncol2 = mip2, mip2.A.shape[1]
    else:
        mip, _ = build("v3"); ncol2 = mip2.A.shape[1]
    print(f"BUILD_DONE arm={arm} size={mip.A.shape} ncols_v2={ncol2}", flush=True)
    t0 = time.time()
    res = solve_mip(mip, time_limit_s=LIMIT, mip_rel_gap=0.0, disp=True)
    wall = time.time() - t0
    print(f"SOLVE_DONE wall={wall:.2f}", flush=True)
    dump(os.path.join(out, f"orig_v2_model_{arm}.npz"), mip2, res["x"], {"free_cols": free})
    if arm == "v3":
        dump(os.path.join(out, "cand_v3_model.npz"), mip, res["x"], {})
    obj, db = res["objective"], res["dual_bound"]
    row = {"arm": arm, "instance": "MODEL004", "size": list(mip.A.shape), "wall_s": round(wall, 3),
           "status": res["status"], "objective": obj, "dual_bound": db,
           "gap_primary": None if obj is None else (obj - db) / abs(obj),
           "gap_secondary": None if obj is None else (obj - db) / max(1.0, abs(db)),
           "node_count": res["node_count"], "limit_s": LIMIT, "mip_rel_gap": 0.0,
           "linking_m": arm, "ncols_v2": ncol2}
    json.dump(row, open(os.path.join(out, f"arm_{arm}.json"), "w"), indent=1)
    print("DONE_RUN", flush=True)
main()
