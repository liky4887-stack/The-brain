#!/usr/bin/env python3
"""Thin benchmark adapter: solve PSPLib RCPSP .sm instances with CP-SAT.
Settings per PROTOCOL.md section 6: num_workers=1, random_seed=42,
max_time_in_seconds=60. Emits one JSON per instance into results/.
Measurement only; isolated bench branch; never merged to main."""
import json, sys, time, os, re

LIMIT = 60.0
WORKERS = 1
SEED = 42

def parse_sm(path):
    lines = open(path).read().splitlines()
    txt = "\n".join(lines)
    n_jobs = int(re.search(r"jobs \(incl\. supersource/sink \)\s*:\s*(\d+)", txt).group(1))
    horizon = int(re.search(r"horizon\s*:\s*(\d+)", txt).group(1))
    n_renew = int(re.search(r"-\s*renewable\s*:\s*(\d+)", txt).group(1))
    def section(name, end_markers):
        i = txt.index(name)
        j = len(txt)
        for m in end_markers:
            k = txt.find(m, i + len(name))
            if k != -1:
                j = min(j, k)
        return txt[i + len(name):j]
    prec_raw = section("PRECEDENCE RELATIONS:", ["REQUESTS/DURATIONS:"])
    reqs_raw = section("REQUESTS/DURATIONS:", ["RESOURCEAVAILABILITIES:"])
    avail_raw = section("RESOURCEAVAILABILITIES:", ["*****"])
    succ = {}
    for ln in prec_raw.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("*") or ln.startswith("-") or "jobnr" in ln:
            continue
        p = ln.split()
        if len(p) >= 3 and p[0].isdigit():
            succ[int(p[0])] = [int(x) for x in p[3:3 + int(p[2])]]
    dur = {}
    dem = {}
    for ln in reqs_raw.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("*") or ln.startswith("-") or "jobnr" in ln:
            continue
        p = ln.split()
        if len(p) >= 3 + n_renew and p[0].isdigit():
            j = int(p[0])
            dur[j] = int(p[2])
            dem[j] = [int(x) for x in p[3:3 + n_renew]]
    caps = []
    for ln in avail_raw.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("*") or ln.startswith("-") or "R 1" in ln:
            continue
        p = ln.split()
        if len(p) >= n_renew and all(x.lstrip("-").isdigit() for x in p[:n_renew]):
            caps = [int(x) for x in p[:n_renew]]
            break
    return n_jobs, horizon, n_renew, succ, dur, dem, caps

def solve(path, inst_name):
    from ortools.sat.python import cp_model
    n_jobs, horizon, n_renew, succ, dur, dem, caps = parse_sm(path)
    m = cp_model.CpModel()
    start = {j: m.new_int_var(0, horizon, f"s{j}") for j in range(1, n_jobs + 1)}
    end = {j: m.new_int_var(0, horizon, f"e{j}") for j in range(1, n_jobs + 1)}
    iv = {}
    for j in range(1, n_jobs + 1):
        iv[j] = m.new_interval_var(start[j], dur[j], end[j], f"i{j}")
    for j, ss in succ.items():
        for k in ss:
            m.add(start[k] >= end[j])
    for r in range(n_renew):
        m.add_cumulative([iv[j] for j in range(1, n_jobs + 1)],
                         [dem[j][r] for j in range(1, n_jobs + 1)], caps[r])
    makespan = m.new_int_var(0, horizon, "makespan")
    m.add_max_equality(makespan, [end[j] for j in range(1, n_jobs + 1)])
    m.minimize(makespan)
    s = cp_model.CpSolver()
    s.parameters.num_workers = WORKERS
    s.parameters.random_seed = SEED
    s.parameters.max_time_in_seconds = LIMIT
    t0 = time.time()
    status = s.solve(m)
    wall = time.time() - t0
    name = {cp_model.OPTIMAL: "OPTIMAL", cp_model.FEASIBLE: "FEASIBLE",
            cp_model.INFEASIBLE: "INFEASIBLE", cp_model.UNKNOWN: "UNKNOWN"}.get(status, str(status))
    out = {"family": path.split("/j")[0].split("/")[-1], "instance": inst_name,
           "class": "public-benchmark", "status": name, "wall_s": round(wall, 3),
           "solver": f"ortools CP-SAT {cp_model.__version__ if hasattr(cp_model,'__version__') else '9.12.4544'}",
           "params": {"num_workers": WORKERS, "random_seed": SEED, "max_time_in_seconds": LIMIT},
           "n_jobs": n_jobs, "n_renewable": n_renew, "horizon": horizon,
           "objective": s.objective_value if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None,
           "best_bound": s.best_objective_bound,
           "starts": {str(j): s.value(start[j]) for j in range(1, n_jobs + 1)} if status in (cp_model.OPTIMAL, cp_model.FEASIBLE) else None}
    return out

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    insts = [(f"j30/j301_{i}.sm", f"j301_{i}", "rcpsp-j30") for i in range(1, 11)] + \
            [(f"j60/j601_{i}.sm", f"j601_{i}", "rcpsp-j60") for i in range(1, 6)]
    for rel, name, fam in insts:
        res = solve(os.path.join(args.data, rel), name)
        res["family"] = fam
        with open(os.path.join(args.out, f"{name}.json"), "w") as f:
            json.dump(res, f, indent=1)
        print(name, res["status"], res["objective"], round(res["best_bound"], 1), f"{res['wall_s']}s", flush=True)
