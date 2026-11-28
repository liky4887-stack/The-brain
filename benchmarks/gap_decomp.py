"""Where does the CG-LP vs monolith difference come from? (measured only)

python benchmarks/gap_decomp.py SEED LIMIT_S OUT.json CMP.json
CMP.json = the guarded compare row of the SAME seed (wfix2/cmp-SEED.json).
Per seed: (a) the guard first: weights (require_comparable) and pools_hash
must match the CMP row, else the run is refused (exit 2) before any solve;
(b) LP relaxation of the monolith (all integrality dropped), (c) monolith
incumbent at LIMIT_S with status/gap, decomposed by the independent
validator into setup/late/early terms at the recorded weights (residual vs
the solver objective recorded), (d) the CG converged LP and the uncoupled
sum from the CMP row. Nothing here is a claim of cause: it reports
magnitudes. Class from env CMP_SUPPLIER_FACTOR / CMP_LABOR_FACTOR / CMP_SIZE."""
import dataclasses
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
from brain_core.rolling.coupled import (build_coupled_mip,  # noqa: E402
                                        validate_coupled_plan)
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402


def main(seed, limit, out, cmp_path):
    n = int(os.environ.get("CMP_SIZE", "2"))
    cmp_row = json.load(open(cmp_path))
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    h = pools_hash(sup, lab)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early,
                        "energy": cc.WEIGHTS.energy}}
    try:
        wv = require_comparable(mine, {"weights": cmp_row["weights"]},
                                "gap_decomp")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        print("REFUSED", e)
        return 2
    if h != cmp_row["pools_hash"]:
        json.dump({"seed": seed, "refused": "pools_hash differs",
                   "mine": h, "cmp": cmp_row["pools_hash"]}, open(out, "w"))
        print("REFUSED pools_hash differs")
        return 3
    facs = [p.factory for p in ps]
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    relaxed = dataclasses.replace(
        mip, integrality=np.zeros_like(mip.integrality))
    t0 = time.perf_counter()
    lp = solve_mip(relaxed, time_limit_s=limit)
    lp_wall = time.perf_counter() - t0
    t0 = time.perf_counter()
    r = solve_mip(mip, time_limit_s=limit, mip_rel_gap=0.0)
    wall = time.perf_counter() - t0
    row = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "weights": mine["weights"], "pools_hash": h,
           "weights_verdict": wv, "pools_verdict": "pools_same",
           "class": {"n": n, "seed_base": seed, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS},
           "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "cg_converged_lp": cmp_row["cg"]["lower_bound"],
           "uncoupled_objective_sum": solo,
           "monolith_lp_relaxation": {"status": str(lp["status"]),
                                      "objective": lp.get("objective"),
                                      "wall_s": round(lp_wall, 1)},
           "monolith": {"status": str(r["status"]), "objective":
                        r.get("objective"), "gap": r.get("gap"),
                        "nodes": r.get("node_count"), "limit_s": limit,
                        "wall_s": round(wall, 1),
                        "int_violation": r.get("int_violation")}}
    if r["x"] is not None:
        q = cc.qty_from_mip_x(r["x"], meta["maps"], meta["offsets"])
        probs, k = validate_coupled_plan(facs, q, hs, cc.DAYS, cap,
                                         supplier_cap=sup, labor_cap=lab)
        w = cc.WEIGHTS
        terms = {"setup": w.setup * k["setups"],
                 "late": w.late * k["backlog_unit_days"],
                 "early": w.early * k["early_unit_days"]}
        row["incumbent_terms"] = {**terms, "setups": k["setups"],
                                  "backlog_unit_days": k["backlog_unit_days"],
                                  "early_unit_days": k["early_unit_days"],
                                  "sum_terms": sum(terms.values()),
                                  "residual_vs_objective":
                                  r["objective"] - sum(terms.values()),
                                  "validator_problems": len(probs)}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: row[k] for k in (
        "seed", "weights_verdict", "pools_verdict", "cg_converged_lp",
        "monolith_lp_relaxation", "monolith", "incumbent_terms")
        if k in row}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), float(sys.argv[2]), sys.argv[3],
                  sys.argv[4]))
