"""Branch-and-price on one seed (LABELLED TEST).  python benchmarks/bp_run.py SEED OUT.json MR_DIR

Guard first (weights and pools_hash against the reference row, refusal exit 2/3,
no reference exit 4), as every comparison script. Root = column_generation
(unseeded, certified), then branch_and_price with the setup-binary rule fixed
in the module docstring. Measures: does B&P find a 0-1 coupled plan (one column
per plant) with zero pool violation (validator problems 0, artificial 0)?
Per row: status, nodes, gap, first incumbent, int_violation, ratio to the
REFERENCE objective (a ratio, not a bound), limits and class."""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "packages", "brain-core"))
import coupled_comparison as cc  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import (ComparisonRefused,  # noqa: E402
                                             require_comparable)
from brain_core.rolling.branch_price import branch_and_price  # noqa: E402
from brain_core.rolling.coupled_dw import column_generation  # noqa: E402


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
        wv = require_comparable(mine, ref, "bp_run")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        return 2
    if ref.get("pools_hash") != h:
        json.dump({"seed": seed, "refused": "pools_hash differs"}, open(out, "w"))
        return 3
    facs = [p.factory for p in ps]
    wall = float(os.environ.get("BP_WALL_S", "600"))
    t0 = time.monotonic()
    dw = column_generation(facs, hs, cc.DAYS, cap, sup, lab,
                           max_iter=int(os.environ.get("CG_ITERS", "400")),
                           time_limit_s=30.0,
                           wall_s=float(os.environ.get("CG_WALL_S", "900")),
                           tol_rel=0.0, weights=cc.WEIGHTS)
    root_wall = round(time.monotonic() - t0, 1)
    r = branch_and_price(facs, hs, cc.DAYS, cap, sup, lab, weights=cc.WEIGHTS,
                         wall_s=wall, rel_gap=0.01, time_limit_s=30.0,
                         root_dw=dw)
    ref_obj = ref.get("objective", ref.get("incumbent"))
    ref_status = str(ref.get("status"))
    row = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "class": {"n": n, "supplier": cc.SUPPLIER_FACTOR,
                     "labor": cc.LABOR_FACTOR, "days": cc.DAYS,
                     "linking_m": os.environ.get("BRAIN_LINKING_M"),
                     "branching": "setup binary of the most fractional plant"},
           "limits": {"bp_wall_s": wall, "rel_gap": 0.01, "pricing_s": 30.0,
                      "root_cg_wall_s": os.environ.get("CG_WALL_S", "900")},
           "concurrency": os.environ.get("CONCURRENCY_NOTE"),
           "weights": mine["weights"], "weights_verdict": wv,
           "pools_hash": h, "pools_verdict": "pools_same",
           "reference": {"source": src, "objective": ref_obj,
                         "status": ref_status},
           "root": {"status": dw.status, "certified": dw.bound_certified,
                    "lp": dw.lower_bound, "wall_s": root_wall,
                    "columns": dw.columns_per_plant,
                    "frac_max_zbar": r.root_frac_max},
           "bp": {"status": r.status, "nodes": r.nodes, "gap": r.gap,
                  "ub": r.upper_bound, "lb": r.lower_bound,
                  "ratio_ub_to_reference": (r.upper_bound / ref_obj
                                            if r.upper_bound and ref_obj
                                            else None),
                  "ratio_lb_to_reference": (r.lower_bound / ref_obj
                                            if r.lower_bound and ref_obj
                                            else None),
                  "first_incumbent": r.first_incumbent,
                  "int_violation": r.int_violation,
                  "lam_frac_max_at_incumbent": r.lam_frac_max,
                  "uncertified_nodes": r.uncertified_nodes,
                  "columns_total": r.columns_total, "tree_wall_s": r.wall_s,
                  "problems": r.problems[:20]},
           "pool_violation_zero_found": r.upper_bound is not None,
           "node_log": r.node_log}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: row[k] for k in ("seed", "root", "bp",
                                          "pool_violation_zero_found")},
                     default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), sys.argv[2], sys.argv[3]))
