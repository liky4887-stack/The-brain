"""INDEPENDENT audit for the SYNTHETIC v2 test. Standard library only: it imports nothing from brain_core.
Inputs: the company CSV directory and a plan (list of lots: line, day, sku, qty, seq_pos). It recomputes
capacity, eligibility, lateness, setups, the proxy objective, and checks the model gaps (calendar, BOM,
on-hand) from the raw files. All data audited is invented."""
import csv
import math
from datetime import datetime
from pathlib import Path

W_SETUP, W_LATE, W_EARLY = 50.0, 1000.0, 0.001  # the standing default weights (50/1000/0.001)


def rd(d, name):
    return list(csv.DictReader(open(Path(d) / name)))


def audit(d, lots, start, days, cap_min=1440.0, weights=(W_SETUP, W_LATE, W_EARLY)):
    ws, wl, we = weights
    rate = {}
    for r in rd(d, "operations.csv"):
        rate[r["item"]] = 1.0 / float(r["duration_per_min"])
    state, elig = {}, {}
    ops_item = {r["name"]: r["item"] for r in rd(d, "operations.csv")}
    for r in rd(d, "operationloads.csv"):
        it = ops_item[r["operation"]]
        state.setdefault(it, r["setup"])
        elig.setdefault(it, set()).add(r["resource"])
    rule = {(r["fromsetup"], r["tosetup"]): float(r["duration_min"]) for r in rd(d, "setuprules.csv")}
    dem = {}
    for r in rd(d, "demands.csv"):
        dd = (datetime.fromisoformat(r["due"]) - start).days - 1
        dem.setdefault(r["item"], []).append((dd, float(r["quantity"]), r["name"]))
    out = {"problems": []}
    by = {}
    for a in lots:
        by.setdefault((a["line"], a["day"]), []).append(a)
    used_by, over, inelig, unknown = {}, 0, 0, 0
    chg_min, chg_n = 0.0, 0
    for (line, day), ls in sorted(by.items()):
        ls = sorted(ls, key=lambda a: a["seq_pos"])
        used, prev = 0.0, None
        for a in ls:
            if a["sku"] not in rate:
                unknown += 1
                continue
            if line not in elig.get(a["sku"], ()):
                inelig += 1
                out["problems"].append(f"{a['sku']} not eligible on {line}")
            used += a["qty"] / rate[a["sku"]]
            if prev is not None and state[prev] != state[a["sku"]]:
                c = rule[(state[prev], state[a["sku"]])]
                used += c
                chg_min += c
                chg_n += 1
            prev = a["sku"]
        used_by[(line, day)] = used
        if used > cap_min + 0.05:
            over += 1
            out["problems"].append(f"{line} day {day}: {used:.1f} min > {cap_min}")
    prod = {}
    for a in lots:
        prod.setdefault(a["sku"], [0.0] * days)
        if 0 <= a["day"] < days:
            prod[a["sku"]][a["day"]] += a["qty"]
    backlog_ud = early_ud = end_backlog = 0.0
    late_lines = []
    for sku in sorted(set(dem) | set(prod)):
        dd_arr = [0.0] * days
        for dd, q, _n in dem.get(sku, []):
            if 0 <= dd < days:
                dd_arr[dd] += q
        p_arr = prod.get(sku, [0.0] * days)
        stock = 0.0
        for t in range(days):
            stock += p_arr[t] - dd_arr[t]
            if stock < -1e-9:
                backlog_ud += -stock
            else:
                early_ud += stock
        end_backlog += max(0.0, -stock)
        for dd, q, name in dem.get(sku, []):  # cumulative lateness at each order's due day
            cd = sum(x for d2, x, _ in dem[sku] if d2 <= dd)
            cp = sum(p_arr[t] for t in range(min(days, dd + 1)))
            if cd > cp + 1e-6:
                late_lines.append({"order": name, "sku": sku, "due_day": dd, "short_units": round(cd - cp, 3)})
    setups = len({(a["sku"], a["day"]) for a in lots})
    proxy = ws * setups + wl * backlog_ud + we * early_ud
    out.update({"lots": len(lots), "over_capacity_line_days": over, "ineligible_lots": inelig, "unknown_sku_lots": unknown,
                "changeovers": chg_n, "changeover_minutes": chg_min, "setups": setups,
                "backlog_unit_days": backlog_ud, "early_unit_days": early_ud, "backlog_units_end": end_backlog,
                "proxy_objective": proxy, "weights": {"setup": ws, "late": wl, "early": we},
                "late_order_lines": late_lines, "late_order_lines_count": len(late_lines),
                "utilisation": {f"{l}:{dd}": round(u / cap_min, 3) for (l, dd), u in sorted(used_by.items())},
                "line_utilisation_mean": {}, })
    lines = sorted({l for (l, _d) in used_by} | {r["name"] for r in rd(d, "resources.csv")})
    for l in lines:
        out["line_utilisation_mean"][l] = round(sum(u for (ll, _d), u in used_by.items() if ll == l) / (cap_min * days), 4)
    out["demand_units"] = sum(q for v in dem.values() for _, q, _ in v)
    out["produced_units_in_horizon"] = sum(sum(v) for v in prod.values())
    # --- gap probes (declared inputs the planner does not read) ---
    closed = set()
    cal_of = {r["name"]: r["maximum_calendar"] for r in rd(d, "resources.csv")}
    for r in rd(d, "calendarbuckets.csv"):
        if float(r["value"]) == 0:
            s, e = datetime.fromisoformat(r["start"]), datetime.fromisoformat(r["end"])
            k = (s - start).days
            while start + __import__("datetime").timedelta(days=k) < e:
                closed.add((r["calendar"], k))
                k += 1
    cal_viol = [(a["line"], a["day"], a["sku"]) for a in lots if (cal_of.get(a["line"]), a["day"]) in closed]
    out["calendar_probe"] = {"closed_line_day_buckets_declared": len(closed) * len([l for l in cal_of]),
                             "lots_on_closed_days": len(cal_viol),
                             "minutes_on_closed_days": round(sum(a["qty"] / rate[a["sku"]] for a in lots
                                                                 if (cal_of.get(a["line"]), a["day"]) in closed), 1)}
    # multi-level BOM: parent production consumes children; check cumulative availability (no opening stock)
    mats = rd(d, "operationmaterials.csv")
    produced_items = set(ops_item.values())
    children = {}
    for r in mats:
        q = float(r["quantity"])
        if q < 0 and r["item"] in produced_items:
            children.setdefault(ops_item[r["operation"]], {})[r["item"]] = -q
    viol, short_total, need_total = 0, 0.0, 0.0
    for t in range(days):
        for c in {c for v in children.values() for c in v}:
            need = sum(prod.get(p, [0.0] * days)[tt] * ch[c] for p, ch in children.items() if c in ch for tt in range(t + 1))
            have = sum(prod.get(c, [0.0] * days)[tt] for tt in range(t + 1))
            if need > have + 1e-6:
                viol += 1
                short_total = max(short_total, need - have)
    for p, ch in children.items():
        for c, q in ch.items():
            need_total += sum(prod.get(p, [0.0] * days)) * q
    out["bom_probe"] = {"parents_with_produced_children": sorted(children),
                        "child_units_needed_by_planned_parents": round(need_total, 1),
                        "child_units_planned_for_own_demand": round(sum(sum(prod.get(c, [0.0] * days))
                                                                       for c in {c for v in children.values() for c in v}), 1),
                        "child_day_buckets_with_cumulative_shortage": viol,
                        "max_cumulative_shortage_units": round(short_total, 1)}
    # on-hand: stock declared in buffers vs plan (planner does not read buffers)
    onhand = {r["item"]: float(r["onhand"]) for r in rd(d, "buffers.csv") if float(r["onhand"]) > 0}
    fg = {k: v for k, v in onhand.items() if k in produced_items}
    tot_d = {k: sum(q for _, q, _ in dem.get(k, [])) for k in fg}
    tot_p = {k: sum(prod.get(k, [0.0] * days)) for k in fg}
    out["onhand_probe"] = {"skus_with_declared_onhand": len(fg), "declared_onhand_units": sum(fg.values()),
                           "total_demand_units_of_these": sum(tot_d.values()),
                           "total_production_units_of_these": sum(tot_p.values()),
                           "overproduction_vs_demand_minus_onhand_units": round(
                               sum(max(0.0, tot_p[k] - max(0.0, tot_d[k] - fg[k])) for k in fg), 1)}
    # raw material totals (informational; no availability input exists)
    raw_use = {}
    for r in mats:
        q = float(r["quantity"])
        if q < 0 and r["item"] not in produced_items:
            it = ops_item[r["operation"]]
            raw_use[r["item"]] = raw_use.get(r["item"], 0.0) + sum(prod.get(it, [0.0] * days)) * (-q)
    out["raw_material_planned_use"] = {k: round(v, 1) for k, v in sorted(raw_use.items())}
    return out
