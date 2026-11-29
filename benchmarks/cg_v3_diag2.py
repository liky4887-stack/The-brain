"""DIAGNOSTIC 2 of the seed 400012 CG+v3 stall: records every pricing call
(wrapper around solve_buckets, no solver change) and compares the pricing
MIP objective with the cost of the same plan recomputed by _column plus the
dual surcharge (sum of unit_cost_extra x qty). Also counts duplicate columns.
python benchmarks/cg_v3_diag2.py SEED LIMIT_S OUT.json MR_DIR   (env BRAIN_LINKING_M)"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import require_comparable  # noqa: E402
from brain_core.rolling import coupled_dw as dwm  # noqa: E402
from brain_core.rolling.two_level import linking_m_version  # noqa: E402


def main(seed, limit, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "2"))
    src, ref = find_ref(mr_dir, seed)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early, "energy": cc.WEIGHTS.energy}}
    wv = require_comparable(mine, ref, "cg_v3_diag2")
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    assert ref.get("pools_hash") == h, "pools_hash differs"
    facs = [p.factory for p in ps]
    calls = []
    orig = dwm.solve_buckets

    def wrap(f, hs_, days, cap_min, **kw):
        b = orig(f, hs_, days, cap_min, **kw)
        extra = kw.get("unit_cost_extra")
        rec = {"plant": facs.index(f), "obj": b.objective, "status": b.status,
               "has_extra": bool(extra)}
        if extra is not None and b.objective is not None and b.qty is not None:
            col = dwm._column(f, hs_, days, b.qty, kw.get("inv0"), cc.WEIGHTS)
            sur = sum(extra.get(k, 0.0) * v for k, v in b.qty.items()) \
                if hasattr(b.qty, "items") else None
            rec["col_cost"] = col["cost"]
            rec["surcharge"] = sur
            rec["obj_minus_cost_minus_surcharge"] = (
                None if sur is None else b.objective - col["cost"] - sur)
            rec["qty_key"] = hash(tuple(sorted((str(k), round(float(v), 6))
                                  for k, v in b.qty.items())))
        calls.append(rec)
        return b
    dwm.solve_buckets = wrap
    dw = dwm.column_generation(facs, hs, cc.DAYS, cap, supplier_cap=sup,
                               labor_cap=lab, max_iter=400, time_limit_s=30.0,
                               seed_qtys=None, wall_s=float(limit), tol_rel=0.0,
                               weights=cc.WEIGHTS)
    res = {"seed": seed, "linking_m": linking_m_version(), "sha": cc._sha(),
           "machine": os.uname().nodename, "weights_verdict": wv,
           "pools_verdict": "pools_same", "pools_hash": h,
           "status": dw.status, "iterations": dw.iterations,
           "converged": dw.converged, "certified": dw.bound_certified,
           "lower_bound": dw.lower_bound,
           "columns_per_plant": dw.columns_per_plant}
    # duplicates among the columns of each plant (by qty content)
    dup = []
    for cs in dw._colsets:
        keys = [hash(tuple(sorted((str(k), round(float(v), 6)) for k, v in c["qty"].items()))) for c in cs]
        dup.append({"columns": len(keys), "distinct": len(set(keys))})
    res["duplicates"] = dup
    # last pricing calls, per plant
    for p in (0, 1):
        pc = [c for c in calls if c["plant"] == p and c["has_extra"]]
        res[f"plant{p}_calls"] = len(pc)
        res[f"plant{p}_last5"] = pc[-5:]
        d = [c["obj_minus_cost_minus_surcharge"] for c in pc
             if c.get("obj_minus_cost_minus_surcharge") is not None]
        res[f"plant{p}_resid_minmax"] = [min(d), max(d)] if d else None
        res[f"plant{p}_distinct_plans_in_calls"] = len({c.get("qty_key") for c in pc})
        res[f"plant{p}_statuses"] = sorted({c["status"] for c in pc})
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4])
