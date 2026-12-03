"""python benchmarks/kit_mixer.py DATA.xlsx MACHINE INSTANCE READING(H|D) OUT.json [gate]
KIT tablets set (Mendeley wt4s58xwj3 v5, CC BY 4.0), mixer/reactor single-machine mapping.
Protocol: benchmarks/KIT_PROTOCOL.md. LABEL: anonymised real-world-derived, setup-time origin unconfirmed,
unit of setup time/capacity in conflict (H=hours, D=days: SENSITIVITY). Raw rows are never written out; OUT.json holds aggregates."""
import json, os, platform, random, subprocess, sys, time
from datetime import timedelta
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
from brain_core.records.models import (Buffer, Calendar, Demand, Factory, Item, Location, Operation,  # noqa: E402
                                       OperationMaterial, OperationResource, Resource, SetupMatrix, SetupRule)
from brain_core.rolling.two_level import solve_rolling, linking_m_version, DEFAULT_WEIGHTS  # noqa: E402

SHA = "dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2"
UNIT = {"H": 60.0, "D": 1440.0}


def sha256(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def prep(path, mach, inst, U):
    x = pd.read_excel(path, sheet_name=None)
    pi = x["ProblemInstance"].query("probleminstanceid==@inst").iloc[0]
    start = pd.Timestamp(pi.planningstartdate)
    cap = x["Capacity"].query("probleminstanceid==@inst and machineid==@mach").iloc[0]
    periods = (pd.Timestamp(cap.validitydateto) - start).days // 7 + 1
    H = x["BOMHeader"].query("probleminstanceid==@inst")
    Hm = H[H.machineid == mach].set_index("materialid")
    I = x["BOMItem"].query("probleminstanceid==@inst")
    hdr_mat = H.set_index("bomheaderid").materialid.to_dict()
    parents = {}  # item material -> [(parent material, ratio)]
    for _, r in I.iterrows():
        parents.setdefault(r.materialid, []).append((hdr_mat[r.bomheaderid], float(r.ratio)))
    D = x["Demand"].query("probleminstanceid==@inst")
    ext = {}
    drop = {"before_start": 0, "after_horizon": 0, "zero": 0}
    for _, r in D.iterrows():
        dd = (pd.Timestamp(r.deliverydate) - start).days
        t = dd // 7 + 1 if dd >= 0 else 0
        if t < 1: drop["before_start"] += 1; continue
        if t > periods: drop["after_horizon"] += 1; continue
        if r.quantity == 0: drop["zero"] += 1; continue
        ext.setdefault(r.materialid, {}); ext[r.materialid][t] = ext[r.materialid].get(t, 0.0) + float(r.quantity)
    memo = {}
    def dem(m):
        if m in memo: return memo[m]
        out = dict(ext.get(m, {}))
        for par, ratio in parents.get(m, []):
            for t, q in dem(par).items():
                out[t] = out.get(t, 0.0) + ratio * q
        memo[m] = out; return out
    items = {m: dem(m) for m in Hm.index}
    nodem = sorted(m for m, d in items.items() if not d)
    items = {m: d for m, d in items.items() if d}
    S = x["SetupMatrix"].query("probleminstanceid==@inst and machineid==@mach")
    st = {(r.materialidfrom, r.materialidto): float(r.setuptime) for _, r in S.iterrows()}
    missing = [(a, b) for a in items for b in items if a != b and (a, b) not in st]
    pt = {m: float(Hm.loc[m, "productiontime"]) for m in items}
    req_min = sum(sum(d.values()) * pt[m] * U for m, d in items.items())
    cap_total_min = float(cap.capacity) * U
    info = dict(instance=inst, machine=mach, periods=periods, cap_units_total=float(cap.capacity),
                cap_min_per_period=float(cap.capacity) / periods * U, items=sorted(items), items_without_demand_dropped=nodem,
                missing_setup_pairs=missing, dropped_demand_rows=drop,
                demand_units=sum(sum(d.values()) for d in items.values()), required_min=round(req_min, 1),
                capacity_min_total=cap_total_min, load_ratio=round(req_min / cap_total_min, 3),
                pp_setup_rows=int(sum(1 for (a, b) in st if a == b and a in items)))
    return start, items, pt, st, info


def build(start, items, pt, st, info, mach, U):
    rules = [SetupRule(from_setup=a, to_setup=b, duration=timedelta(minutes=st[(a, b)] * U))
             for a in items for b in items if a != b]
    dm = [Demand(name=f"D-{m}-{t}", item=m, location="PLANT", due=start + timedelta(days=t), quantity=q)
          for m, d in items.items() for t, q in sorted(d.items())]
    fac = Factory(locations=[Location(name="PLANT", available_calendar="ALWAYS")], items=[Item(name=m, unit="PC") for m in items],
                  calendars=[Calendar(name="ALWAYS", default_value=1.0)], setup_matrices=[SetupMatrix(name="SM", rules=rules)],
                  resources=[Resource(name=mach, location="PLANT", setup_matrix="SM")],
                  operations=[Operation(name=f"MAKE-{m}", item=m, location="PLANT", duration_per=timedelta(minutes=pt[m] * U),
                                        materials=[OperationMaterial(item=m, quantity=1.0)],
                                        loads=[OperationResource(resource=mach, setup=m)]) for m in items],
                  buffers=[Buffer(item=m, location="PLANT", onhand=0.0) for m in items], demands=dm)
    p = fac.validate_references()
    if p: raise SystemExit(p)
    return fac


def check(items, pt, st, info, U, asg):
    """independent of the adapter: own netting from the prepared demand dict, own sequence/capacity accounting"""
    T = info["periods"]; cap = info["cap_min_per_period"]
    by = {}
    for a in asg: by.setdefault(a["day"] + 1, []).append(a)
    prod = {m: [0.0] * (T + 2) for m in items}
    used = prodmin = chg = idx = 0.0; over = []; seqs = {}; nl = 0
    def chg_of(s): return sum(st[(a, b)] * U for a, b in zip(s, s[1:]) if a != b)
    for t, L in by.items():
        L.sort(key=lambda a: a["seq_pos"]); s = [a["sku"] for a in L]; seqs[t] = s; nl += len(L)
        pm = sum(a["qty"] * pt[a["sku"]] * U for a in L)
        for a in L: prod[a["sku"]][t] += a["qty"]
        c = chg_of(s); used += pm + c; prodmin += pm; chg += c; idx += chg_of(sorted(s))
        if pm + c > cap + 1e-6: over.append((t, round(pm + c, 1)))
    rng = random.Random(0); rnd = []
    for _ in range(200):
        tot = 0.0
        for s in seqs.values():
            s2 = list(s); rng.shuffle(s2); tot += chg_of(s2)
        rnd.append(tot)
    short = 0.0; late_cells = 0; req = 0.0
    for m, d in items.items():
        cum = cp = 0.0
        for t in range(1, T + 1):
            cum += d.get(t, 0.0); cp += prod[m][t]
            if cp + 1e-6 < cum: late_cells += 1
        req += cum; short += max(0.0, cum - cp)
    return {"periods_with_lots": len(by), "n_lots": nl, "periods_over_capacity": len(over), "worst_over": over[:3],
            "used_min": round(used, 1), "production_min": round(prodmin, 1), "changeover_min_plan": round(chg, 1),
            "changeover_share_of_used": round(chg / used, 4) if used else None,
            "changeover_min_index_order": round(idx, 1), "changeover_min_random_mean_200": round(sum(rnd) / 200, 1),
            "required_units": round(req, 1), "final_shortfall_units": round(short, 1), "late_cells": late_cells}


def main(path, mach, inst, reading, out, gate=None):
    assert sha256(path) == SHA, "checksum mismatch"
    U = UNIT[reading]
    start, items, pt, st, info = prep(path, mach, inst, U)
    row = {"label": "anonymised real-world-derived (KIT), setup-time origin unconfirmed, unit conflict (H/D sensitivity)",
           "reading": reading, "data_sha256": SHA, "gate": info}
    if gate or info["missing_setup_pairs"]:
        json.dump(row, open(out, "w"), indent=1, default=str); print(json.dumps(info, default=str)[:1500]); return
    fac = build(start, items, pt, st, info, mach, U)
    t0 = time.perf_counter()
    res = solve_rolling(fac, start.to_pydatetime(), window_days=10, freeze_days=5, n_windows=10,
                        cap_min=info["cap_min_per_period"], bucket_time_s=30.0, seq_time_s=8.0)
    wall = time.perf_counter() - t0
    asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in res.assignments]
    chk = check(items, pt, st, info, U, asg) if res.days >= info["periods"] else None
    row.update({"git_head": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
                "linking_m": linking_m_version(), "python": platform.python_version(), "cpus": os.cpu_count(),
                "periods_covered": res.days, "wall_s": round(wall, 1),
                "window_status": [{"status": w.bucket.status if w.bucket else None, "gap": w.bucket.mip_gap if w.bucket else None,
                                   "seq": w.seq_status, "problems": w.problems[:3]} for w in res.windows],
                "engine_problems": list(res.problems)[:10], "kpis": res.kpis, "checker": chk})
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: row[k] for k in ("wall_s", "periods_covered", "engine_problems", "checker")}, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:7])
