"""Why is the integer master over a CG column set feasible or infeasible?

python benchmarks/cg_im_diag.py SEED INC_LIMIT_S OUT.json MR_DIR
Guard first (as cg_integer_master). Two CG runs, same class: UNSEEDED (the
repo default seed = uncoupled optima) and SEEDED (plant projections of an
independent monolith incumbent, INC_LIMIT_S). For each column set (unseeded
all; seeded all; seeded with the seed column removed) the master rows are
exactly: one pool row per (material, day) / labor day (usage <= cap) and one
convexity row per plant (sum of its columns = 1); NO demand-cover row (demand
is inside each column; a plant plan that misses demand pays lateness in the
column cost). So infeasibility can only come from the pool rows. Per set:
  - the column counts, cost distribution (n columns above 1e5), total qty
    of the cheapest and of the costliest column per plant;
  - an ELASTIC integer master: min sum_r slack_r / cap_r (slack on each pool
    row, binary column choice): 0 = a feasible combination exists; else the
    minimum total normalised violation and the pool rows violated (key, cap,
    usage of that best combination, over);
  - the same elastic problem with continuous column weights (LP): infeasible
    integer but feasible LP = integrality of the pool rows is what blocks;
  - for a feasible plain integer master: the selected column indices, their
    costs, and CG iteration of origin is the index order (first-priced = low
    index) so the indices are reported.
Nothing here names a cause beyond the rows it measures."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
import numpy as np  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import (ComparisonRefused,  # noqa: E402
                                             require_comparable)
from brain_core.rolling.coupled import (build_coupled_mip,  # noqa: E402
                                        validate_coupled_plan)
from brain_core.rolling import coupled_dw as cdw  # noqa: E402
from brain_core.rolling.coupled_dw import column_generation  # noqa: E402
from brain_core.solvers.highs_mip import MIP, solve_mip  # noqa: E402
from scipy.sparse import lil_matrix  # noqa: E402


def master(colsets, pools, caps, elastic, integer, plain_pick=False,
           art=False):
    cols = []
    for p_i, cs in enumerate(colsets):
        for j, c in enumerate(cs):
            cols.append((p_i, j, c["cost"], np.array(
                [c["mat"].get(k, 0.0) + c["lab"].get(k, 0.0)
                 for k in pools])))
    n_c = len(cols)
    n_r = len(pools)
    n_p = len(colsets)
    n_s = n_r if elastic else 0
    n = n_c + n_s
    A = lil_matrix((n_r + n_p, n))
    for j, (p_i, _j, _c, u) in enumerate(cols):
        for r in range(n_r):
            if u[r]:
                A[r, j] = u[r]
        A[n_r + p_i, j] = 1.0
    for r in range(n_s):
        A[r, n_c + r] = -1.0
    c = np.zeros(n)
    if art:
        # the CG master LP itself: real costs scaled by 1/max cost, artificial
        # pool borrowing at BIGM_REL (1e3) x max cost, as in coupled_dw
        mc = max([abs(x[2]) for x in cols] + [1.0])
        c[:n_c] = [x[2] / mc for x in cols]
        c[n_c:] = 1000.0
    elif elastic:
        for r in range(n_r):
            c[n_c + r] = 1.0 / max(float(caps[r]), 1.0)
    else:
        c[:n_c] = [x[2] for x in cols]
    lb = np.zeros(n)
    ub = np.concatenate([np.ones(n_c), np.full(n_s, np.inf)])
    integ = np.concatenate([np.ones(n_c) if integer else np.zeros(n_c),
                            np.zeros(n_s)])
    mip = MIP("diag", c, A.tocsr(), tuple(["L"] * n_r + ["E"] * n_p),
              np.concatenate([np.array(caps, float), np.ones(n_p)]),
              lb, ub, integ)
    sol = solve_mip(mip, time_limit_s=float(os.environ.get("IM_LIMIT_S",
                                                           "300")))
    out = {"status": str(sol["status"]), "objective": sol.get("objective")}
    if sol["x"] is not None:
        x = sol["x"]
        use = np.zeros(n_r)
        for j, (_p, _j, _c, u) in enumerate(cols):
            use += u * x[j]
        if art:
            sl = x[n_c:]
            out["artificial_total"] = float(sl.sum())
            out["artificial_rows"] = int((sl > 1e-9).sum())
            out["artificial_pools"] = sorted(
                [(repr(pools[r]), float(caps[r]), float(use[r]),
                  float(sl[r])) for r in range(n_r) if sl[r] > 1e-9],
                key=lambda t: -t[3])[:40]
            out["real_cost_of_lp"] = float(sum(
                cols[j][2] * x[j] for j in range(n_c)))
        if elastic and not art:
            over = [(repr(pools[r]), float(caps[r]), float(use[r]),
                     float(use[r] - caps[r])) for r in range(n_r)
                    if use[r] - caps[r] > 1e-6 * max(caps[r], 1.0)]
            over.sort(key=lambda t: -t[3] / max(t[1], 1.0))
            out["violated_rows"] = len(over)
            out["top_violated_pools"] = over[:5]
        else:
            out["selected"] = [(p, j, cols[i][2]) for i, (p, j, _c, _u) in
                               enumerate(cols) if x[i] > 0.5]
    return out


def describe(colsets):
    d = []
    for cs in colsets:
        cost = [c["cost"] for c in cs]
        qt = [sum(c["qty"].values()) for c in cs]
        d.append({"columns": len(cs), "n_cost_gt_1e5": sum(x > 1e5 for x in cost),
                  "min_cost": min(cost), "max_cost": max(cost),
                  "qty_of_costliest": qt[int(np.argmax(cost))],
                  "qty_of_cheapest": qt[int(np.argmin(cost))],
                  "qty_median": float(np.median(qt))})
    return d


def breakdown(sel, colsets, facs, hs, cap, sup, lab):
    """Cost of the selected plan split by the real model terms, recomputed by
    the independent validator from the selected plant plans; no artificial or
    penalty column exists in a valid selection (the master is checked for
    zero artificial usage by integer_master; here the selection is made over
    the real columns only)."""
    qtys = [colsets[p][j]["qty"] for p, j, _c in sel]
    probs, k = validate_coupled_plan(facs, qtys, hs, cc.DAYS, cap,
                                     supplier_cap=sup, labor_cap=lab)
    w = cc.WEIGHTS
    t = {"setup": w.setup * k["setups"],
         "late": w.late * k["backlog_unit_days"],
         "early": w.early * k["early_unit_days"]}
    return {"validator_problems": len(probs), "terms": t,
            "sum_terms": sum(t.values()),
            "sum_selected_column_costs": sum(c for _p, _j, c in sel),
            "backlog_unit_days": k["backlog_unit_days"],
            "setups": k["setups"]}


def _cg_master(colsets, pools, caps):
    # the CG code's own restricted master on this column set: objective,
    # artificial total, status (the quantity the CG loop itself saw)
    r = cdw._solve_master(colsets, pools, caps)
    return {"objective": r[0], "artificial_total": r[3], "status": r[4],
            "n_weights_gt_1e-9": int((r[5] > 1e-9).sum()) if r[5] is not None else None,
            "n_fractional_weights": int(((r[5] > 1e-6) & (r[5] < 1 - 1e-6)).sum()) if r[5] is not None else None}


def variant(label, colsets, pools, caps, ctx=None):
    ip = master(colsets, pools, caps, False, True)
    if ctx and ip.get("selected"):
        ip["breakdown"] = breakdown(ip["selected"], colsets, *ctx)
    return {"label": label, "describe": describe(colsets),
            "integer_plain": ip,
            "elastic_integer": master(colsets, pools, caps, True, True),
            "elastic_lp": master(colsets, pools, caps, True, False),
            "cg_solve_master": _cg_master(colsets, pools, caps),
            "final_master_lp": master(colsets, pools, caps, True, False,
                                      art=True)}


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
        wv = require_comparable(mine, ref, "cg_im_diag")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        return 2
    if ref.get("pools_hash") != h:
        json.dump({"seed": seed, "refused": "pools_hash differs"}, open(out, "w"))
        return 3
    facs = [p.factory for p in ps]
    kw = dict(supplier_cap=sup, labor_cap=lab,
              max_iter=int(os.environ.get("CG_ITERS", "400")),
              time_limit_s=30.0, wall_s=float(os.environ.get("CG_WALL_S",
                                                             "900")),
              tol_rel=0.0, weights=cc.WEIGHTS)
    dw0 = column_generation(facs, hs, cc.DAYS, cap, seed_qtys=None, **kw)
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    r = solve_mip(mip, time_limit_s=inc_limit, mip_rel_gap=0.0)
    seed_q = cc.qty_from_mip_x(r["x"], meta["maps"], meta["offsets"])
    dw1 = column_generation(facs, hs, cc.DAYS, cap, seed_qtys=seed_q, **kw)
    pools, caps = dw0._pools, dw0._caps
    ctx = (facs, hs, cap, sup, lab)
    vs = [variant("unseeded_all_columns", dw0._colsets, pools, caps, ctx),
          variant("seeded_all_columns", dw1._colsets, pools, caps, ctx),
          variant("seeded_seed_column_removed",
                  [list(c[1:]) for c in dw1._colsets], pools, caps, ctx)]
    res = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "class": {"n": n, "seed_base": seed, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "weights": mine["weights"], "weights_verdict": wv,
           "pools_hash": h, "pools_verdict": "pools_same",
           "n_pool_rows": len(pools), "master_rows": "pool rows + 1 convexity row per plant; no demand-cover row",
           "cg_unseeded": {"status": dw0.status, "certified": dw0.bound_certified,
                           "iterations": dw0.iterations,
                           "lp": dw0.master_series[-1] if dw0.master_series else None,
                           "artificial_msgs": [m for m in dw0.problems
                                               if "artificial" in m][-3:]},
           "cg_seeded": {"status": dw1.status, "certified": dw1.bound_certified,
                         "iterations": dw1.iterations,
                         "lp": dw1.master_series[-1] if dw1.master_series else None,
                         "artificial_msgs": [m for m in dw1.problems
                                             if "artificial" in m][-3:],
                         "seed_incumbent_limit_s": inc_limit},
           "variants": vs}
    json.dump(res, open(out, "w"), indent=1, default=str)
    for v in vs:
        print(json.dumps({"label": v["label"],
                          "plain": v["integer_plain"]["status"][:40],
                          "elastic_int": [v["elastic_integer"]["objective"],
                                          v["elastic_integer"].get("violated_rows")],
                          "elastic_lp": v["elastic_lp"]["objective"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3],
                  sys.argv[4]))
