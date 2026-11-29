"""READ-ONLY diagnostic: run A = CG with linking-M v2, master dual check OFF
(the run whose bound is 2043.0566715 on 600018); run B = CG with v3, dual
check ON (bound 2043.0532992). Then price EVERY column of pool B at the final
master duals of run A (and the reverse). Reduced cost of a column of plant p:
cost - u.usage - sigma[p], evaluated in exact rational arithmetic from the
floats. Column cost and usage are model-version independent (_column).
python benchmarks/cg_reprice.py SEED LIMIT_S OUT.json MR_DIR"""
import json, os, sys
from fractions import Fraction
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import require_comparable  # noqa: E402
from brain_core.rolling import coupled_dw as dwm  # noqa: E402


def run(facs, hs, cap, sup, lab, ver, check, limit):
    os.environ["BRAIN_LINKING_M"] = ver
    dwm.MASTER_DUAL_CHECK = check
    dw = dwm.column_generation(facs, hs, cc.DAYS, cap, supplier_cap=sup,
                               labor_cap=lab, max_iter=400, time_limit_s=30.0,
                               seed_qtys=None, wall_s=float(limit), tol_rel=0.0,
                               weights=cc.WEIGHTS)
    return dw


def duals(dw):
    dwm.MASTER_DUAL_CHECK = False
    obj, u, sigma, art, st, lam = dwm._solve_master(dw._colsets, dw._pools, dw._caps)
    return obj, u, sigma


def reprice(pool_dw, u, sigma, pools):
    out = []
    for p, cs in enumerate(pool_dw._colsets):
        for j, c in enumerate(cs):
            use = [Fraction(float(c["mat"].get(k, 0.0) + c["lab"].get(k, 0.0))) for k in pools]
            rc = Fraction(float(c["cost"])) - sum((Fraction(float(a)) * b for a, b in zip(u, use)), Fraction(0)) - Fraction(float(sigma[p]))
            out.append((float(rc), p, j, c))
    return out


def qkey(c):
    return tuple(sorted((str(k), round(float(v), 6)) for k, v in c["qty"].items()))


def summarize(rows, other_dw):
    other_keys = [set(qkey(c) for c in cs) for cs in other_dw._colsets]
    rows = sorted(rows, key=lambda r: r[0])
    below = [r for r in rows if r[0] < -dwm.TOL]
    return {"columns_priced": len(rows), "min_rc": rows[0][0],
            "n_below_minus_tol": len(below),
            "tol": dwm.TOL,
            "worst5": [{"rc": r[0], "plant": r[1], "col_index": r[2], "cost": r[3]["cost"],
                        "present_in_other_pool": qkey(r[3]) in other_keys[r[1]]} for r in rows[:5]],
            "n_in_pool_not_in_other_pool": sum(1 for r in rows if qkey(r[3]) not in other_keys[r[1]])}


def main(seed, limit, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "2"))
    src, ref = find_ref(mr_dir, seed)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early, "energy": cc.WEIGHTS.energy}}
    wv = require_comparable(mine, ref, "reprice")
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    assert ref.get("pools_hash") == h
    facs = [p.factory for p in ps]
    A = run(facs, hs, cap, sup, lab, "v2", False, limit)
    B = run(facs, hs, cap, sup, lab, "v3", True, limit)
    res = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "weights_verdict": wv, "pools_hash": h,
           "A_v2_checkoff": {"status": A.status, "iterations": A.iterations, "certified": A.bound_certified,
                             "lower_bound": A.lower_bound, "columns": A.columns_per_plant},
           "B_v3_checkon": {"status": B.status, "iterations": B.iterations, "certified": B.bound_certified,
                            "lower_bound": B.lower_bound, "columns": B.columns_per_plant}}
    oa, ua, sa = duals(A)
    ob, ub, sb = duals(B)
    res["A_master_obj"], res["B_master_obj"] = oa, ob
    res["B_columns_at_A_duals"] = summarize(reprice(B, ua, sa, A._pools), A)
    res["A_columns_at_A_duals_sanity"] = summarize(reprice(A, ua, sa, A._pools), A)
    res["A_columns_at_B_duals"] = summarize(reprice(A, ub, sb, B._pools), B)
    res["B_columns_at_B_duals_sanity"] = summarize(reprice(B, ub, sb, B._pools), B)
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4])
