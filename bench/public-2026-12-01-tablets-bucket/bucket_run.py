#!/usr/bin/env python3
"""Unified tablets bucket measurement per bench/public-2026-12-01-tablets-bucket/PROTOCOL.md.
Builds each instance's REAL first-window bucket MIP via the product's
build_bucket_mip (main f596a24) and solves via the product's solve_mip
(scipy milp / HiGHS), time_limit_s=60, mip_rel_gap=0.0, BRAIN_LINKING_M=v2.
Records size/wall/objective/dual bound/gap/status; dumps MIP+x npz for the
independent checker. Measurement only; isolated bench branch; never main."""
import json, os, platform, subprocess, sys, time

sys.path.insert(0, "/tmp/wm/packages/brain-core")
sys.path.insert(0, "/tmp/bench/harness")

LIMIT = 60.0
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

def one(family, inst, fac, info, days, link_bom, outdir):
    import numpy as np
    from scipy import sparse
    from brain_core.rolling.two_level import build_bucket_mip, DEFAULT_WEIGHTS
    from brain_core.solvers.highs_mip import solve_mip
    mip, maps = build_bucket_mip(fac, info["horizon_start"], days,
                                 info["cap_min_per_period"], CHG,
                                 weights=DEFAULT_WEIGHTS, link_bom=link_bom)
    A = sparse.csr_matrix(mip.A)
    size = {"rows": int(A.shape[0]), "cols": int(A.shape[1]), "nnz": int(A.nnz),
            "n_integer": int(np.sum(np.array(mip.integrality) > 0))}
    t0 = time.time()
    res = solve_mip(mip, time_limit_s=LIMIT, mip_rel_gap=0.0)
    wall = time.time() - t0
    np.savez_compressed(os.path.join(outdir, f"bucket_{inst}.npz"),
                        A_data=A.data, A_indices=A.indices, A_indptr=A.indptr, A_shape=A.shape,
                        c=np.asarray(mip.c), rhs=np.asarray(mip.rhs),
                        sense=np.asarray(list(mip.sense)), lb=np.asarray(mip.lb),
                        ub=np.asarray(mip.ub), integrality=np.asarray(mip.integrality),
                        x=np.asarray(res["x"]) if res["x"] is not None else np.asarray([]))
    row = {"family": family, "instance": inst, "class": "tablets-bucket-unified",
           "days": days, "cap_min": info["cap_min_per_period"], "chg_allowance": CHG,
           "link_bom": link_bom, "linking_m": os.environ.get("BRAIN_LINKING_M", "v1"),
           "weights": "50/1000/0.001", "size": size, "wall_s": round(wall, 3),
           "status": res["status"], "objective": res["objective"],
           "dual_bound": res["dual_bound"], "gap": res["gap"],
           "node_count": res["node_count"],
           "limit_s": LIMIT, "mip_rel_gap": 0.0,
           "data_sha256": "dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2"}
    with open(os.path.join(outdir, f"bucket_{inst}.json"), "w") as f:
        json.dump(row, f, indent=1)
    print(family, inst, size, res["status"][:50], res["objective"], res["dual_bound"], f"{wall:.2f}s", flush=True)

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")   # comma list, empty = all
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    import tablets_adapter as ta
    import tablets_set_adapter as tsa
    tables = load_tables(args.data)
    want = set(args.only.split(",")) if args.only else None
    for inst in ("MODEL001", "MODEL002", "MODEL003", "MODEL004"):
        if want and inst not in want:
            continue
        fac, info = ta.build(tables, inst)
        one("MODEL", inst, fac, info, 10, False, args.out)
    for inst in ("SET1", "SET2", "SET3", "SET4", "SET5"):
        if want and inst not in want:
            continue
        fac, info = tsa.build_multi(tables, inst)
        one("SET", inst, fac, info, 5, True, args.out)
    print("DONE_RUN", flush=True)
