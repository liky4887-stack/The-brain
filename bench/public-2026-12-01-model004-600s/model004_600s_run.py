#!/usr/bin/env python3
"""MODEL004 first-window bucket at 600 s per
bench/public-2026-12-01-model004-600s/PROTOCOL.md. Same build and pins as the
unified run; ONLY the time limit differs (600 s, bench-only; product default
60 s unchanged). disp=True so HiGHS progress lines reach stdout (the shell
wrapper timestamps them). Measurement only; isolated bench branch."""
import json, os, sys, time

sys.path.insert(0, "/tmp/wm/packages/brain-core")
sys.path.insert(0, "/tmp/bench/harness")

LIMIT = 600.0
CHG = 0.15

def load_tables(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = [str(c) for c in rows[0]]
        out[ws.title] = [dict(zip(hdr, r)) for r in rows[1:] if any(c is not None for c in r)]
    return out

def main():
    import numpy as np
    from scipy import sparse
    import tablets_adapter as ta
    from brain_core.rolling.two_level import build_bucket_mip, DEFAULT_WEIGHTS
    from brain_core.solvers.highs_mip import solve_mip
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    tables = load_tables("/tmp/tablets/data.xlsx")
    fac, info = ta.build(tables, "MODEL004")
    mip, maps = build_bucket_mip(fac, info["horizon_start"], 10,
                                 info["cap_min_per_period"], CHG,
                                 weights=DEFAULT_WEIGHTS)
    A = sparse.csr_matrix(mip.A)
    size = {"rows": int(A.shape[0]), "cols": int(A.shape[1]), "nnz": int(A.nnz),
            "n_integer": int(np.sum(np.array(mip.integrality) > 0))}
    print(f"BUILD_DONE size={size}", flush=True)
    t0 = time.time()
    res = solve_mip(mip, time_limit_s=LIMIT, mip_rel_gap=0.0, disp=True)
    wall = time.time() - t0
    print(f"SOLVE_DONE wall={wall:.2f}", flush=True)
    np.savez_compressed(os.path.join(out, "bucket_MODEL004.npz"),
                        A_data=A.data, A_indices=A.indices, A_indptr=A.indptr, A_shape=A.shape,
                        c=np.asarray(mip.c), rhs=np.asarray(mip.rhs),
                        sense=np.asarray(list(mip.sense)), lb=np.asarray(mip.lb),
                        ub=np.asarray(mip.ub), integrality=np.asarray(mip.integrality),
                        x=np.asarray(res["x"]) if res["x"] is not None else np.asarray([]))
    row = {"family": "MODEL", "instance": "MODEL004", "class": "tablets-bucket-600s",
           "days": 10, "cap_min": info["cap_min_per_period"], "chg_allowance": CHG,
           "link_bom": False, "linking_m": os.environ.get("BRAIN_LINKING_M", "v1"),
           "weights": "50/1000/0.001", "size": size, "wall_s": round(wall, 3),
           "status": res["status"], "objective": res["objective"],
           "dual_bound": res["dual_bound"], "gap": res["gap"],
           "node_count": res["node_count"],
           "limit_s": LIMIT, "mip_rel_gap": 0.0,
           "note": "600 s is a bench-only limit; product default 60 s unchanged",
           "data_sha256": "dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2"}
    with open(os.path.join(out, "bucket_MODEL004.json"), "w") as f:
        json.dump(row, f, indent=1)
    print("DONE_RUN", flush=True)

if __name__ == "__main__":
    main()
