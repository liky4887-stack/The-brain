"""One benchmark run in one process: python run_one.py CLASS SEED SYSTEM REP OUTDIR
Writes OUTDIR/<class>-<seed>-<system>-r<rep>.json (the row) and the lots.
The solver log goes to stdout, which the runner redirects to a .log file.
The judge (validator + replay) runs AFTER the budget clock stops."""
from __future__ import annotations
import json, resource, sys, time, subprocess
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "packages" / "brain-core"))
sys.path.insert(0, str(HERE))

BUDGET = {"S": 30.0, "M": 120.0, "L": 300.0}
SPECS = {
    "S": dict(n_lines=2, n_skus=12, days=6, active_fraction=0.9, utilization=0.5, n_raw_materials=4),
    "M": dict(n_lines=4, n_skus=30, days=7, active_fraction=0.9, utilization=0.65, n_raw_materials=8),
    "L": dict(n_lines=6, n_skus=60, days=7, active_fraction=0.9, utilization=0.8, n_raw_materials=12),
}
FAM = ("DAIRY", "BAKERY")
THREADS = 2


def git_sha(path) -> str:
    import os
    if os.environ.get("HARNESS_SHA"):
        return os.environ["HARNESS_SHA"]  # pinned by the runner: results commits move HEAD
    return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


def make_instance(cls, seed):
    from brain_core.synthetic import FnbParams, generate_fnb_factory
    return generate_fnb_factory(FnbParams(seed=seed, families=FAM, **SPECS[cls]))


def run_system(system, p, budget, t0):
    """Returns (assignments, info). t0 = budget clock start (model build counts)."""
    from brain_core.rolling.two_level import solve_window
    import models
    f, hs, days, cap = p.factory, p.params.horizon_start, p.params.days, p.day_capacity_minutes
    info: dict = {}
    if system in ("A", "A-w1"):
        kw = {"seq_num_workers": 1} if system == "A-w1" else {}
        plan = solve_window(f, hs, days, cap, bucket_time_s=0.8 * budget, seq_time_s=0.2 * budget, **kw)
        info.update(status=f"bucket={plan.bucket.status if plan.bucket else None}; seq={plan.seq_status}",
                    solver_gap=getattr(plan.bucket, "mip_gap", None), threads="product default (recorded as found)",
                    solve_kwargs=kw, time_split_s=[0.8 * budget, 0.2 * budget])
        return plan.assignments, info
    D = models.Data(f, hs, days, cap)
    if system in ("B1", "B1s"):
        B, meta = models.build_mip(D)
        import numpy as np
        A = B.matrix()
        build = time.monotonic() - t0
        left = max(1.0, budget - build)
        info["build_s"] = build; info["n_vars"] = len(B.lb); info["n_rows"] = len(B.rows)
        if system == "B1":
            import highspy
            h = highspy.Highs()
            h.setOptionValue("threads", THREADS); h.setOptionValue("random_seed", 1)
            h.setOptionValue("time_limit", float(left)); h.setOptionValue("output_flag", True)
            h.setOptionValue("log_to_console", True)
            lp = highspy.HighsLp()
            lp.num_col_ = len(B.lb); lp.num_row_ = len(B.rows)
            lp.col_cost_ = np.array(B.cost); lp.col_lower_ = np.array(B.lb); lp.col_upper_ = np.array(B.ub)
            lp.row_lower_ = np.array(B.rlb); lp.row_upper_ = np.array(B.rub)
            lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
            lp.a_matrix_.start_ = A.indptr; lp.a_matrix_.index_ = A.indices; lp.a_matrix_.value_ = A.data
            lp.integrality_ = [highspy.HighsVarType.kInteger if i else highspy.HighsVarType.kContinuous for i in B.integer]
            h.passModel(lp); h.run()
            ms = h.modelStatusToString(h.getModelStatus())
            info.update(status=ms, threads=THREADS, random_seed=1, time_limit_s=left,
                        solver_gap=h.getInfo().mip_gap, objective=h.getInfo().objective_function_value)
            sol = h.getSolution().col_value
            ok = h.getInfo().primal_solution_status == 2
            return (models.extract_mip(D, list(sol), meta) if ok else []), info
        from scipy.optimize import milp, LinearConstraint, Bounds
        r = milp(c=np.array(B.cost), integrality=np.array(B.integer, dtype=int), bounds=Bounds(B.lb, B.ub),
                 constraints=LinearConstraint(A, B.rlb, B.rub), options={"time_limit": float(left), "disp": True})
        info.update(status=f"scipy status={r.status}: {r.message}", threads="not settable through scipy.optimize.milp (HiGHS default)",
                    random_seed="not settable through scipy.optimize.milp", time_limit_s=left,
                    solver_gap=getattr(r, "mip_gap", None), objective=getattr(r, "fun", None))
        return (models.extract_mip(D, list(r.x), meta) if r.x is not None else []), info
    if system == "B2":
        from ortools.sat.python import cp_model
        m, meta = models.build_cpsat(D)
        build = time.monotonic() - t0
        left = max(1.0, budget - build)
        s = cp_model.CpSolver()
        s.parameters.max_time_in_seconds = float(left); s.parameters.num_workers = THREADS
        s.parameters.random_seed = 1; s.parameters.log_search_progress = True
        s.log_callback = print
        first = []
        class CB(cp_model.CpSolverSolutionCallback):
            def on_solution_callback(self):
                if not first:
                    first.append(time.monotonic() - t0)
        st = s.Solve(m, CB())
        info.update(build_s=build, status=s.StatusName(st), threads=THREADS, random_seed=1, time_limit_s=left,
                    time_to_first_solution_s=first[0] if first else None,
                    objective=s.ObjectiveValue() if st in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None,
                    solver_gap="see log (unverified)")
        ok = st in (cp_model.OPTIMAL, cp_model.FEASIBLE)
        return (models.extract_cpsat(D, s, meta) if ok else []), info
    raise SystemExit(f"unknown system {system}")


def main(cls, seed, system, rep, outdir):
    seed, rep = int(seed), int(rep)
    out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    name = f"{cls}-{seed}-{system}-r{rep}"
    env_now = json.loads(subprocess.run([sys.executable, str(HERE / "env_pins.py")], capture_output=True, text=True).stdout)
    env_pin = json.loads((HERE / "env.json").read_text())
    for k in ("highspy", "ortools", "scipy", "numpy", "python"):
        if env_now.get(k) != env_pin.get(k):
            raise SystemExit(f"ABORT env mismatch {k}: {env_now.get(k)} != {env_pin.get(k)}")
    import gen_instances
    p = make_instance(cls, seed)
    dig = gen_instances.digest(p)
    pinned = next(r for r in json.loads((HERE / "instances.json").read_text())["instances"] if r["class"] == cls and r["seed"] == seed)
    if dig != pinned["digest"]:
        raise SystemExit("ABORT instance digest mismatch")
    budget = BUDGET[cls]
    t0 = time.monotonic()
    row = dict(run=name, system=system, cls=cls, seed=seed, rep=rep, budget_s=budget, instance_digest=dig,
               harness_sha=git_sha(ROOT), env=env_now, machine="2 vCPU sandbox (env.json)", label="SYNTHETIC")
    try:
        lots, info = run_system(system, p, budget, t0)
        row["error"] = None
    except Exception as e:  # recorded, never hidden
        lots, info = [], {"status": "exception"}
        row["error"] = f"{type(e).__name__}: {e}"
    wall = time.monotonic() - t0
    row["wall_s"] = wall; row["peak_rss_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    row["over_budget"] = wall > budget + 1.0
    row.update(info)
    # judge (outside the clock)
    from brain_core.rolling.two_level import WindowPlan, validate_window_plan
    from brain_core.planlab.replay import replay_plan, crosscheck
    plan = WindowPlan(p.params.horizon_start, p.params.days, lots, None, "bench")
    row["has_plan"] = bool(lots)
    if lots:
        probs, k = validate_window_plan(p.factory, plan, p.day_capacity_minutes)
        rp = replay_plan(p.factory, plan, p.day_capacity_minutes)
        row.update(valid=not probs, validator_problems=probs[:20], n_problems=len(probs),
                   kpis={a: k[a] for a in ("proxy_cost", "setups", "changeover_minutes", "backlog_unit_days", "early_unit_days", "backlog_units_end")},
                   crosscheck=crosscheck(rp, k, probs))
    else:
        row.update(valid=False, validator_problems=["no plan returned"], kpis=None)
    (out / f"{name}.lots.json").write_text(json.dumps([asdict(a) for a in lots]))
    (out / f"{name}.json").write_text(json.dumps(row, indent=1, default=str))
    print("ROW", json.dumps({k: row.get(k) for k in ("run", "status", "valid", "wall_s")}, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:6])
