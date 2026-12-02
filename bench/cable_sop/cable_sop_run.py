"""python benchmarks/cable_sop_run.py DATA.xlsx OUT.json TIME_LIMIT_S
S&OP-level, no changeover, real cable manufacturer, CC BY 4.0, Pereira 2020
(Mendeley kg63y3j7pd v1). Bucket level (stage 1) only, link_bom on."""

import json, os, pickle, platform, subprocess, sys, time

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"
    ),
)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cable_sop_adapter as ca  # noqa: E402
import cable_sop_check as cc  # noqa: E402
from datetime import timedelta  # noqa: E402
from collections import defaultdict  # noqa: E402
from brain_core.rolling import solve_buckets  # noqa: E402
from brain_core.rolling.two_level import due_day  # noqa: E402
from brain_core.rolling.two_level import linking_m_version  # noqa: E402


WIN, FRZ = (
    35,
    14,
)  # declared before the run, not tuned (HYPOTHESIS: sized to fit 2 GB RAM)


def rolling_buckets(fac, info, tl):
    """Bucket-level rolling horizon (own driver: the engine's solve_rolling
    does not pass link_bom and does not net intermediates). Netting per
    item over the frozen days: stock + production - sales - consumption by
    parents' production; shortfall of SOLD items rides as due-day-0 backlog."""
    H0, total = info["horizon_start"], info["days"]
    recipes = defaultdict(list)  # parent item -> [(child item, ratio)]
    for op in fac.operations:
        prod = [m.item for m in op.materials if m.quantity > 0]
        for m in op.materials:
            if m.quantity < 0:
                recipes[prod[0]].append((m.item, -m.quantity))
    sold = {d.item for d in fac.demands}
    inv = {b.item: b.onhand for b in fac.buffers}
    back = {}
    qty_all, wins = {}, []
    start = 0
    t_budget = time.perf_counter() + float(os.environ.get("CABLE_CALL_BUDGET_S", "1e9"))
    ck = os.environ.get("CABLE_CKPT")
    if ck and os.path.exists(ck):
        inv, back, qty_all, wins, start = pickle.load(open(ck, "rb"))
    while start < total:
        if time.perf_counter() + tl > t_budget:
            return None  # resume in the next call
        wall0 = time.perf_counter()
        days = min(WIN, total - start)
        res = solve_buckets(
            fac,
            H0 + timedelta(days=start),
            days,
            info["cap_min"],
            0.0,
            tl,
            inv0=dict(inv),
            extra_due_day0=dict(back),
            link_bom=True,
            cap_min_by_line=info["cap_min_by_line"],
        )
        wins.append(
            {
                "start": start,
                "days": days,
                "status": res.status,
                "objective": res.objective,
                "mip_gap": res.mip_gap,
                "n_binaries": res.n_binaries,
                "n_vars": res.n_vars,
                "n_rows": res.n_rows,
                "skipped_future_demands": res.skipped_future_demands,
            }
        )
        if res.objective is None and res.status != "no-demand":
            break
        keep = {k: q for k, q in res.qty.items() if k[1] < FRZ or start + days >= total}
        for (s_, t, l), q in keep.items():
            qty_all[(s_, start + t, l)] = q
        lim = FRZ if start + days < total else days
        prod_f = defaultdict(float)
        for (s_, t, l), q in keep.items():
            prod_f[s_] += q
        dem_f = defaultdict(float)
        for d in fac.demands:
            dd = due_day(d.due, H0)
            if start <= dd < start + lim:
                dem_f[d.item] += d.quantity
        cons_f = defaultdict(float)
        for par, kids in recipes.items():
            for ch, r in kids:
                cons_f[ch] += r * prod_f.get(par, 0.0)
        for it in set(inv) | set(back) | set(prod_f) | set(dem_f) | set(cons_f):
            net = (
                inv.get(it, 0.0)
                + prod_f.get(it, 0.0)
                - dem_f.get(it, 0.0)
                - back.get(it, 0.0)
                - cons_f.get(it, 0.0)
            )
            inv[it] = max(0.0, net)
            back[it] = max(0.0, -net) if it in sold else 0.0
        start += lim
        wins[-1]["wall_s"] = round(time.perf_counter() - wall0, 1)
        if ck:
            pickle.dump((inv, back, qty_all, wins, start), open(ck, "wb"))
    return qty_all, wins, dict(back)


def main(path, out, tl):
    sha = ca.sha256_file(path)
    if sha != ca.XLSX_SHA256:
        raise SystemExit("checksum mismatch " + sha)
    T = ca.load(path)
    fac, info = ca.build(T)
    t0 = time.perf_counter()
    r = rolling_buckets(fac, info, tl)
    if r is None:
        print("PARTIAL: resume")
        return
    qty, wins, back = r
    wall = sum(w.get("wall_s", 0) for w in wins)
    asg = [(s, d, l, q) for (s, d, l), q in qty.items()]
    chk = cc.check(path, asg, info["days"]) if qty else {"problems": ["no solution"]}
    try:
        sha_git = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip()
    except Exception:
        sha_git = "?"
    row = {
        "variant": ca.VARIANT,
        "label": "S&OP-level, no changeover, real cable manufacturer, CC BY 4.0, Pereira 2020",
        "source": "https://data.mendeley.com/datasets/kg63y3j7pd/1",
        "doi": "10.17632/kg63y3j7pd.1",
        "xlsx_sha256": sha,
        "git_head": sha_git,
        "linking_m": linking_m_version(),
        "python": platform.python_version(),
        "machine": platform.platform(),
        "time_limit_s": tl,
        "wall_s": round(wall, 1),
        "window_days": WIN,
        "freeze_days": FRZ,
        "windows": wins,
        "backlog_units_carried_at_end": sum(back.values()),
        "lots_nonzero": len(qty),
        "info": {
            k: v
            for k, v in info.items()
            if k not in ("cap_min_by_line", "horizon_start")
        },
        "deviations": ca.DEVIATIONS,
        "checker": chk,
    }
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(
        json.dumps(
            {k: v for k, v in row.items() if k not in ("deviations",)},
            indent=1,
            default=str,
        )[:4000]
    )


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], float(sys.argv[3]))
