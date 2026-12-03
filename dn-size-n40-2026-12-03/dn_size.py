"""python benchmarks/dn_size.py INSTANCE_DIR SCENARIO(A|B) LOAD OUT.json [gate]
SYNTHETIC BENCHMARK (DNWFFSP-SDST, Mendeley 8kkj2n43kg, CC BY 4.0, random setup times). Size test only.
NOT evidence on the 26.6% changeover claim. Reduction: stage 1, machine M1, all jobs, 1 unit each. Protocol: benchmarks/SYNTHETIC_SIZE_PROTOCOL.md"""
import json, math, os, platform, random, subprocess, sys, time
from datetime import datetime, timedelta
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
from brain_core.records.models import (Buffer, Calendar, Demand, Factory, Item, Location, Operation,  # noqa: E402
                                       OperationMaterial, OperationResource, Resource, SetupMatrix, SetupRule)
from brain_core.rolling.two_level import solve_rolling, linking_m_version  # noqa: E402
H0 = datetime(2000, 1, 3)


def load(d):
    P = pd.read_csv(os.path.join(d, "data", "P_stage1.csv"), sep=";", index_col=0)
    S = pd.read_csv(os.path.join(d, "data", "S_stage1.csv"), sep=";", index_col=0).values.astype(float)
    dm = pd.read_csv(os.path.join(d, "data", "d_minus_F1.csv"), sep=";").sort_values("job").d_minus.values.astype(float)
    p = P.loc["M1"].values.astype(float)
    return p, S, dm


def setup_idx(S, order): return sum(S[a, b] for a, b in zip(order, order[1:]))


def plan_params(p, S, dm, scen, load):
    n = len(p); tot = float(p.sum()); idx = setup_idx(S, list(range(n)))
    if scen == "A":
        H = 10; cap = tot / (H * load); due = [H] * n
    else:  # B: due = d_minus (assumed minutes, HYPOTHESIS); day capacity c with load = tot/(c*H), H = ceil(max d / c)
        best = None
        for c in np.arange(5.0, 3000.0, 0.5):
            H = math.ceil(dm.max() / c); l = tot / (c * H)
            if best is None or abs(l - load) < best[0]: best = (abs(l - load), c, H)
        _, cap, H = best; due = [max(1, math.ceil(x / cap)) for x in dm]
    return dict(n=n, H=int(H), cap=float(cap), due=[int(x) for x in due], proc_min=tot, idx_setup_min=float(idx),
                load_ratio=round(tot / (cap * H), 3), load_ratio_incl_index_setup=round((tot + idx) / (cap * H), 3))


def build(p, S, g):
    n = g["n"]; names = [f"job_{i+1}" for i in range(n)]
    rules = [SetupRule(from_setup=names[a], to_setup=names[b], duration=timedelta(minutes=float(S[a, b]))) for a in range(n) for b in range(n) if a != b]
    ops = [Operation(name=f"MAKE-{names[i]}", item=names[i], location="P", duration_per=timedelta(minutes=float(p[i])),
                     materials=[OperationMaterial(item=names[i], quantity=1.0)], loads=[OperationResource(resource="M1", setup=names[i])]) for i in range(n)]
    dm = [Demand(name=f"D-{names[i]}", item=names[i], location="P", due=H0 + timedelta(days=g["due"][i]), quantity=1.0) for i in range(n)]
    fac = Factory(locations=[Location(name="P", available_calendar="ALWAYS")], items=[Item(name=x, unit="PC") for x in names],
                  calendars=[Calendar(name="ALWAYS", default_value=1.0)], setup_matrices=[SetupMatrix(name="SM", rules=rules)],
                  resources=[Resource(name="M1", location="P", setup_matrix="SM")], operations=ops,
                  buffers=[Buffer(item=x, location="P", onhand=0.0) for x in names], demands=dm)
    pr = fac.validate_references()
    if pr: raise SystemExit(pr)
    return fac


def check(p, S, g, asg):
    n = g["n"]; cap = g["cap"]; by = {}
    for a in asg: by.setdefault(a["day"] + 1, []).append(a)
    used = chg = idx = 0.0; over = []; seqs = {}; done = {}
    for t, L in by.items():
        L.sort(key=lambda a: a["seq_pos"]); s = [int(a["sku"].split("_")[1]) - 1 for a in L]; seqs[t] = s
        pm = sum(a["qty"] * p[int(a["sku"].split("_")[1]) - 1] for a in L)
        c = setup_idx(S, s); i2 = setup_idx(S, sorted(s))
        used += pm + c; chg += c; idx += i2
        if pm + c > cap + 1e-6: over.append((t, round(pm + c, 1)))
        for a in L: done[a["sku"]] = done.get(a["sku"], 0.0) + a["qty"]; 
    first = {}
    for t, s in seqs.items():
        for j in s: first.setdefault(j, t)
    late = sum(1 for i in range(n) if first.get(i, 10**9) > g["due"][i]); unmade = sum(1 for i in range(n) if done.get(f"job_{i+1}", 0) < 1 - 1e-9)
    rng = random.Random(0); rs = []
    for _ in range(200):
        tot = 0.0
        for s in seqs.values():
            s2 = list(s); rng.shuffle(s2); tot += setup_idx(S, s2)
        rs.append(tot)
    return {"jobs_scheduled": len(first), "jobs_not_made": unmade, "jobs_late": late, "periods_with_jobs": len(by), "periods_over_capacity": len(over), "worst_over": over[:3],
            "used_min": round(used, 1), "changeover_min_plan": round(chg, 1), "changeover_share_of_used": round(chg / used, 4) if used else None,
            "changeover_min_index_order": round(idx, 1), "changeover_min_random_mean_200": round(sum(rs) / 200, 1)}


def main(d, scen, load, out, gate=None):
    load = float(load); p, S, dm = load_(d) if False else load_ins(d)
    g = plan_params(p, S, dm, scen, load)
    row = {"label": "SYNTHETIC BENCHMARK (DNWFFSP-SDST, CC BY 4.0). Not real plant data. Not evidence on the 26.6% claim.", "scenario": scen, "target_load": load, "gate": g}
    if gate or g["load_ratio_incl_index_setup"] > 1.0: row["note"] = "gate: " + ("gate only" if gate else "load incl index-order setup > 1, shown only")
    if gate: json.dump(row, open(out, "w"), indent=1); print(json.dumps(g)); return
    fac = build(p, S, g); t0 = time.perf_counter()
    res = solve_rolling(fac, H0, window_days=g["H"], freeze_days=g["H"], n_windows=1, cap_min=g["cap"], bucket_time_s=30.0, seq_time_s=8.0)
    wall = time.perf_counter() - t0
    asg = [{"day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in res.assignments]
    row.update({"git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), "linking_m": linking_m_version(),
                "python": platform.python_version(), "wall_s": round(wall, 1), "days_covered": res.days,
                "window_status": [{"status": w.bucket.status if w.bucket else None, "gap": w.bucket.mip_gap if w.bucket else None, "seq": w.seq_status, "problems": w.problems[:3]} for w in res.windows],
                "engine_problems": list(res.problems)[:8], "kpis": res.kpis, "checker": check(p, S, g, asg)})
    json.dump(row, open(out, "w"), indent=1, default=str); print(json.dumps({k: row[k] for k in ("wall_s", "engine_problems", "checker")}, default=str))


def load_ins(d): return load(d)


if __name__ == "__main__":
    main(*sys.argv[1:6])
