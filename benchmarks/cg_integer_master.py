"""CG integer master on the SAME columns (the test of where the CG-LP vs
monolith difference sits).

python benchmarks/cg_integer_master.py SEED OUT.json MR_DIR
Per seed: guard first (weights comparable and pools_hash equal against the
reference monolith row found under MR_DIR/codespace-results/{monolong,wfix2}/
mono-SEED.json, monolong preferred), refusal exit 2/3 before any solve. Then
the same column_generation as cg_trace (same limits), the converged master LP
value, the fractional-lambda structure of the final master, then ONE integer
master over exactly those columns (binary lambda, one column per plant),
whose incumbent is a feasible coupled plan (validated records-side) and so a
valid upper bound. The columns are exported to OUT.columns.json.
The row reports ordering CG LP <= reference <= IM UB where each is measured;
the reference carries its own status (Optimal or incumbent). Nothing here
names a cause: the verdict field only says what the numbers show."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
import numpy as np  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import (ComparisonRefused,  # noqa: E402
                                             require_comparable)
from brain_core.rolling import coupled_dw as dwm  # noqa: E402
from brain_core.rolling.coupled_dw import (column_generation,  # noqa: E402
                                           integer_master)


def find_ref(mr_dir, seed):
    for sub in ("monolong", "wfix2"):
        p = os.path.join(mr_dir, "codespace-results", sub, f"mono-{seed}.json")
        if os.path.exists(p):
            return sub, json.load(open(p))
    return None, None


def verdict(cg_lp, ref_obj, ref_optimal, im_ub, tol=1e-6, converged=True,
            artificial=0.0):
    """No ordering claim unless CG converged (certified) with zero artificial
    usage: before that the LP value is not a bound."""
    if not converged or artificial > 1e-6:
        return ["cg_not_converged_or_artificial_used_no_ordering_claim"]
    out = []
    if cg_lp is not None and ref_obj is not None:
        out.append("cg_lp_above_reference_ERROR" if cg_lp > ref_obj * (1 + tol)
                   else "cg_lp_not_above_reference")
    if im_ub is None:
        out.append("im_no_valid_upper_bound")
    elif ref_obj is not None:
        if abs(im_ub - ref_obj) <= tol * max(abs(ref_obj), 1.0):
            out.append("im_equals_reference" + ("_optimum" if ref_optimal
                                                else "_incumbent"))
        elif im_ub < ref_obj:
            out.append("im_below_reference_incumbent(reference_not_optimal)"
                       if not ref_optimal else "im_below_PROVEN_optimum_ERROR")
        else:
            out.append("im_above_reference")
    return out


def main(seed, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "2"))
    src, ref = find_ref(mr_dir, seed)
    if ref is None:
        print("REFUSED no reference monolith row")
        json.dump({"seed": seed, "refused": "no reference row"},
                  open(out, "w"))
        return 4
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early,
                        "energy": cc.WEIGHTS.energy}}
    try:
        wv = require_comparable(mine, ref, "cg_integer_master")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        print("REFUSED", e)
        return 2
    if ref.get("pools_hash") != h:
        json.dump({"seed": seed, "refused": "pools_hash differs",
                   "mine": h, "ref": ref.get("pools_hash")}, open(out, "w"))
        print("REFUSED pools_hash differs")
        return 3
    facs = [p.factory for p in ps]
    t0 = time.perf_counter()
    dw = column_generation(
        facs, hs, cc.DAYS, cap, supplier_cap=sup, labor_cap=lab,
        max_iter=int(os.environ.get("CG_ITERS", "400")), time_limit_s=30.0,
        seed_qtys=None, wall_s=float(os.environ.get("CG_WALL_S", "900")),
        tol_rel=0.0, weights=cc.WEIGHTS)
    cg_wall = time.perf_counter() - t0
    cg_lp = dw.master_series[-1] if dw.master_series else None
    colsets = dw._colsets
    # fractional structure of the final master
    obj, u, sigma, art, st, lam = dwm._solve_master(colsets, dw._pools,
                                                    dw._caps)
    frac, off = [], 0
    for cs in colsets:
        l = lam[off:off + len(cs)]
        off += len(cs)
        frac.append({"columns": len(cs),
                     "support": int((l > 1e-9).sum()),
                     "fractional": int(((l > 1e-6) & (l < 1 - 1e-6)).sum()),
                     "max_lambda": float(l.max()) if len(l) else None})
    t1 = time.perf_counter()
    dw = integer_master(dw, facs, hs, cc.DAYS, weights=cc.WEIGHTS,
                        time_limit_s=float(os.environ.get("IM_LIMIT_S",
                                                          "600")))
    im_wall = time.perf_counter() - t1
    ref_obj = ref.get("objective")
    ref_opt = "Optimal" in str(ref.get("status", ""))
    row = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "class": {"n": n, "seed_base": seed, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "weights": mine["weights"], "weights_verdict": wv,
           "pools_hash": h, "pools_verdict": "pools_same",
           "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "cg": {"status": dw.status, "converged": dw.converged,
                  "certified": dw.bound_certified, "iterations": dw.iterations,
                  "lp": cg_lp, "wall_s": round(cg_wall, 1),
                  "columns_per_plant": [len(c) for c in colsets],
                  "final_master_artificial": art, "lambda": frac},
           "integer_master": {"upper_bound": dw.upper_bound,
                              "status": dw.im_status, "gap": dw.im_gap,
                              "nodes": dw.im_nodes,
                              "solver_wall_s": dw.im_wall_s,
                              "limit_s": float(os.environ.get(
                                  "IM_LIMIT_S", "600")),
                              "wall_s": round(im_wall, 1),
                              "problems_tail": [str(x)[-400:]
                                                for x in dw.problems[-4:]]},
           "reference": {"source": src, "status": ref.get("status"),
                         "objective": ref_obj, "gap": ref.get("gap"),
                         "limit_s": ref.get("limit_s"),
                         "optimal": ref_opt, "sha": ref.get("sha")},
           "uncoupled_objective_sum": solo,
           "verdict": verdict(cg_lp, ref_obj, ref_opt, dw.upper_bound,
                              converged=bool(dw.converged and
                                             dw.bound_certified),
                              artificial=art)}
    json.dump(row, open(out, "w"), indent=1, default=str)
    cols = [[{"cost": c["cost"], "qty": {str(k): v for k, v in
                                          c["qty"].items()}}
             for c in cs] for cs in colsets]
    json.dump(cols, open(out + ".columns.json", "w"), default=str)
    print(json.dumps({k: row[k] for k in (
        "seed", "weights_verdict", "pools_verdict", "verdict")}))
    print(json.dumps({"cg_lp": cg_lp, "im_ub": dw.upper_bound,
                      "reference": [src, ref_obj, ref_opt],
                      "lambda": frac}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), sys.argv[2], sys.argv[3]))
