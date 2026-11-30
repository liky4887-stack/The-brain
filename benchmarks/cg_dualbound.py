"""Targeted measurement for candidate C1 (BRAIN_CG_DUAL_BOUND). One CG run per
process: python benchmarks/cg_dualbound.py SEED LIMIT_S MR_DIR. Env flags
decide the config; result row has SHA, seed, limit, machine, flags.
(derived from cg_reprice.py)  Old docstring: two modes (each CG run in its OWN process, because a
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


def dump(seed, limit, mr_dir):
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
    res.pop("plants"); res.pop("pools"); res.pop("caps")
    res["dual_bound"] = os.environ.get("BRAIN_CG_DUAL_BOUND", "0")
    res["master_obj_at_stop"] = dw.master_obj_at_stop
    res["dual_bound_note"] = dw.dual_bound_note
    res["limit_s"] = limit
    res["concurrency"] = "one job per 4-vCPU Actions runner, 1 solver thread"
    print(json.dumps(res))


if __name__ == "__main__":
    dump(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3])
