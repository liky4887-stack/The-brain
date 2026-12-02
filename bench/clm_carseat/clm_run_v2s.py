"""python benchmarks/clm_run.py INSTANCE.txt OUT.json
Car-seat metal parts CLSP instances (Zenodo 10.5281/zenodo.13912007, record
https://zenodo.org/records/13912007, licence cc-by-4.0 per the record metadata;
Colmenar, Laguna, Martin-Santamaria 2024). Origin of the instances (real vs
generated) is NOT stated in the files; the paper abstract calls the problem
real-world. PROTOCOL (fixed before the run, nothing tuned): engine defaults
(chg_allowance 0.15, weights default), solve_window, bucket_time_s=30,
seq_time_s=8, one dataset period = one engine day, cap_min = hours*60.
Baselines on CHANGEOVER ONLY, same lots per line-day: (a) part-index order,
(b) mean of 200 seeded random orders (seed 0). Independent checker reads the
raw file only."""
import json, os, platform, random, subprocess, sys, time
from datetime import datetime, timedelta
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clm_parse  # noqa: E402
from brain_core.records.models import (Demand, Factory, Item, Location, Operation, OperationMaterial,  # noqa: E402
                                       OperationResource, Resource, SetupMatrix, SetupRule)
from brain_core.rolling.two_level import solve_window, linking_m_version  # noqa: E402

H0 = datetime(2000, 1, 3)
DEVIATIONS = [
    "INFERENCE inventory position p[j,t] = stock minus cumulative demand WITHOUT production; required cumulative "
    "production by period t = max over s<=t of max(0,-p[j,s]); demand increments are due at end of period t "
    "(v2: due at engine time day t+1 = end of period t; v1 used day t and put period-1 demand at the window start); no initial stock is invented; period-1 demand cannot be separated from initial stock",
    "INFERENCE units: rate = parts per hour, changeover and capacity in hours (units are not stated in the file)",
    "INFERENCE rate: engine keeps one rate per part; a part runnable on several machines uses the SLOWEST listed rate",
    "machine priority (preferred machine) matrix is not used",
    "changeover is counted only between consecutive lots inside one machine-period; the engine charges no "
    "carry-over setup across periods and none before the first lot of a period",
    "one dataset period = one engine day bucket, capacity hours*60 minutes, constant 105 h per machine-period in all files read",
    "the engine objective weights and the 15% changeover allowance stay at defaults; dataset objective (total changeover time) is recomputed by the checker, not optimised directly",
]


def build(d):
    J, K, T = d["J"], d["K"], d["T"]
    parts = [f"P{j}" for j in range(J)]
    mach = [f"MC{k}" for k in range(K)]
    rules = [SetupRule(from_setup=parts[i], to_setup=parts[j], duration=timedelta(minutes=d["chg"][i][j] * 60.0))
             for i in range(J) for j in range(J) if i != j and d["chg"][i][j] > 0]
    ops = []
    for j in range(J):
        elig = [k for k in range(K) if d["rate"][j][k] > 0]
        rate = min(d["rate"][j][k] for k in elig)
        ops.append(Operation(name=f"MAKE-{parts[j]}", item=parts[j], location="P",
                             duration_per=timedelta(minutes=60.0 / rate),
                             materials=[OperationMaterial(item=parts[j], quantity=1.0)],
                             loads=[OperationResource(resource=mach[k], setup=parts[j]) for k in elig]))
    dem = []
    nreq = 0.0
    for j in range(J):
        prev = 0.0
        for t in range(T):
            req = max(prev, -d["pos"][j][t])
            req = max(req, 0.0)
            if req - prev > 1e-9:
                dem.append(Demand(name=f"D{j}-{t}", item=parts[j], location="P",
                                  due=H0 + timedelta(days=t + 1), quantity=req - prev))
            prev = req
        nreq += prev
    fac = Factory(locations=[Location(name="P")], items=[Item(name=p) for p in parts],
                  setup_matrices=[SetupMatrix(name="CHG", rules=rules)],
                  resources=[Resource(name=m, location="P", setup_matrix="CHG") for m in mach],
                  operations=ops, demands=dem)
    p = fac.validate_references()
    if p:
        raise SystemExit(p)
    return fac, nreq


def check(d, lots):
    """raw-file-only checker. lots: [(machine_idx, day, part_idx, qty, seq_pos)]"""
    J, K, T = d["J"], d["K"], d["T"]
    by = {}
    for k, day, j, q, s in lots:
        by.setdefault((k, day), []).append((s, j, q))
    prod = [[0.0] * T for _ in range(J)]
    over, used_h, chg_h, seqs = [], 0.0, 0.0, {}
    for (k, day), L in by.items():
        L.sort()
        seqs[(k, day)] = [j for _, j, _ in L]
        h = 0.0; prev = None
        for _, j, q in L:
            h += q / d["rate"][j][k]; prod[j][day] += q
            if prev is not None and prev != j:
                h += d["chg"][prev][j]; chg_h += d["chg"][prev][j]
            prev = j
        used_h += h
        if h > d["cap"][k][day] + 1e-6:
            over.append((k, day, round(h, 3), d["cap"][k][day]))
    short = 0.0; cells = 0; rq_total = 0.0
    for j in range(J):
        cp = 0.0; req = 0.0
        for t in range(T):
            cp += prod[j][t]; req = max(req, -d["pos"][j][t], 0.0)
            if cp + 1e-6 < req:
                short = max(short, 0.0) + (req - cp) if t == T - 1 else short
                cells += 1
        rq_total += req
    src_short = 0.0
    for j in range(J):
        cp = 0.0
        for t in range(T):
            cp += prod[j][t]; src_short += max(0.0, -d["pos"][j][t] - cp)
    final_short = sum(max(0.0, max([0.0] + [-d["pos"][j][t] for t in range(T)]) - sum(prod[j])) for j in range(J))
    def chg_of(order_by_cell):
        tot = 0.0
        for cell, seq in order_by_cell.items():
            for a, b in zip(seq, seq[1:]):
                if a != b:
                    tot += d["chg"][a][b]
        return tot
    plan_chg = chg_of(seqs)
    idx = chg_of({c: sorted(s) for c, s in seqs.items()})
    rng = random.Random(0); rnd = []
    for _ in range(200):
        o = {}
        for c, s in seqs.items():
            s2 = list(s); rng.shuffle(s2); o[c] = s2
        rnd.append(chg_of(o))
    return {"machine_period_cells": len(by), "cells_over_capacity": len(over), "worst_over": over[:3],
            "hours_used_total": round(used_h, 2), "changeover_hours_in_plan": round(plan_chg, 2),
            "changeover_hours_part_index_order": round(idx, 2),
            "changeover_hours_random_order_mean_200": round(sum(rnd) / 200, 2),
            "changeover_hours_random_order_min_max": [round(min(rnd), 2), round(max(rnd), 2)],
            "required_units_total": round(rq_total, 1), "final_shortfall_units": round(final_short, 1),
            "periods_with_cum_shortfall_cells": cells,
            "source_metric_total_shortage_sum_over_parts_periods": round(src_short, 1)}


def main(path, out):
    d = clm_parse.parse(path)
    fac, nreq = build(d)
    cap_min = d["cap"][0][0] * 60.0
    t0 = time.perf_counter()
    kw = {}
    if os.environ.get("CLM_CHG"):   # SENSITIVITY only (not the protocol): changeover allowance override
        kw["chg_allowance"] = float(os.environ["CLM_CHG"])
    plan = solve_window(fac, H0, d["T"], cap_min, bucket_time_s=float(os.environ.get('CLM_BUCKET','30')), seq_time_s=8.0, **kw)
    wall = time.perf_counter() - t0
    lots = [(int(a.line[2:]), a.day, int(a.sku[1:]), a.qty, a.seq_pos) for a in plan.assignments]
    chk = check(d, lots)
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        sha = "?"
    import hashlib
    row = {"bucket_time_s": float(os.environ.get("CLM_BUCKET","30")), "chg_allowance_override": os.environ.get("CLM_CHG"), "instance": os.path.basename(path), "sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(),
           "J_K_T": [d["J"], d["K"], d["T"]], "git_head": sha, "linking_m": linking_m_version(),
           "python": platform.python_version(), "wall_s": round(wall, 1),
           "bucket": {"status": plan.bucket.status if plan.bucket else None,
                      "objective": plan.bucket.objective if plan.bucket else None,
                      "mip_gap": plan.bucket.mip_gap if plan.bucket else None},
           "plan_status": plan.status if hasattr(plan, "status") else None,
           "engine_problems": list(plan.problems)[:8], "n_lots": len(lots), "checker": chk, "deviations": DEVIATIONS}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in row.items() if k != "deviations"}, default=str)[:1800])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
