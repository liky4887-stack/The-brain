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

def one(family, inst, fac, info, days, link_bom, outdir, cap_min_by_line=None, bom_lead_days=0, adapter_sha=""):
    import numpy as np
    from scipy import sparse
    from brain_core.rolling.two_level import build_bucket_mip, DEFAULT_WEIGHTS
    from brain_core.solvers.highs_mip import solve_mip
    mip, maps = build_bucket_mip(fac, info["horizon_start"], days,
                                 info["cap_min_per_period"], CHG,
                                 weights=DEFAULT_WEIGHTS, link_bom=link_bom,
                                 bom_lead_days=bom_lead_days,
                                 cap_min_by_line=cap_min_by_line)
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
           "linking_m": os.environ.get("BRAIN_LINKING_M", "v1"),
           "link_bom": link_bom, "bom_lead_days": bom_lead_days,
           "cap_min_by_line": ("per-machine" if cap_min_by_line else None),
           "adapter_sha256": adapter_sha,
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
    import tablets_set_adapter_f6 as tsa6
    tables = load_tables(args.data)
    want = set(args.only.split(",")) if args.only else None
    for inst in ("MODEL001", "MODEL002", "MODEL003", "MODEL004"):
        if want and inst not in want:
            continue
        fac, info = ta.build(tables, inst)
        one("MODEL", inst, fac, info, 10, False, args.out,
            adapter_sha="bbcc640698d8e6bf66f7cfa5afb9d76bdabb0f4078f3657246cb365fcf680f72")
    # SET harness per instance, DISCLOSED deviation from PROTOCOL section 4:
    # the 5c28af7 adapter refuses SET2/SET5 (per-machine capacities differ;
    # the F6 finding) and SET4 (orphan material, if it refuses). Those fall
    # back to the F6-era adapter @ 5314b8f (bench/set-mapping-f6, unmerged
    # harness) with cap_min_by_line + bom_lead_days=1, the recorded F6 class.
    SHA5 = "0130463827cb2fac4637dd8ba8e4833414f52d1e0d742f866d8af8932f4f7a64"
    SHA6 = "54a105e38d68eb25def59e9e08704452edb7e7aca8222d2424829a0350826ac1"
    for inst in ("SET1", "SET2", "SET3", "SET4", "SET5"):
        if want and inst not in want:
            continue
        try:
            fac, info = tsa.build_multi(tables, inst)
            one("SET", inst, fac, info, 5, True, args.out, adapter_sha=SHA5)
        except Exception as e:
            print(inst, "base adapter refused:", str(e)[:90], "-> F6 adapter", flush=True)
            try:
                fac, info = tsa6.build_multi(tables, inst)
            except Exception as e2:
                row = {"family": "SET", "instance": inst, "class": "tablets-bucket-unified",
                       "status": f"NOT BUILDABLE through harness: {type(e2).__name__}: {str(e2)[:200]}",
                       "objective": None, "dual_bound": None, "gap": None, "wall_s": None}
                with open(os.path.join(args.out, f"bucket_{inst}.json"), "w") as f:
                    json.dump(row, f, indent=1)
                print(inst, "NOT BUILDABLE:", str(e2)[:120], flush=True)
                continue
            one("SET", inst, fac, info, 5, True, args.out,
                cap_min_by_line=info.get("cap_min_by_line"), bom_lead_days=1,
                adapter_sha=SHA6)
    print("DONE_RUN", flush=True)
