"""Warm-start CG: does CG find useful columns on its own? (measured only)

python benchmarks/cg_warmstart.py SEED INC_LIMIT_S OUT.json MR_DIR
Guard first (same path as cg_integer_master; exit 2/3 before any solve).
An independent monolith solve of INC_LIMIT_S seconds gives a feasible plan
(NOT optimal, NOT a CG result). Its plant projections are the ONLY seed
columns of a CG run (column_generation(seed_qtys=...)). The seed is never
counted as a CG result: the row reports
  - the converged CG LP (the LP optimum does not depend on the seed columns;
    it is checked here against the unseeded LP from run 46189485505 when
    that row is available),
  - the integer master (status/gap/nodes) over ALL columns (seed included):
    its UB is <= the seed plan's cost by construction (trivial),
  - the integer master over the CG-GENERATED columns only (seed columns
    removed): the informative number. Whether CG-priced columns alone
    contain a feasible, cheap integer combination.
Both IM variants carry reference ratios; the reference names its own status.
Nothing here names a cause."""
import copy
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import (ComparisonRefused,  # noqa: E402
                                             require_comparable)
from brain_core.rolling.coupled import build_coupled_mip  # noqa: E402
from brain_core.rolling.coupled_dw import (column_generation,  # noqa: E402
                                           integer_master)
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402


def im(dw, colsets, facs, hs, label, ref_obj, limit):
    d = copy.copy(dw)
    d._colsets = colsets
    d.upper_bound = None
    d.selected_qtys = None
    d.problems = []
    d.ub_series = []
    d = integer_master(d, facs, hs, cc.DAYS, weights=cc.WEIGHTS,
                       time_limit_s=limit)
    ub = d.upper_bound
    return {"config": label, "columns_per_plant": [len(c) for c in colsets],
            "im_status": d.im_status, "im_gap": d.im_gap,
            "im_nodes": d.im_nodes, "im_wall_s": d.im_wall_s,
            "upper_bound": ub,
            "ratio_to_reference": (ub / ref_obj) if ub and ref_obj else None,
            "problems_tail": [str(x)[-300:] for x in d.problems[-3:]]}


def main(seed, inc_limit, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "2"))
    src, ref = find_ref(mr_dir, seed)
    if ref is None:
        json.dump({"seed": seed, "refused": "no reference row"}, open(out, "w"))
        return 4
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early,
                        "energy": cc.WEIGHTS.energy}}
    try:
        wv = require_comparable(mine, ref, "cg_warmstart")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        return 2
    if ref.get("pools_hash") != h:
        json.dump({"seed": seed, "refused": "pools_hash differs"}, open(out, "w"))
        return 3
    facs = [p.factory for p in ps]
    ref_obj = ref.get("objective")
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    t0 = time.perf_counter()
    r = solve_mip(mip, time_limit_s=inc_limit, mip_rel_gap=0.0)
    inc = {"limit_s": inc_limit, "status": str(r["status"]),
           "objective": r.get("objective"), "gap": r.get("gap"),
           "wall_s": round(time.perf_counter() - t0, 1)}
    if r["x"] is None:
        json.dump({"seed": seed, "refused": "no incumbent", "incumbent": inc},
                  open(out, "w"), default=str)
        return 5
    seed_q = cc.qty_from_mip_x(r["x"], meta["maps"], meta["offsets"])
    t0 = time.perf_counter()
    dw = column_generation(
        facs, hs, cc.DAYS, cap, supplier_cap=sup, labor_cap=lab,
        max_iter=int(os.environ.get("CG_ITERS", "400")), time_limit_s=30.0,
        seed_qtys=seed_q, wall_s=float(os.environ.get("CG_WALL_S", "900")),
        tol_rel=0.0, weights=cc.WEIGHTS)
    cg_wall = time.perf_counter() - t0
    lp = dw.master_series[-1] if dw.master_series else None
    cs = dw._colsets
    lim = float(os.environ.get("IM_LIMIT_S", "600"))
    seed_costs = [c[0]["cost"] for c in cs]
    rows = [im(dw, [list(c) for c in cs], facs, hs,
               "all_columns_seed_included_TRIVIAL_le_seed_cost", ref_obj, lim),
            im(dw, [list(c[1:]) for c in cs], facs, hs,
               "cg_generated_columns_only_seed_removed", ref_obj, lim)]
    unseeded = None
    up = os.path.join(mr_dir, "codespace-results", "cgim2",
                      f"im-{seed}.json")
    if os.path.exists(up):
        unseeded = json.load(open(up))["cg"]["lp"]
    res = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "class": {"n": n, "seed_base": seed, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "weights": mine["weights"], "weights_verdict": wv,
           "pools_hash": h, "pools_verdict": "pools_same",
           "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "warm_start": {"independent_monolith_incumbent": inc,
                          "seed_column_costs_recomputed": seed_costs,
                          "sum_seed_column_costs": sum(seed_costs),
                          "not_a_cg_result": True},
           "cg": {"status": dw.status, "converged": dw.converged,
                  "certified": dw.bound_certified, "iterations": dw.iterations,
                  "lp": lp, "wall_s": round(cg_wall, 1),
                  "columns_per_plant": [len(c) for c in cs],
                  "unseeded_lp_run_46191027864": unseeded,
                  "lp_minus_unseeded": (lp - unseeded) if lp and unseeded
                  else None},
           "reference": {"source": src, "status": ref.get("status"),
                         "objective": ref_obj},
           "rows": rows}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: res[k] for k in ("seed", "weights_verdict",
                                          "pools_verdict")}))
    print(json.dumps({"cg": res["cg"], "seed_cost": sum(seed_costs)},
                     default=str))
    for r_ in rows:
        print(json.dumps({k: r_[k] for k in ("config", "im_status",
                                             "upper_bound")}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3],
                  sys.argv[4]))
