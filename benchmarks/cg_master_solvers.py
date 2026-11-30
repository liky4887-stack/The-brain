"""READ-ONLY diagnostic: re-solve a dumped final master with several HiGHS algorithms. No code change to the solver. Modes dump (as before) and solve. Old docstring: two modes (each CG run in its OWN process, because a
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


def solve(fa, out):
    """Rebuild the restricted master exactly as _solve_master does (same
    cost scale, same artificial columns, same tolerances) from the dumped
    columns and solve it with each HiGHS configuration. Every result is
    checked in exact rational arithmetic: dual sign, reduced costs, primal
    feasibility, and the dual objective b.y against the primal c.x."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import lil_matrix
    d = json.load(open(fa))
    pools, cs = as_colsets(d)
    caps = d["caps"]
    n_pools, n_plants = len(pools), len(cs)
    cols = []
    for p_i, pl in enumerate(cs):
        for c in pl:
            cols.append((p_i, c["cost"], np.array([c["mat"].get(k, 0.0) for k in pools])))
    art0 = len(cols)
    maxc = max([abs(cc) for _p, cc, _u in cols] + [1.0])
    scale = dwm.MASTER_COST_SCALE if dwm.MASTER_COST_SCALE else 1.0 / maxc
    big = dwm.BIGM if dwm.MASTER_COST_SCALE else dwm.BIGM_REL * maxc
    for r in range(n_pools):
        e = np.zeros(n_pools); e[r] = -1.0
        cols.append((None, big, e))
    n = len(cols)
    c = np.array([cc for _p, cc, _u in cols]) * scale
    A_ub = lil_matrix((n_pools, n))
    for j, (_p, _cc, u) in enumerate(cols):
        for r in range(n_pools):
            if u[r]:
                A_ub[r, j] = u[r]
    A_eq = lil_matrix((n_plants, n))
    for j, (p_i, _cc, _u) in enumerate(cols):
        if p_i is not None:
            A_eq[p_i, j] = 1.0
    A_ub, A_eq = A_ub.tocsr(), A_eq.tocsr()
    b_ub, b_eq = np.array(caps, dtype=float), np.ones(n_plants)
    tol = dwm.MASTER_LP_TOL
    cfgs = {
        "highs_default_presolve_on": ("highs", {"primal_feasibility_tolerance": tol, "dual_feasibility_tolerance": tol}),
        "highs_presolve_off": ("highs", {"primal_feasibility_tolerance": tol, "dual_feasibility_tolerance": tol, "presolve": False}),
        "highs-ds": ("highs-ds", {"primal_feasibility_tolerance": tol, "dual_feasibility_tolerance": tol}),
        "highs-ds_presolve_off": ("highs-ds", {"primal_feasibility_tolerance": tol, "dual_feasibility_tolerance": tol, "presolve": False}),
        "highs-ipm_default_crossover": ("highs-ipm", {"ipm_optimality_tolerance": tol}),
        "highs-ipm_presolve_off": ("highs-ipm", {"ipm_optimality_tolerance": tol, "presolve": False}),
    }
    F = lambda x: Fraction(float(x))
    rows = {}
    for name, (method, opts) in cfgs.items():
        try:
            r = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq,
                        bounds=(0.0, None), method=method, options=opts)
        except Exception as exc:
            rows[name] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        row = {"status": int(r.status), "message": r.message}
        if r.status == 0 and r.x is not None:
            y_ub = np.asarray(r.ineqlin.marginals); y_eq = np.asarray(r.eqlin.marginals)
            x = np.asarray(r.x)
            primal = sum(F(cj) * F(xj) for cj, xj in zip(c, x)) / F(scale)
            dualobj = (sum(F(a) * F(b) for a, b in zip(b_ub, y_ub)) + sum(F(a) * F(b) for a, b in zip(b_eq, y_eq))) / F(scale)
            ineq_res = [float(sum((F(A_ub[i, j]) * F(x[j]) for j in A_ub[i].indices), Fraction(0)) - F(b_ub[i])) for i in range(n_pools)]
            eq_res = [float(sum((F(A_eq[i, j]) * F(x[j]) for j in A_eq[i].indices), Fraction(0)) - F(b_eq[i])) for i in range(n_plants)]
            rcs = []
            for j in range(n):
                rc = F(c[j]) - sum((F(A_ub[i, j]) * F(y_ub[i]) for i in range(n_pools)), Fraction(0)) - sum((F(A_eq[i, j]) * F(y_eq[i]) for i in range(n_plants)), Fraction(0))
                rcs.append(float(rc))
            row.update({
                "primal_objective_exact": float(primal), "scipy_fun_unscaled": float(r.fun) / scale,
                "dual_objective_exact_b_dot_y": float(dualobj),
                "primal_minus_dual": float(primal - dualobj),
                "max_ub_dual (needs <=0)": float(np.max(y_ub)), "max_ub_dual_unscaled": float(np.max(y_ub)) / scale,
                "min_reduced_cost_scaled": min(rcs), "min_reduced_cost_unscaled": min(rcs) / scale,
                "max_ineq_violation": max(ineq_res), "max_eq_violation": max(abs(v) for v in eq_res),
                "artificial_usage": float(np.sum(x[art0:])),
            })
        rows[name] = row
    res = {"seed": d["seed"], "linking_m": d["linking_m"], "master_dual_check": d["master_dual_check"],
           "sha": d["sha"], "machine": d["machine"], "weights_verdict": d["weights_verdict"],
           "pools_hash": d["pools_hash"], "cg_iterations": d["iterations"],
           "cg_lower_bound": d["lower_bound"], "n_real_columns": art0, "n_rows": n_pools + n_plants,
           "scale": scale, "scipy": __import__("scipy").__version__, "configs": rows}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    if sys.argv[1] == "dump":
        dump(int(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5])
    else:
        solve(sys.argv[2], sys.argv[3])
