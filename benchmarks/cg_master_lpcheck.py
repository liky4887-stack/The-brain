"""READ-ONLY diagnostic: the FINAL restricted master of a CG run is captured
(c, A_ub, b_ub, A_eq, b_eq exactly as _solve_master builds them) and solved
with several HiGHS settings. For every solution: objective (scaled and in
original cost units), max primal violation of A_ub x <= b, A_eq x = b, x >= 0
(float and EXACT rational evaluation of the returned x), dual objective and
duality gap from the returned marginals, min reduced cost. No solver change.
python benchmarks/cg_master_lpcheck.py SEED LIMIT_S OUT.json MR_DIR  (env BRAIN_LINKING_M, BRAIN_CG_MASTER_CHECK)"""
import json, os, sys
from fractions import Fraction
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import require_comparable  # noqa: E402
from brain_core.rolling import coupled_dw as dwm  # noqa: E402
from brain_core.rolling.two_level import linking_m_version  # noqa: E402
import scipy.optimize as so  # noqa: E402


def exact_viol(A_ub, b_ub, A_eq, b_eq, x):
    X = [Fraction(float(v)) for v in x]
    worst_ub = Fraction(0)
    Au = A_ub.tocsr()
    for i in range(Au.shape[0]):
        s = sum((Fraction(float(Au.data[k])) * X[Au.indices[k]] for k in range(Au.indptr[i], Au.indptr[i + 1])), Fraction(0))
        worst_ub = max(worst_ub, s - Fraction(float(b_ub[i])))
    worst_eq = Fraction(0)
    Ae = A_eq.tocsr()
    for i in range(Ae.shape[0]):
        s = sum((Fraction(float(Ae.data[k])) * X[Ae.indices[k]] for k in range(Ae.indptr[i], Ae.indptr[i + 1])), Fraction(0))
        worst_eq = max(worst_eq, abs(s - Fraction(float(b_eq[i]))))
    worst_x = max([Fraction(0)] + [-v for v in X])
    return float(worst_ub), float(worst_eq), float(worst_x)


def exact_obj(c, x):
    return float(sum((Fraction(float(a)) * Fraction(float(b)) for a, b in zip(c, x)), Fraction(0)))


def _rc_exact(c, A_ub, A_eq, mi, me):
    n = A_ub.shape[1]
    rc = [Fraction(float(v)) for v in c]
    Au = A_ub.tocsc(); Ae = A_eq.tocsc()
    for j in range(n):
        for k in range(Au.indptr[j], Au.indptr[j + 1]):
            rc[j] -= Fraction(float(Au.data[k])) * Fraction(float(mi[Au.indices[k]]))
        for k in range(Ae.indptr[j], Ae.indptr[j + 1]):
            rc[j] -= Fraction(float(Ae.data[k])) * Fraction(float(me[Ae.indices[k]]))
    return rc


def exact_dual(b_ub, b_eq, mi, me):
    return float(sum((Fraction(float(a)) * Fraction(float(b)) for a, b in zip(b_ub, mi)), Fraction(0))
                 + sum((Fraction(float(a)) * Fraction(float(b)) for a, b in zip(b_eq, me)), Fraction(0)))


def exact_lb(c, A_ub, A_eq, mi, me, n_real):
    """Exact dual objective + sum over REAL columns of min(0, rc) (each real
    column weight <= 1 by convexity). Artificial columns excluded (reported
    separately), so this is a lower bound only if their rc >= 0."""
    rc = _rc_exact(c, A_ub, A_eq, mi, me)
    d = Fraction(exact_dual(b_ub_g[0], b_eq_g[0], mi, me)) if False else None
    return float(sum((min(Fraction(0), r) for r in rc[:n_real]), Fraction(0))) + exact_dual(b_ub_g[0], b_eq_g[0], mi, me)


def exact_art_rc(c, A_ub, A_eq, mi, me, n_real):
    rc = _rc_exact(c, A_ub, A_eq, mi, me)
    return float(min(rc[n_real:]))


b_ub_g, b_eq_g = [None], [None]


def identity_parts(c, A_ub, A_eq, b_ub, b_eq, x, mi, me, scale):
    """EXACT identity c.x - D = sum_j rc_j x_j + sum_i mi_i (A_ub x - b_ub)_i
    + sum_k me_k (A_eq x - b_eq)_k. Returns the parts in original cost units."""
    rc = _rc_exact(c, A_ub, A_eq, mi, me)
    X = [Fraction(float(v)) for v in x]
    part_rc = sum((r * v for r, v in zip(rc, X)), Fraction(0))
    Au = A_ub.tocsr(); part_ub = Fraction(0)
    for i in range(Au.shape[0]):
        ax = sum((Fraction(float(Au.data[k])) * X[Au.indices[k]] for k in range(Au.indptr[i], Au.indptr[i + 1])), Fraction(0))
        part_ub += Fraction(float(mi[i])) * (ax - Fraction(float(b_ub[i])))
    Ae = A_eq.tocsr(); part_eq = Fraction(0)
    for i in range(Ae.shape[0]):
        ax = sum((Fraction(float(Ae.data[k])) * X[Ae.indices[k]] for k in range(Ae.indptr[i], Ae.indptr[i + 1])), Fraction(0))
        part_eq += Fraction(float(me[i])) * (ax - Fraction(float(b_eq[i])))
    return {"sum_rc_x": float(part_rc) / scale, "sum_mi_viol_ub": float(part_ub) / scale,
            "sum_me_viol_eq": float(part_eq) / scale}


def main(seed, limit, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "2"))
    src, ref = find_ref(mr_dir, seed)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early, "energy": cc.WEIGHTS.energy}}
    wv = require_comparable(mine, ref, "lpcheck")
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    assert ref.get("pools_hash") == h
    facs = [p.factory for p in ps]
    dw = dwm.column_generation(facs, hs, cc.DAYS, cap, supplier_cap=sup,
                               labor_cap=lab, max_iter=400, time_limit_s=30.0,
                               seed_qtys=None, wall_s=float(limit), tol_rel=0.0,
                               weights=cc.WEIGHTS)
    res = {"seed": seed, "linking_m": linking_m_version(),
           "master_dual_check": os.environ.get("BRAIN_CG_MASTER_CHECK", "0"),
           "sha": cc._sha(), "machine": os.uname().nodename,
           "weights_verdict": wv, "pools_hash": h,
           "status": dw.status, "iterations": dw.iterations,
           "certified": dw.bound_certified, "lower_bound": dw.lower_bound}
    cap_args = {}
    real = so.linprog

    def rec(c, A_ub=None, b_ub=None, A_eq=None, b_eq=None, **k):
        cap_args.update(c=c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq)
        return real(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, **k)
    so.linprog = rec
    try:
        dwm._solve_master(dw._colsets, dw._pools, dw._caps)
    finally:
        so.linprog = real
    c, A_ub, b_ub, A_eq, b_eq = (cap_args[k] for k in ("c", "A_ub", "b_ub", "A_eq", "b_eq"))
    A_ub = A_ub.tocsr(); A_eq = A_eq.tocsr()
    maxc = max([abs(cc_) for cs in dw._colsets for col in cs for cc_ in [col["cost"]]] + [1.0])
    scale = 1.0 / maxc
    res["master"] = {"rows_ub": A_ub.shape[0], "rows_eq": A_eq.shape[0], "cols": A_ub.shape[1], "scale": scale}
    tight = {"primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10}
    variants = {
        "default_tol1e-10": ("highs", dict(tight)),
        "nopresolve_tol1e-10": ("highs", dict(tight, presolve=False)),
        "ds_nopresolve": ("highs-ds", dict(tight, presolve=False)),
        "ds_presolve": ("highs-ds", dict(tight)),
        "nopresolve_noscale": ("highs", dict(tight, presolve=False, simplex_scale_strategy=0)),
        "presolve_noscale": ("highs", dict(tight, simplex_scale_strategy=0)),
        "ipm_tight": ("highs-ipm", {"ipm_optimality_tolerance": 1e-12, "primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10}),
        "ipm_tight_nopresolve": ("highs-ipm", {"ipm_optimality_tolerance": 1e-12, "primal_feasibility_tolerance": 1e-10, "dual_feasibility_tolerance": 1e-10, "presolve": False}),
    }
    b_ub_g[0], b_eq_g[0] = b_ub, b_eq
    rows = []
    for name, (method, opts) in variants.items():
        try:
            r = real(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=(0.0, None), method=method, options=opts)
        except Exception as e:  # recorded, never silent
            rows.append({"variant": name, "error": f"{type(e).__name__}: {e}"}); continue
        row = {"variant": name, "status": r.status, "message": r.message}
        if r.status == 0 or getattr(r, "x", None) is not None:
            x = np.asarray(r.x)
            mi = np.asarray(r.ineqlin.marginals); me = np.asarray(r.eqlin.marginals)
            rc = c - A_ub.T @ mi - A_eq.T @ me
            vu, ve, vx = exact_viol(A_ub, b_ub, A_eq, b_eq, x)
            row.update({
                "obj_orig": float(c @ x) / scale,
                "obj_exact_of_returned_x_orig": exact_obj(c, x) / scale,
                "reported_fun_orig": float(r.fun) / scale,
                "dual_obj_orig": float(np.dot(b_ub, mi) + np.dot(b_eq, me)) / scale,
                "max_viol_ub_exact": vu, "max_viol_eq_exact": ve, "max_neg_x_exact": vx,
                "min_rc_orig": float(rc.min()) / scale,
                "exact_dual_obj_orig": exact_dual(b_ub, b_eq, mi, me) / scale,
                "exact_LB_real_cols_orig": exact_lb(c, A_ub, A_eq, mi, me, A_ub.shape[1] - A_ub.shape[0]) / scale,
                "exact_min_rc_art_orig": exact_art_rc(c, A_ub, A_eq, mi, me, A_ub.shape[1] - A_ub.shape[0]) / scale,
                "max_abs_dual_ub_orig": float(np.abs(mi).max()) / scale,
                "max_dual_ub_sign_pos_orig": float(mi.max()) / scale,
                "identity_parts_orig": identity_parts(c, A_ub, A_eq, b_ub, b_eq, x, mi, me, scale),
                "artificial_usage": float(x[len(x) - A_ub.shape[0]:].sum()),
            })
        rows.append(row)
    res["solves"] = rows
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))


if __name__ == "__main__":
    main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3], sys.argv[4])
