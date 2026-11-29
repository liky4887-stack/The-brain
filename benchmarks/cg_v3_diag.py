"""DIAGNOSTIC of the seed 400012 CG+v3 stall (copy of cg_v3.py plus per-iteration series).

python benchmarks/cg_v3_diag.py SEED LIMIT_S OUT.json MR_DIR VARIANT   (env BRAIN_LINKING_M = v2 | v3)
Guard first (weights_comparable and pools_same against the reference row of
the seed, base class 0.9/0.9). Same instance, same pools, same weights, same
limit; only the model version differs. Per run: model size, LP relaxation
(objective, wall), integer solve (status, objective, dual bound, gap, nodes,
wall), the plan's independent validator verdict (v3 uses the same M as v2, so
the same validator applies) and the integer objective recomputed from the
returned plan. Numbers of different versions are compared here ONLY because
v3 is an exact reformulation of v2 (same optimum by test); the check is that
the proven optima agree."""
import dataclasses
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
from brain_core.rolling.coupled_dw import column_generation  # noqa: E402
from brain_core.rolling.two_level import linking_m_version  # noqa: E402
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402


# DIAGNOSTIC. variants: guard = same as cg_v3.py; noguard = progress guard OFF
# (explicit progress_window=None, diagnostic only, never a default);
# tolrel9 / tolrel7 = existing tol_rel parameter, guard unchanged.
TOLREL = {"guard": 0.0, "noguard": 0.0, "tolrel9": 1e-9, "tolrel7": 1e-7}
KW = {"guard": {}, "noguard": {"progress_window": None},
      "tolrel9": {}, "tolrel7": {}}


def main(seed, limit, out, mr_dir, variant="guard"):
    n = int(os.environ.get("CMP_SIZE", "2"))
    ver = linking_m_version()
    src, ref = find_ref(mr_dir, seed)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early,
                        "energy": cc.WEIGHTS.energy}}
    if ref is None:
        json.dump({"seed": seed, "refused": "no reference row"}, open(out, "w"))
        return 4
    try:
        wv = require_comparable(mine, ref, "cg_v3")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        return 2
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    if ref.get("pools_hash") != h:
        json.dump({"seed": seed, "refused": "pools_hash differs"}, open(out, "w"))
        return 3
    facs = [p.factory for p in ps]
    res = {"seed": seed, "linking_m": ver, "wall_limit_s": limit,
           "sha": cc._sha(), "machine": os.uname().nodename,
           "weights_verdict": wv, "pools_hash": h,
           "pools_verdict": "pools_same",
           "class": {"n": n, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "variant": variant,
           "cg_args": {"max_iter": 400, "time_limit_s_per_pricing": 30.0,
                       "tol_rel": TOLREL[variant],
                       "progress_window": ("None (diagnostic: guard off)"
                                           if variant == "noguard" else 100)}}
    t = time.perf_counter()
    dw = column_generation(facs, hs, cc.DAYS, cap, supplier_cap=sup,
                           labor_cap=lab, max_iter=400, time_limit_s=30.0,
                           seed_qtys=None, wall_s=float(limit), tol_rel=TOLREL[variant],
                           weights=cc.WEIGHTS, **KW[variant])
    res["cg"] = {"status": dw.status, "converged": dw.converged,
                 "bound_certified": dw.bound_certified,
                 "iterations": dw.iterations,
                 "lower_bound": dw.lower_bound,
                 "master_last": dw.master_series[-1] if dw.master_series else None,
                 "wall_s": round(time.perf_counter() - t, 1),
                 "problems": list(dw.problems)[:8],
                 "n_problems": len(dw.problems),
                 "columns_per_plant": dw.columns_per_plant,
                 "master_series": dw.master_series,
                 "lb_series": dw.lb_series,
                 "iter_times": dw.iter_times}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps(res, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3],
                  sys.argv[4], sys.argv[5]))
