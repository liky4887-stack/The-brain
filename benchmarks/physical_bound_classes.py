"""Physical lateness bound across pool classes (does it hold outside calib3?).

For each class (supplier/labor factor) and seed: build the instance, compute
the raw-record lateness lower bound (guards.physical_bound), solve the
monolith with a short limit, validate the plan with the independent
validator and compare its backlog_unit_days with the bound. ANY feasible plan
must have backlog >= bound, so a time-limited incumbent is a valid test.
A bound of 0 is recorded as VACUOUS (it cannot fail). Measured only.

env: PBC_CLASSES="0.75:0.8,0.9:0.9,1.1:1.1" PBC_SEEDS="100003,..." PBC_LIMIT=15
usage: python benchmarks/physical_bound_classes.py OUT.json"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from brain_core.guards.physical_bound import lateness_lower_bound  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.rolling import two_level as T  # noqa: E402
from brain_core.rolling.coupled import (build_coupled_mip,  # noqa: E402
                                        validate_coupled_plan)
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402

TOL = 1e-6


def one(sup_f, lab_f, seed, limit, n=2):
    cc.SUPPLIER_FACTOR, cc.LABOR_FACTOR = sup_f, lab_f
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, _ = cc.binding_caps(ps, hs, cap)
    facs = [p.factory for p in ps]
    lb = lateness_lower_bound(facs, hs, cc.DAYS,
                              cap * (1 - T.DEFAULT_CHG_ALLOWANCE),
                              supplier_cap=sup, labor_cap=lab,
                              inv0s=[None] * n)
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    t0 = time.perf_counter()
    r = solve_mip(mip, time_limit_s=limit, mip_rel_gap=0.0)
    wall = time.perf_counter() - t0
    row = {"supplier": sup_f, "labor": lab_f, "seed": seed, "n": n,
           "pools_hash": pools_hash(sup, lab), "lower_bound": lb,
           "vacuous_bound_is_zero": lb <= 0.0,
           "mono_status": str(r["status"]), "mono_gap": r.get("gap"),
           "mono_wall_s": round(wall, 1), "limit_s": limit,
           "linking_m": T.linking_m_version(),
           "weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late}}
    if r["x"] is None:
        row.update(plan=None, verdict="no_incumbent_not_tested")
        return row
    q = cc.qty_from_mip_x(r["x"], meta["maps"], meta["offsets"])
    probs, k = validate_coupled_plan(facs, q, hs, cc.DAYS, cap,
                                     supplier_cap=sup, labor_cap=lab)
    bl = k["backlog_unit_days"]
    row.update(validator_problems=len(probs), backlog_unit_days=bl,
               ratio_backlog_over_bound=(bl / lb) if lb > 0 else None)
    if probs:
        row["verdict"] = "plan_invalid_not_tested"
    elif bl < lb * (1 - TOL) - 1e-9:
        row["verdict"] = "BOUND_VIOLATED"
    else:
        row["verdict"] = "holds" if lb > 0 else "holds_vacuous_bound_0"
    return row


if __name__ == "__main__":
    classes = [tuple(map(float, c.split(":"))) for c in
               os.environ.get("PBC_CLASSES", "0.75:0.8,0.9:0.9,1.1:1.1"
                              ).split(",")]
    seeds = [int(s) for s in os.environ.get(
        "PBC_SEEDS", "100003,200006,400012,500015").split(",")]
    limit = float(os.environ.get("PBC_LIMIT", "15"))
    rows = []
    for sf, lf in classes:
        for s in seeds:
            rows.append(one(sf, lf, s, limit))
            print(json.dumps({k: rows[-1].get(k) for k in (
                "supplier", "labor", "seed", "lower_bound",
                "backlog_unit_days", "verdict", "mono_status")}), flush=True)
            json.dump({"sha": cc._sha(), "rows": rows}, open(sys.argv[1], "w"),
                      indent=1, default=str)
