"""Monolith only on one coupled-comparison instance, long limit.

python benchmarks/mono_only.py SEED_BASE LIMIT_S OUT.json
Class from env CMP_SUPPLIER_FACTOR / CMP_LABOR_FACTOR (default 0.75,
0.8), n from CMP_SIZE (default 2). Same instance builder, caps and MIP
as coupled_comparison.run; writes status, objective, gap, bound, wall,
threads, SHA, manifest. Measured only; no CG.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupled_comparison as cc  # noqa: E402
from brain_core.rolling.coupled import build_coupled_mip  # noqa: E402
from brain_core.solvers.highs_mip import solve_mip  # noqa: E402
from brain_core.guards.pool_identity import pools_hash  # noqa: E402

seed, limit, out = int(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
n = int(os.environ.get("CMP_SIZE", "2"))
ps, hs, cap = cc.build_cluster(n, seed_base=seed)
sup, lab, solo = cc.binding_caps(ps, hs, cap)
t0 = time.perf_counter()
mip, meta = build_coupled_mip([p.factory for p in ps], hs, cc.DAYS, cap,
                              sup, lab, weights=cc.WEIGHTS)
traj = None
if os.environ.get("MONO_TRAJECTORY"):
    # Capture the HiGHS progress table (fd-level, it is printed by C code)
    # next to OUT.json; parsed into the SAME row. Same solve, only disp on.
    from brain_core.solvers import highs_log
    logp = out + ".highs.log"
    fd = os.open(logp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC)
    sys.stdout.flush()
    saved = os.dup(1)
    os.dup2(fd, 1)
    try:
        r = solve_mip(mip, time_limit_s=limit, mip_rel_gap=0.0, disp=True)
    finally:
        os.dup2(saved, 1)
        os.close(fd)
    traj = highs_log.parse(open(logp).read())
    traj["highs_log_file"] = os.path.basename(logp)
    traj["at_s"] = {str(t): highs_log.at(traj["trajectory"], t)
                    for t in (60, 600, 1800, limit) if t <= limit}
    traj["note"] = ("from the HiGHS log as printed (values rounded by "
                    "HiGHS); None = no log line at or before that time")
else:
    r = solve_mip(mip, time_limit_s=limit, mip_rel_gap=0.0)
rec = {"status": str(r["status"]), "incumbent": r.get("objective"),
       "mip_gap": r.get("gap"), "nodes": r.get("node_count"),
       "int_violation": r.get("int_violation"),
       "wall_s": round(time.perf_counter() - t0, 1),
       "time_limit_s": limit, "has_incumbent": r["x"] is not None}
res = {"class": {"n": n, "seed_base": seed,
                 "supplier": cc.SUPPLIER_FACTOR, "labor": cc.LABOR_FACTOR,
                 "days": cc.DAYS},
       "sha": cc._sha(), "machine": os.uname().nodename,
       "uncoupled_objective_sum": solo,
       "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
       "weights": {"setup": cc.WEIGHTS.setup, "late": cc.WEIGHTS.late,
                  "early": cc.WEIGHTS.early, "energy": cc.WEIGHTS.energy},
       "pools_hash": pools_hash(sup, lab),
       # flat fields read by compare_cg_monolith.py
       "status": rec["status"], "objective": rec["incumbent"],
       "gap": rec["mip_gap"], "limit_s": limit, "wall_s": rec["wall_s"],
       "int_violation": rec["int_violation"], "nodes": rec["nodes"],
       "solves": {"monolith": rec}}
if traj is not None:
    res["trajectory"] = traj
    res["final_dual_bound"] = r.get("dual_bound")
json.dump(res, open(out, "w"), indent=1, default=str)
