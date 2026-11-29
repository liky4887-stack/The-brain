"""READ-ONLY diagnostic, two modes (each CG run in its OWN process, because a
second CG run in the same process did not reproduce the stand-alone result):
  dump:    python benchmarks/cg_reprice.py dump SEED LIMIT_S OUT.json MR_DIR
           (env BRAIN_LINKING_M, BRAIN_CG_MASTER_CHECK) runs CG and writes the
           final pool: per plant, per column: cost, usage per pool, qty key.
  compare: python benchmarks/cg_reprice.py compare A.json B.json OUT.json
           master duals of each pool are re-solved from its dumped columns;
           every column of the other pool is priced at them. Reduced cost
           cost - u.usage - sigma[p] in exact rational arithmetic."""
import ast, json, os, sys
from fractions import Fraction
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brain_core.rolling import coupled_dw as dwm  # noqa: E402


def dump(seed, limit, out, mr_dir):
    import coupled_comparison as cc
    from cg_integer_master import find_ref
    from brain_core.guards.pool_identity import pools_hash
    from brain_core.guards.weights_guard import require_comparable
    from brain_core.rolling.two_level import linking_m_version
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
    dw = dwm.column_generation(facs, hs, cc.DAYS, cap, supplier_cap=sup,
                               labor_cap=lab, max_iter=400, time_limit_s=30.0,
                               seed_qtys=None, wall_s=float(limit), tol_rel=0.0,
                               weights=cc.WEIGHTS)
    pools = dw._pools
    plants = []
    for cs in dw._colsets:
        plants.append([{"cost": c["cost"],
                        "usage": [c["mat"].get(k, 0.0) + c["lab"].get(k, 0.0) for k in pools],
                        "qkey": repr(sorted((str(k), round(float(v), 6)) for k, v in c["qty"].items()))}
                       for c in cs])
    res = {"seed": seed, "linking_m": linking_m_version(),
           "master_dual_check": dwm.MASTER_DUAL_CHECK, "sha": cc._sha(),
           "machine": os.uname().nodename, "weights_verdict": wv, "pools_hash": h,
           "status": dw.status, "iterations": dw.iterations,
           "certified": dw.bound_certified, "lower_bound": dw.lower_bound,
           "columns": dw.columns_per_plant,
           "pools": [repr(k) for k in pools], "caps": list(map(float, dw._caps)),
           "plants": plants}
    json.dump(res, open(out, "w"))
    print(json.dumps({k: v for k, v in res.items() if k not in ("plants", "pools", "caps")}))


def as_colsets(d):
    pools = [ast.literal_eval(k) for k in d["pools"]]
    cs = [[{"cost": c["cost"], "mat": {pools[i]: u for i, u in enumerate(c["usage"]) if u},
            "lab": {}, "qty": {}} for c in pl] for pl in d["plants"]]
    return pools, cs


def duals(d):
    pools, cs = as_colsets(d)
    dwm.MASTER_DUAL_CHECK = False
    obj, u, sigma, art, st, lam = dwm._solve_master(cs, pools, d["caps"])
    return obj, u, sigma


def reprice(pool_d, other_d, u, sigma):
    other_keys = [set(c["qkey"] for c in pl) for pl in other_d["plants"]]
    rows = []
    for p, pl in enumerate(pool_d["plants"]):
        for j, c in enumerate(pl):
            rc = Fraction(float(c["cost"])) - sum((Fraction(float(a)) * Fraction(float(b)) for a, b in zip(u, c["usage"])), Fraction(0)) - Fraction(float(sigma[p]))
            rows.append((float(rc), p, j, c))
    rows.sort(key=lambda r: r[0])
    below = [r for r in rows if r[0] < -dwm.TOL]
    return {"columns_priced": len(rows), "min_rc": rows[0][0], "n_below_minus_tol": len(below),
            "tol": dwm.TOL,
            "worst5": [{"rc": r[0], "plant": r[1], "col_index": r[2], "cost": r[3]["cost"],
                        "present_in_other_pool": r[3]["qkey"] in other_keys[r[1]]} for r in rows[:5]],
            "n_not_in_other_pool": sum(1 for r in rows if r[3]["qkey"] not in other_keys[r[1]])}


def compare(fa, fb, out):
    A, B = json.load(open(fa)), json.load(open(fb))
    assert A["pools"] == B["pools"], "pool rows differ"
    oa, ua, sa = duals(A)
    ob, ub, sb = duals(B)
    res = {"A": {k: A[k] for k in ("linking_m", "master_dual_check", "sha", "status", "iterations", "certified", "lower_bound", "columns")},
           "B": {k: B[k] for k in ("linking_m", "master_dual_check", "sha", "status", "iterations", "certified", "lower_bound", "columns")},
           "A_master_obj_resolved": oa, "B_master_obj_resolved": ob,
           "B_columns_at_A_duals": reprice(B, A, ua, sa),
           "A_columns_at_A_duals_sanity": reprice(A, A, ua, sa),
           "A_columns_at_B_duals": reprice(A, B, ub, sb),
           "B_columns_at_B_duals_sanity": reprice(B, B, ub, sb)}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    if sys.argv[1] == "dump":
        dump(int(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5])
    else:
        compare(sys.argv[2], sys.argv[3], sys.argv[4])
