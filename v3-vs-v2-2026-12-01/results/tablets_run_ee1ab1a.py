"""Run the Brain on one tablets instance (Mendeley wt4s58xwj3 v5).

python benchmarks/tablets_run.py DATA.xlsx INSTANCE OUT.json WINDOWS BUCKET_S SEQ_S
LABELLED REAL-DERIVED TEST (anonymised). Records SHA, machine, class,
limits, checksum, every window status; runs the Brain's own validator
and a SECOND checker that reads the raw sheets (no adapter code)."""
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packages", "brain-core"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tablets_adapter as ta  # noqa: E402
from brain_core.rolling.two_level import linking_m_version, solve_rolling, DEFAULT_WEIGHTS  # noqa: E402

WINDOW, FREEZE = 10, 5
# changeover allowance (share of a bucket reserved for changeovers). Env
# TABLETS_CHG; 0.3 = run1 as run (copied from the synthetic bench, NOT
# derived from this data); 0.15 = the Brain default (declared before run2).
CHG = float(os.environ.get("TABLETS_CHG", "0.3"))


def raw_check(tables, inst, assignments, periods):
    """Independent: raw rows only. Capacity incl. sequence setups, demand
    coverage/backlog, dataset cost recomputation, FIFO stock age."""
    start = [r for r in tables["ProblemInstance"] if r["probleminstanceid"] == inst][0]["planningstartdate"]
    cap = [r for r in tables["Capacity"] if r["probleminstanceid"] == inst][0]
    capd = cap["capacity"] / periods
    pt = {r["materialid"]: r["productiontime"] for r in tables["BOMHeader"]
          if r["probleminstanceid"] == inst}
    st = {(r["materialidfrom"], r["materialidto"]): (r["setuptime"], r["setupcost"])
          for r in tables["SetupMatrix"] if r["probleminstanceid"] == inst}
    cost = {r["materialid"]: r for r in tables["MaterialCost"] if r["probleminstanceid"] == inst}
    shelf = {r["materialid"]: (r["shelflifetype"], r["shelflifefix"]) for r in tables["BOMHeader"]
             if r["probleminstanceid"] == inst}
    dem = {m: [0.0] * (periods + 1) for m in pt}
    for r in tables["Demand"]:
        if r["probleminstanceid"] != inst or not r["quantity"]:
            continue
        dd = (r["deliverydate"] - start).days
        t = dd // 7 + 1 if dd >= 0 else 0
        if 1 <= t <= periods:
            dem[r["materialid"]][t] += r["quantity"]
    byp = {}
    for a in assignments:
        byp.setdefault(a["day"] + 1, []).append(a)
    problems, setup_days, setup_cost, prod_days = [], 0.0, 0.0, 0.0
    prod = {m: [0.0] * (periods + 1) for m in pt}
    for t, lots in byp.items():
        lots.sort(key=lambda a: a["seq_pos"])
        used, prev = 0.0, None
        for a in lots:
            used += a["qty"] * pt[a["sku"]]
            prod_days += a["qty"] * pt[a["sku"]]
            prod[a["sku"]][t] += a["qty"]
            if prev is not None and prev != a["sku"]:
                d, c = st[(prev, a["sku"])]
                used += d
                setup_days += d
                setup_cost += c
            prev = a["sku"]
        if used > capd + 1e-6:
            problems.append(f"period {t}: {used:.4f} d > {capd:.4f} d")
    inv_cost = bo_cost = 0.0
    bo_units_end = 0.0
    max_age = {}
    for m in pt:
        inv = 0.0
        fifo = []  # (period, qty)
        for t in range(1, periods + 1):
            inv += prod[m][t] - dem[m][t]
            fifo.append([t, prod[m][t]])
            need = dem[m][t]
            while need > 1e-9 and fifo and any(q > 1e-9 for _, q in fifo):
                for f in fifo:
                    if f[1] > 1e-9:
                        take = min(f[1], need)
                        f[1] -= take
                        need -= take
                        max_age[m] = max(max_age.get(m, 0), (t - f[0]) * 7)
                        if need <= 1e-9:
                            break
            if inv >= 0:
                inv_cost += inv * cost[m]["inventoryholding"]
            else:
                bo_cost += -inv * cost[m]["backorder"]
        bo_units_end += max(0.0, -inv)
    return {"problems": problems, "prod_days": prod_days, "setup_days": setup_days,
            "dataset_cost_recomputed": {"setup": setup_cost, "holding": inv_cost,
                                        "backorder": bo_cost},
            "backlog_units_end": bo_units_end,
            "fifo_max_age_days": max_age,
            "shelflife_fields": {m: list(v) for m, v in shelf.items()},
            "demand_units": {m: sum(v) for m, v in dem.items()},
            "produced_units": {m: sum(v) for m, v in prod.items()}}


def main(path, inst, out, nwin, bucket_s, seq_s):
    sha_file = ta.sha256_file(path)
    if sha_file != ta.DATA_SHA256:
        raise SystemExit(f"checksum mismatch {sha_file}")
    tables = ta.load_tables(path)
    fac, info = ta.build(tables, inst)
    t0 = time.perf_counter()
    res = solve_rolling(fac, info["horizon_start"], window_days=WINDOW,
                        freeze_days=FREEZE, n_windows=nwin,
                        cap_min=info["cap_min_per_period"], chg_allowance=CHG,
                        bucket_time_s=bucket_s, seq_time_s=seq_s)
    wall = time.perf_counter() - t0
    asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty,
            "seq_pos": a.seq_pos} for a in res.assignments]
    covered = res.days
    raw = raw_check(tables, inst, asg, covered) if nwin * FREEZE >= 1 else {}
    wins = [{"status": w.bucket.status if w.bucket else None,
             "mip_gap": w.bucket.mip_gap if w.bucket else None,
             "objective": w.bucket.objective if w.bucket else None,
             "seq_status": w.seq_status, "problems": w.problems[:5]} for w in res.windows]
    row = {"dataset": "mendeley wt4s58xwj3 v5 CC BY 4.0 (anonymised real-derived)",
           "data_sha256": sha_file, "instance": inst,
           "sha": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "utc": datetime.now(timezone.utc).isoformat(),
           "machine": platform.node(), "cpus": os.cpu_count(), "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "linking_m": linking_m_version(),
           "weights": {"setup": DEFAULT_WEIGHTS.setup, "late": DEFAULT_WEIGHTS.late, "early": DEFAULT_WEIGHTS.early},
           "class": {"window": WINDOW, "freeze": FREEZE, "windows": nwin, "periods_covered": covered,
                     "chg_allowance": CHG, "bucket_limit_s": bucket_s, "seq_limit_s": seq_s},
           "versions": {"python": platform.python_version()},
           "info": {k: (str(v) if k == "horizon_start" else v) for k, v in info.items()},
           "deviations": ta.DEVIATIONS, "wall_s": round(wall, 1),
           "window_status": wins, "brain_validator_problems": list(res.problems)[:20],
           "brain_kpis": res.kpis, "raw_check": raw}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: row[k] for k in ("instance", "sha", "wall_s", "window_status", "brain_validator_problems")}, default=str))
    print("RAWCHECK", json.dumps(raw, default=str))
    print("KPIS", json.dumps(res.kpis, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6])))
