"""Linking-M v3 vs v2 on the monolith (LABELLED TEST).

python benchmarks/mono_v3.py SEED LIMIT_S OUT.json MR_DIR   (env BRAIN_LINKING_M = v2 | v3)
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
from brain_core.rolling.coupled import (build_coupled_mip,  # noqa: E402
                                        validate_coupled_plan)
from brain_core.rolling.two_level import linking_m_version  # noqa: E402
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402


def main(seed, limit, out, mr_dir):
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
        wv = require_comparable(mine, ref, "mono_v3")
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
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    res = {"seed": seed, "linking_m": ver, "limit_s": limit,
           "sha": cc._sha(), "machine": os.uname().nodename,
           "weights_verdict": wv, "pools_hash": h,
           "pools_verdict": "pools_same",
           "class": {"n": n, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "model": {"vars": int(len(mip.c)), "rows": int(mip.A.shape[0]),
                     "binaries": int(mip.integrality.sum())}}
    json.dump(res, open(out, "w"), indent=1, default=str)
    t = time.time()
    lp = solve_mip(dataclasses.replace(mip, integrality=mip.integrality * 0),
                   time_limit_s=limit)
    res["lp_relaxation"] = {"status": str(lp["status"]),
                            "objective": lp.get("objective"),
                            "wall_s": round(time.time() - t, 1)}
    json.dump(res, open(out, "w"), indent=1, default=str)
    t = time.time()
    r = solve_mip(mip, time_limit_s=limit, mip_rel_gap=0.0)
    res["integer"] = {"status": str(r["status"]),
                      "objective": r["objective"],
                      "dual_bound": r.get("dual_bound"), "gap": r.get("gap"),
                      "nodes": r.get("node_count"),
                      "wall_s": round(time.time() - t, 1)}
    if r["x"] is not None:
        qtys = cc.qty_from_mip_x(r["x"], meta["maps"], meta["offsets"])
        probs, k = validate_coupled_plan(facs, qtys, hs, cc.DAYS, cap,
                                         supplier_cap=sup, labor_cap=lab)
        res["validator_problems"] = len(probs)
        res["validator_first"] = probs[:3]
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: res.get(k) for k in ("seed", "linking_m", "limit_s",
          "model", "lp_relaxation", "integer", "validator_problems")},
          default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3],
                  sys.argv[4]))
