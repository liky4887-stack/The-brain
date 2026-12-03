"""python benchmarks/bsh_run.py DATASET_DIR SCOPE(4M|7M) PERIOD(Aug|Oct|Nov) OUT.json
BSH injection-moulding plant data (Zenodo 10.5281/zenodo.24548679, cc-by-4.0). Protocol: benchmarks/BSH_PROTOCOL.md
(committed before any run). LABEL: real plant records (BSH), changeover times plant-derived, measurement unconfirmed.
Raw data is read from DATASET_DIR and never written out; OUT.json holds aggregates only."""
import hashlib, json, math, os, platform, random, re, subprocess, sys, time
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
from brain_core.records.models import (Demand, Factory, Item, Location, Operation, OperationMaterial,  # noqa: E402
                                       OperationResource, Resource, SetupMatrix, SetupRule)
from brain_core.rolling.two_level import solve_window, linking_m_version  # noqa: E402

H0 = datetime(2000, 1, 3)
DAY = 86400


def ids(s):
    return re.findall(r"[A-Za-z]+\d+", s)


def load(root, scope, period):
    B = os.path.join(root, "Basic Info")
    txt = open(os.path.join(B, f"scope_{scope}.txt")).read()
    pr_txt, m_txt = txt.split("MACHINES:")
    prods = re.findall(r"Up\d+", pr_txt)
    mach = re.findall(r"M\d+", m_txt)
    P = pd.read_csv(os.path.join(B, "products_info.csv"), dtype=str).set_index("Product No.")
    S = pd.read_csv(os.path.join(B, "sub_parts_info.csv")).set_index("Component")
    T = pd.read_csv(os.path.join(B, "toolings_info.csv")).set_index("Tool")
    M = pd.read_csv(os.path.join(B, "machines_info.csv")).set_index("Machine")
    pl = period.lower()
    stock = pd.read_csv(os.path.join(root, "initial", f"initial_stock_{pl}.csv")).set_index("Product No.").Stock_qty
    win = pd.read_csv(os.path.join(root, "demands", "rolling_window_mapping_verified.csv"))
    wend = int(win[(win.period == period) & (win.reschedule_epoch_sec == 0)].window_end_sec.iloc[0])
    dem = pd.read_csv(os.path.join(root, "demands", period, "demands_0.csv"))
    ct = np.load(os.path.join(B, "changeover_time.npy"), allow_pickle=True)
    cid = [str(x) for x in ct[0, 1:]]
    chg = {(cid[j], cid[i]): float(ct[1 + i, 1 + j]) for i in range(len(cid)) for j in range(len(cid))}  # (from j, to i)
    mi = pd.read_csv(os.path.join(root, "initial", f"machine_initial_{pl}.csv")).set_index("Machine")
    return dict(prods=prods, mach=mach, P=P, S=S, T=T, M=M, stock=stock, wend=wend, dem=dem, chg=chg, mi=mi)


def mapping(d):
    """returns items (component -> dict), demands [(comp, day, qty)], report of dropped/assumed items"""
    P, S, T, M, mach = d["P"], d["S"], d["T"], d["M"], d["mach"]
    rep = {"products_missing_stock_assumed_0": [], "components_no_eligible_machine": [], "rows_after_window_dropped": 0,
           "two_cavity_in_scope": [p for p in d["prods"] if isinstance(P.loc[p, "two_cavity_mold"], str)]}
    comps = {}
    for p in d["prods"]:
        for c in ids(P.loc[p, "Sub Parts No."]):
            comps.setdefault(c, None)
    elig = {}
    for c in sorted(comps):
        tool = S.loc[c, "Tooling"]
        am = [m for m in ids(T.loc[tool, "Available_Machines"]) if m in mach and M.loc[m, "Material Type"] >= S.loc[c, "Material Type"]]
        if am:
            elig[c] = am
        else:
            rep["components_no_eligible_machine"].append(c)
    dem = d["dem"]
    inwin = dem[dem.req_time_sec <= d["wend"]]
    rep["rows_after_window_dropped"] = int((dem.req_time_sec > d["wend"]).sum())
    T_days = int(math.ceil(d["wend"] / DAY))
    need = {}
    for p in d["prods"]:
        if p not in d["stock"].index:
            rep["products_missing_stock_assumed_0"].append(p)
        s0 = float(d["stock"].get(p, 0.0))
        rows = inwin[inwin["Product No."] == p]
        inc = [0.0] * (T_days + 1)
        for _, r in rows.iterrows():
            day = max(1, int(math.ceil(r.req_time_sec / DAY)))
            inc[day] += float(r.Qty)
        cum = 0.0; prevreq = 0.0
        for day in range(1, T_days + 1):
            cum += inc[day]
            req = max(0.0, cum - s0)
            if req - prevreq > 1e-9:
                for c in ids(P.loc[p, "Sub Parts No."]):
                    if c in elig:
                        need[(c, day)] = need.get((c, day), 0.0) + (req - prevreq)
            prevreq = req
    return elig, need, T_days, rep


def build(d, elig, need):
    items = sorted(elig)
    rules = []
    for a in items:
        for b in items:
            v = d["chg"][(a, b)]
            if a != b:  # amendment 2: explicit zero changeovers are kept as zero-duration rules
                rules.append(SetupRule(from_setup=a, to_setup=b, duration=timedelta(minutes=v)))
    ops = [Operation(name=f"MAKE-{c}", item=c, location="P", duration_per=timedelta(minutes=float(d["S"].loc[c, "Cycletime"]) / 60.0),
                     materials=[OperationMaterial(item=c, quantity=1.0)],
                     loads=[OperationResource(resource=m, setup=c) for m in elig[c]]) for c in items]
    dm = [Demand(name=f"D-{c}-{day}", item=c, location="P", due=H0 + timedelta(days=day), quantity=q) for (c, day), q in sorted(need.items())]
    fac = Factory(locations=[Location(name="P")], items=[Item(name=c) for c in items],
                  setup_matrices=[SetupMatrix(name="CHG", rules=rules)],
                  resources=[Resource(name=m, location="P", setup_matrix="CHG") for m in d["mach"]], operations=ops, demands=dm)
    p = fac.validate_references()
    if p:
        raise SystemExit(p)
    return fac


def check(root, scope, period, lots, T_days, wend=None):
    """independent: re-reads raw files, own netting code. lots: (machine, day, comp, qty, seq_pos)"""
    d = load(root, scope, period)
    if wend:
        d["wend"] = wend  # amendment 3: checker must use the same window as the run
    P, S = d["P"], d["S"]
    dem = d["dem"]; dem = dem[dem.req_time_sec <= d["wend"]].copy()
    dem["day"] = np.maximum(1, np.ceil(dem.req_time_sec / DAY)).astype(int)
    req = {}  # component -> cumulative required by day
    for p, g in dem.groupby("Product No."):
        if p not in d["prods"]:
            continue
        s0 = float(d["stock"].get(p, 0.0))
        byday = g.groupby("day").Qty.sum().reindex(range(1, T_days + 1), fill_value=0).cumsum()
        r = (byday - s0).clip(lower=0).tolist()
        for c in ids(P.loc[p, "Sub Parts No."]):
            tl = S.loc[c, "Tooling"]
            if not [m for m in ids(d["T"].loc[tl, "Available_Machines"]) if m in d["mach"] and d["M"].loc[m, "Material Type"] >= S.loc[c, "Material Type"]]:
                continue  # protocol item 4: component without an eligible machine in scope is excluded
            a = req.setdefault(c, [0.0] * T_days)
            for i in range(T_days):
                a[i] += r[i]
    by = {}
    for k, day, c, q, s in lots:
        by.setdefault((k, day), []).append((s, c, q))
    prod = {}
    over = []; used = 0.0; seqs = {}
    for (k, day), L in by.items():
        L.sort(); seqs[(k, day)] = [c for _, c, _ in L]
        mins = 0.0; prev = None
        for _, c, q in L:
            mins += q * float(S.loc[c, "Cycletime"]) / 60.0
            prod.setdefault(c, [0.0] * T_days)[day] += q
            if prev is not None and prev != c:
                mins += d["chg"][(prev, c)]
            prev = c
        used += mins
        if mins > 1440.0 + 1e-6:
            over.append((k, day, round(mins, 1)))
    short = 0.0; req_total = 0.0; late_cells = 0
    for c, r in req.items():
        cp = 0.0
        pr = prod.get(c, [0.0] * T_days)
        for t in range(T_days):
            cp += pr[t]
            if cp + 1e-6 < r[t]:
                late_cells += 1
        req_total += r[-1]
        short += max(0.0, r[-1] - cp)

    def chg_of(o):
        return sum(d["chg"][(a, b)] for s in o.values() for a, b in zip(s, s[1:]) if a != b)
    plan_chg = chg_of(seqs); idx = chg_of({k: sorted(s) for k, s in seqs.items()})
    rng = random.Random(0); rnd = []
    for _ in range(200):
        o = {}
        for kk, s in seqs.items():
            s2 = list(s); rng.shuffle(s2); o[kk] = s2
        rnd.append(chg_of(o))
    return {"machine_day_cells": len(by), "cells_over_capacity": len(over), "worst_over": over[:3],
            "minutes_used_total": round(used, 1), "changeover_min_in_plan": round(plan_chg, 1),
            "changeover_min_component_index_order": round(idx, 1), "changeover_min_random_mean_200": round(sum(rnd) / 200, 1),
            "changeover_min_random_min_max": [round(min(rnd), 1), round(max(rnd), 1)],
            "required_units_total": round(req_total, 1), "final_shortfall_units": round(short, 1),
            "cum_late_cells": late_cells}


def pooled_ratio(d, elig, need):
    """MEASURED from raw mapping: required machine-minutes (no changeover) vs available machine-minutes in window"""
    req_min = sum(q * float(d["S"].loc[c, "Cycletime"]) / 60.0 for (c, day), q in need.items())
    avail = len(d["mach"]) * 1440.0 * math.ceil(d["wend"] / DAY)
    return req_min, avail


def main(root, scope, period, out, H=None):
    d = load(root, scope, period)
    if H:  # section 2 of the protocol: window length override in days (epoch-0 snapshot only)
        d["wend"] = int(H) * DAY
    elig, need, T_days, rep = mapping(d)
    req_min, avail = pooled_ratio(d, elig, need)
    fac = build(d, elig, need)
    t0 = time.perf_counter()
    plan = solve_window(fac, H0, T_days, 1440.0, bucket_time_s=30.0, seq_time_s=8.0)
    wall = time.perf_counter() - t0
    lots = [(a.line, a.day, a.sku, a.qty, a.seq_pos) for a in plan.assignments]
    chk = check(root, scope, period, lots, T_days, d["wend"])
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        sha = "?"
    row = {"label": "real plant records (BSH), changeover times plant-derived, measurement unconfirmed",
           "scope": scope, "period": period, "H_override": H, "window_end_s": d["wend"], "days": T_days, "git_head": sha,
           "linking_m": linking_m_version(), "python": platform.python_version(), "wall_s": round(wall, 1),
           "dataset_zip_md5": "7b61808dfba811506e20f152b302d545",
           "items": len(elig), "demand_lines": len(need), "mapping_report": rep,
           "machine_release_gt0": int((d["mi"].earliest_release_time > 0).sum()),
           "pooled_required_machine_min_no_changeover": round(req_min, 1), "available_machine_min": avail,
           "pooled_ratio": round(req_min / avail, 3),
           "bucket": {"status": plan.bucket.status if plan.bucket else None, "objective": plan.bucket.objective if plan.bucket else None,
                      "mip_gap": plan.bucket.mip_gap if plan.bucket else None},
           "engine_problems": list(plan.problems)[:8], "n_lots": len(lots), "checker": chk}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps(row, default=str)[:2500])


if __name__ == "__main__":
    main(*sys.argv[1:6])
