"""G5 diagnostic: which supplier material carries the CG-vs-monolith gap?

python benchmarks/cg_h2_material.py SEED OUT.json MR_DIR   (env CMP_ONLY_MATERIAL=RAW-0x[,RAW-0y...]: the materials that bind)
Only the named material's supplier rows keep the base cap (factor 0.9); every other
material row and every labor row is relaxed to 1e6 x its loose cap (present, never binding). Same class,
weights, limits as the H2 ladder (docs/WEIGHTS-AUDIT.md). The pools differ from the
reference class on purpose; pools_hash is recorded, a mismatch is not a refusal.
Original ladder docstring follows.

Pool tightness comes from the env CMP_SUPPLIER_FACTOR / CMP_LABOR_FACTOR
(coupled_comparison reads them). A factor of 1e6 leaves the rows in place
but never binding. Per run (one pool configuration, one seed):
  - weights guard against the reference row of the seed (weights only: the
    pool configuration differs from the reference class on purpose, its
    pools_hash is recorded and compared, a mismatch is NOT a refusal here);
  - the uncoupled sum U (plants priced alone, pools ignored);
  - CG converged LP D (unseeded repo default), status, certified, iterations;
  - number of pool rows with a positive dual / zero slack in the final master;
  - monolith LP relaxation, monolith integer (limit MONO_LIMIT_S, gap 0):
    status, objective, bound, gap;
  - the integer master over the generated CG columns (plain): status, value;
  - the elastic LP/IP pool violation over those columns.
Nothing here names a cause; the table of D, M, U across configurations is
the measurement."""
import dataclasses
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from cg_integer_master import find_ref  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402
from brain_core.guards.weights_guard import (ComparisonRefused,  # noqa: E402
                                             require_comparable)
from brain_core.rolling.coupled import build_coupled_mip  # noqa: E402
from brain_core.rolling import coupled_dw as cdw  # noqa: E402
from brain_core.rolling.coupled_dw import column_generation  # noqa: E402
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402


def main(seed, out, mr_dir):
    n = int(os.environ.get("CMP_SIZE", "2"))
    src, ref = find_ref(mr_dir, seed)
    mine = {"weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                        "early": cc.WEIGHTS.early,
                        "energy": cc.WEIGHTS.energy}}
    if ref is None:
        json.dump({"seed": seed, "refused": "no reference row"}, open(out, "w"))
        return 4
    try:
        wv = require_comparable(mine, ref, "cg_h2_material")
    except ComparisonRefused as e:
        json.dump({"seed": seed, "refused": str(e)}, open(out, "w"))
        return 2
    ps, hs, cap = cc.build_cluster(n, seed_base=seed)
    sup, lab, solo = cc.binding_caps(ps, hs, cap)
    only = os.environ["CMP_ONLY_MATERIAL"]
    bind = set(only.split(","))   # comma list of materials that keep the 0.9 cap
    sup = {k: (v if k[0] in bind else v * 1e6 / 0.9) for k, v in sup.items()}
    # CMP_LABOR_BIND=1 (diagnostic, default off): labor rows keep their 0.9 cap
    # instead of being relaxed. Without it every labor row is relaxed (as before).
    if os.environ.get("CMP_LABOR_BIND") != "1":
        lab = {k: v * 1e6 / 0.9 for k, v in lab.items()}
    h = pools_hash(sup, lab)
    facs = [p.factory for p in ps]
    res = {"seed": seed, "sha": cc._sha(), "machine": os.uname().nodename,
           "class": {"n": n, "seed_base": seed, "only_material": only,
                     "labor_bind": os.environ.get("CMP_LABOR_BIND") == "1",
                     "supplier": cc.SUPPLIER_FACTOR, "labor": cc.LABOR_FACTOR,
                     "days": cc.DAYS},
           "weights": mine["weights"], "weights_verdict": wv,
           "pools_hash": h, "reference_pools_hash": ref.get("pools_hash"),
           "pools_same_as_reference": ref.get("pools_hash") == h,
           "uncoupled_sum_U": solo, "n_pool_rows": None}
    json.dump(res, open(out, "w"), indent=1, default=str)
    kw = dict(supplier_cap=sup, labor_cap=lab,
              max_iter=int(os.environ.get("CG_ITERS", "400")),
              time_limit_s=30.0,
              wall_s=float(os.environ.get("CG_WALL_S", "900")),
              tol_rel=0.0, weights=cc.WEIGHTS)
    dw = column_generation(facs, hs, cc.DAYS, cap, seed_qtys=None, **kw)
    pools, caps = dw._pools, dw._caps
    res["n_pool_rows"] = len(pools)
    res["cg"] = {"status": dw.status, "certified": dw.bound_certified,
                 "iterations": dw.iterations,
                 "D": dw.master_series[-1] if dw.master_series else None,
                 "columns": [len(c) for c in dw._colsets]}
    mst = cdw._solve_master(dw._colsets, pools, caps)
    u = mst[1]
    res["cg"]["rows_with_positive_dual"] = (
        int(sum(1 for x in u if abs(x) > 1e-9)) if u is not None else None)
    res["cg"]["artificial_final"] = mst[3]
    json.dump(res, open(out, "w"), indent=1, default=str)
    mip, meta = build_coupled_mip(facs, hs, cc.DAYS, cap, sup, lab,
                                  weights=cc.WEIGHTS)
    lim = float(os.environ.get("MONO_LIMIT_S", "600"))
    relaxed = dataclasses.replace(mip, integrality=mip.integrality * 0)
    lp = solve_mip(relaxed, time_limit_s=lim)
    res["monolith_lp_relaxation"] = {"status": str(lp["status"]),
                                     "objective": lp.get("objective")}
    r = solve_mip(mip, time_limit_s=lim, mip_rel_gap=0.0)
    res["monolith"] = {"status": str(r["status"]), "objective": r["objective"],
                       "bound": r.get("dual_bound"), "gap": r.get("gap"),
                       "nodes": r.get("nodes"), "limit_s": lim}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: res[k] for k in ("class", "uncoupled_sum_U", "cg",
          "monolith_lp_relaxation", "monolith")}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), sys.argv[2], sys.argv[3]))
