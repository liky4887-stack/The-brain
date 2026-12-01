#!/usr/bin/env python3
"""Thin benchmark adapter: solve OR-Library JSP instances with CP-SAT.
Settings per PROTOCOL.md section 6. Emits one JSON per instance."""
import json, time, os

LIMIT = 60.0
WORKERS = 1
SEED = 42
PINNED = ["ft06", "ft10", "la01", "la02", "la16", "orb01"]

def parse_jobshop1(path, names):
    txt = open(path).read()
    blocks = txt.split("+++")
    out = {}
    for b in blocks:
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        name = None
        for i, l in enumerate(lines):
            if l.startswith("instance "):
                name = l.split()[1]
                for j in range(i + 1, len(lines)):
                    p = lines[j].split()
                    if len(p) == 2 and all(x.isdigit() for x in p):
                        n, m = int(p[0]), int(p[1])
                        rows = []
                        for k in range(j + 1, j + 1 + n):
                            v = [int(x) for x in lines[k].split()]
                            rows.append([(v[t], v[t + 1]) for t in range(0, 2 * m, 2)])
                        out[name] = (n, m, rows)
                        break
                break
    return {k: out[k] for k in names if k in out}

def solve(name, n, m, rows):
    from ortools.sat.python import cp_model
    model = cp_model.CpModel()
    horizon = sum(d for job in rows for _, d in job)
    starts, ends, ivs = {}, {}, {}
    per_machine = {}
    for j in range(n):
        for o in range(m):
            mach, dur = rows[j][o]
            s = model.new_int_var(0, horizon, f"s{j}_{o}")
            e = model.new_int_var(0, horizon, f"e{j}_{o}")
            iv = model.new_interval_var(s, dur, e, f"i{j}_{o}")
            starts[(j, o)] = s
            ends[(j, o)] = e
            per_machine.setdefault(mach, []).append(iv)
            if o:
                model.add(s >= ends[(j, o - 1)])
    for mach, ivlist in per_machine.items():
        model.add_no_overlap(ivlist)
    makespan = model.new_int_var(0, horizon, "makespan")
    model.add_max_equality(makespan, [ends[(j, m - 1)] for j in range(n)])
    model.minimize(makespan)
    s = cp_model.CpSolver()
    s.parameters.num_workers = WORKERS
    s.parameters.random_seed = SEED
    s.parameters.max_time_in_seconds = LIMIT
    t0 = time.time()
    status = s.solve(model)
    wall = time.time() - t0
    from ortools.sat.python.cp_model import OPTIMAL, FEASIBLE, INFEASIBLE, UNKNOWN
    nm = {OPTIMAL: "OPTIMAL", FEASIBLE: "FEASIBLE", INFEASIBLE: "INFEASIBLE", UNKNOWN: "UNKNOWN"}.get(status, str(status))
    return {"family": "jsp-orlib", "instance": name, "class": "public-benchmark",
            "status": nm, "wall_s": round(wall, 3),
            "solver": "ortools CP-SAT 9.12.4544",
            "params": {"num_workers": WORKERS, "random_seed": SEED, "max_time_in_seconds": LIMIT},
            "n_jobs": n, "n_machines": m,
            "objective": s.objective_value if status in (OPTIMAL, FEASIBLE) else None,
            "best_bound": s.best_objective_bound,
            "starts": {f"{j},{o}": s.value(starts[(j, o)]) for j in range(n) for o in range(m)} if status in (OPTIMAL, FEASIBLE) else None}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    insts = parse_jobshop1(os.path.join(args.data, "jobshop1.txt"), PINNED)
    for name in PINNED:
        n, m, rows = insts[name]
        res = solve(name, n, m, rows)
        with open(os.path.join(args.out, f"{name}.json"), "w") as f:
            json.dump(res, f, indent=1)
        print(name, res["status"], res["objective"], round(res["best_bound"], 1), f"{res['wall_s']}s", flush=True)
