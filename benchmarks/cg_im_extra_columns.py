"""Integer master with EXTRA columns on one seed (what can the master reach?).

python benchmarks/cg_im_extra_columns.py SEED OUT.json MR_DIR
Same guard path as cg_integer_master (weights + pools_hash vs the reference
monolith row; refusal exit 2/3 before any solve). Then: the same CG columns
(base), and the integer master re-run with columns added:
  (a) the proven-optimal monolith plan's plant projections (only if the long
      monolith solve here ends Optimal). TRIVIAL: it only shows the master can
      select the optimum when the optimum is in the set. NOT evidence about CG.
  (b) plant projections of monolith incumbents at 10/60/120/300 s, produced
      independently of CG (not optimal): what the master reaches from a few
      ordinary good plans.
  (c) the UB after adding those incumbents cumulatively, one at a time.
NONE of this shows that CG generates such columns; it shows only what the
integer master can reach from them. Every row carries the IM solver status,
gap, nodes and wall. Reference ratios are to the reference monolith objective."""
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
from brain_core.rolling.coupled_dw import (_column,  # noqa: E402
                                           column_generation, integer_master)
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402


def im_row(dw, colsets, facs, hs, label, ref_obj, extra, limit):
    d = copy.copy(dw)
    d._colsets = colsets
    d.upper_bound = None
    d.selected_qtys = None
    d.problems = []
    d.ub_series = []
    d = integer_master(d, facs, hs, cc.DAYS, weights=cc.WEIGHTS,
                       time_limit_s=limit)
    ub = d.upper_bound
    return {"config": label, "extra_columns_per_plant": extra,
            "im_status": d.im_status, "im_gap": d.im_gap,
            "im_nodes": d.im_nodes, "im_wall_s": d.im_wall_s,
            "upper_bound": ub,
            "ratio_to_reference": (ub / ref_obj) if ub and ref_obj else None,
            "problems_tail": [str(x)[-300:] for x in d.problems[-3:]]}


def main(seed, out, mr_dir):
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
        wv = require_comparable(mine, ref, "cg_im_extra_columns")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        return 2
    if ref.get("pools_hash") != h:
        json.dump({"seed": seed, "refused": "pools_hash differs"}, open(out, "w"))
        return 3
    facs = [p.factory for p in ps]
    ref_obj = ref.get("objective")
    im_limit = float(os.environ.get("IM_LIMIT_S", "600"))
    dw = column_generation(
        facs, hs, cc.DAYS, cap, supplier_cap=sup, labor_cap=lab,
        max_iter=int(os.environ.get("CG_ITERS", "400")), time_limit_s=30.0,
        seed_qtys=None, wall_s=float(os.environ.get("CG_WALL_S", "900")),
        tol_rel=0.0, weights=cc.WEIGHTS)
    base_cols = [list(cs) for cs in dw._colsets]
    rows = [im_row(dw, [list(c) for c in base_cols], facs, hs,
                   "base_cg_columns_only", ref_obj, 0, im_limit)]
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    limits = [float(x) for x in os.environ.get(
        "INC_LIMITS", "10,60,120,300").split(",")]
    opt_limit = float(os.environ.get("OPT_LIMIT_S", "2400"))
    plans = []
    for L in limits + [opt_limit]:
        t0 = time.perf_counter()
        r = solve_mip(mip, time_limit_s=L, mip_rel_gap=0.0)
        rec = {"limit_s": L, "status": str(r["status"]),
               "objective": r.get("objective"), "gap": r.get("gap"),
               "wall_s": round(time.perf_counter() - t0, 1)}
        if r["x"] is not None:
            rec["qtys"] = cc.qty_from_mip_x(r["x"], meta["maps"],
                                            meta["offsets"])
        plans.append(rec)

    def cols_of(rec):
        return [_column(f, hs, cc.DAYS, q, None, cc.WEIGHTS)
                for f, q in zip(facs, rec["qtys"])]

    inc = [p for p in plans[:-1] if "qtys" in p]
    opt = plans[-1]
    # (b) each incumbent alone
    for p in inc:
        cs = [list(c) for c in base_cols]
        for i, c in enumerate(cols_of(p)):
            cs[i].append(c)
        rows.append(im_row(dw, cs, facs, hs,
                           f"b_alone_incumbent_{int(p['limit_s'])}s",
                           ref_obj, 1, im_limit))
    # (c) cumulative
    cs = [list(c) for c in base_cols]
    for k, p in enumerate(inc, 1):
        for i, c in enumerate(cols_of(p)):
            cs[i].append(c)
        rows.append(im_row(dw, [list(c) for c in cs], facs, hs,
                           f"c_cumulative_first_{k}_incumbents", ref_obj, k,
                           im_limit))
    # (a) trivial
    if "qtys" in opt and "Optimal" in opt["status"]:
        cs = [list(c) for c in base_cols]
        for i, c in enumerate(cols_of(opt)):
            cs[i].append(c)
        rows.append(im_row(dw, cs, facs, hs,
                           "a_TRIVIAL_optimal_plan_added", ref_obj, 1,
                           im_limit))
    res = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "class": {"n": n, "seed_base": seed, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "weights": mine["weights"], "weights_verdict": wv,
           "pools_hash": h, "pools_verdict": "pools_same",
           "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "cg": {"status": dw.status, "converged": dw.converged,
                  "certified": dw.bound_certified, "lp":
                  dw.master_series[-1] if dw.master_series else None,
                  "columns_per_plant": [len(c) for c in base_cols]},
           "reference": {"source": src, "status": ref.get("status"),
                         "objective": ref_obj},
           "monolith_plans": [{k: v for k, v in p.items() if k != "qtys"}
                              for p in plans],
           "rows": rows,
           "note": ("Does not show that CG generates these columns; shows "
                    "only what the integer master can reach from them. (a) "
                    "is trivial.")}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: res[k] for k in ("seed", "weights_verdict",
                                          "pools_verdict")}))
    for r_ in rows:
        print(json.dumps({k: r_[k] for k in ("config", "im_status",
                                             "upper_bound")}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), sys.argv[2], sys.argv[3]))
