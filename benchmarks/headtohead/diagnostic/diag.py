"""DIAGNOSTIC, not a benchmark row and not the product default. Read-only use of the product as a library
(solve_window, _daily_walk, _sku_data), same instances and same call as the harness. Output: diagnostic/diag.json"""
import sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
from brain_core.rolling import two_level as T
BUDGET = 30
import os
OUT = os.environ.get("DIAG_OUT", "diag.json")
CASES = [(106, 0.15), (107, 0.15), (109, 0.15), (103, 0.0), (104, 0.0), (106, 0.0), (107, 0.0), (109, 0.0)]  # last 3 for H4 context only
if os.environ.get("DIAG_H6"):
    CASES = [(106, 0.15), (107, 0.15), (109, 0.15), (103, 0.0), (104, 0.0)]  # H6 arm: run with BRAIN_LINKING_M=v2

def due_walk(p, lots):
    return T._daily_walk(p.factory, p.params.horizon_start, p.params.days, lots)

def bucket_formula(p, qty):
    """bucket model's own shortfall: cum production (all lines, days<=t) vs cum demand, lo = max(0, cumdem - cumprod)"""
    days = p.params.days; dem = {}
    for d in p.factory.demands:
        day = T.due_day(d.due, p.params.horizon_start)
        if 0 <= day < days: dem.setdefault(d.item, [0.0] * days)[day] += d.quantity
    prod = {}
    for (s, t, l), q in qty.items(): prod.setdefault(s, [0.0] * days)[t] += q
    lo = 0.0; late = {}
    for s in sorted(set(dem) | set(prod)):
        cd = cp = 0.0
        for t in range(days):
            cd += dem.get(s, [0.0] * days)[t]; cp += prod.get(s, [0.0] * days)[t]
            if cd - cp > 1e-9: lo += cd - cp; late.setdefault(s, []).append(t)
    return lo, late

def run(seed, margin, bucket_s, seq_s):
    p = run_one.make_instance("S", seed)
    assert gen_instances.digest(p) == next(r for r in json.loads((HERE / "instances.json").read_text())["instances"] if r["class"] == "S" and r["seed"] == seed)["digest"]
    plan = T.solve_window(p.factory, p.params.horizon_start, p.params.days, p.day_capacity_minutes,
                          chg_allowance=margin, bucket_time_s=bucket_s, seq_time_s=seq_s)
    return p, plan

out = []
for seed, margin in CASES:
    p, plan = run(seed, margin, 0.8 * BUDGET, 0.2 * BUDGET)
    days = p.params.days; cap = p.day_capacity_minutes
    jw = due_walk(p, plan.assignments)
    bq = plan.bucket.qty
    lo_b, late_b = bucket_formula(p, bq)
    # bucket quantities as lots, judged by the judge's walk (same demands, same formula)
    bl = [T.LotAssignment(line=l, day=t, sku=s, qty=q, seq_pos=0, chg_from_prev_min=0.0) for (s, t, l), q in bq.items()]
    jb = due_walk(p, bl)
    # H1: three lateness numbers
    h1 = dict(judge_on_final_lots=jw["backlog_unit_days"], judge_formula_on_bucket_qty=jb["backlog_unit_days"],
              bucket_formula_on_bucket_qty=lo_b, bucket_objective=plan.bucket.objective, bucket_status=plan.bucket.status)
    # H2: bucket vs final per (sku, day)
    fin = {}
    for a in plan.assignments: fin[(a.sku, a.day)] = fin.get((a.sku, a.day), 0.0) + a.qty
    bk = {}
    for (s, t, l), q in bq.items(): bk[(s, t)] = bk.get((s, t), 0.0) + q
    diffs = [(k, bk.get(k, 0.0), fin.get(k, 0.0)) for k in sorted(set(bk) | set(fin)) if abs(bk.get(k, 0.0) - fin.get(k, 0.0)) > 1e-6 * max(1.0, bk.get(k, 0.0))]
    h2 = dict(cells_bucket=len(bk), cells_final=len(fin), cells_differing=len(diffs), total_qty_bucket=sum(bk.values()), total_qty_final=sum(fin.values()),
              examples=[(k[0], k[1], round(b, 1), round(f, 1)) for k, b, f in diffs[:6]], seq_status=plan.seq_status, n_plan_problems=len(plan.problems))
    # H4: capacity slack on eligible line-days for each late (sku, day)
    sku = T._sku_data(p.factory); load = {}
    for a in plan.assignments:
        load[(a.line, a.day)] = load.get((a.line, a.day), 0.0) + a.qty / sku[a.sku][0] + a.chg_from_prev_min
    late_final = {}
    dem = {}
    for d in p.factory.demands:
        dd = T.due_day(d.due, p.params.horizon_start)
        if 0 <= dd < days: dem.setdefault(d.item, [0.0] * days)[dd] += d.quantity
    for s, dv in dem.items():
        stock = 0.0
        for t in range(days):
            stock += sum(a.qty for a in plan.assignments if a.sku == s and a.day == t) - dv[t]
            if stock < -1e-9: late_final.setdefault(s, []).append(t)
    h4 = []
    for s, ts in late_final.items():
        t0 = ts[0]
        lines = sku[s][1]
        slack_res = max(0.85 * cap - load.get((l, d), 0.0) for l in lines for d in range(t0 + 1))
        slack_full = max(cap - load.get((l, d), 0.0) for l in lines for d in range(t0 + 1))
        h4.append(dict(sku=s, first_late_day=t0, n_late_days=len(ts), eligible_lines=lines,
                       max_free_minutes_below_85pct=round(slack_res, 1), max_free_minutes_below_full=round(slack_full, 1)))
    # H3: 10x time limits, separate DIAGNOSTIC arm
    p3, plan3 = run(seed, margin, 10 * 0.8 * BUDGET, 10 * 0.2 * BUDGET)
    w3 = due_walk(p3, plan3.assignments)
    h3 = dict(backlog_default_limits=jw["backlog_unit_days"], backlog_10x_limits=w3["backlog_unit_days"], bucket_status_10x=plan3.bucket.status,
              bucket_obj_default=plan.bucket.objective, bucket_obj_10x=plan3.bucket.objective)
    out.append(dict(seed=seed, margin=margin, h1=h1, h2=h2, h3=h3, h4=h4, late_skus_final=late_final, late_skus_bucket=late_b))
    print(seed, margin, json.dumps(h1), flush=True)
Path(__file__).with_name(OUT).write_text(json.dumps(out, indent=1, default=str))
