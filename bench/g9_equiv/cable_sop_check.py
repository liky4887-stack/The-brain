"""Independent checker for the cable S&OP run: reads the RAW xlsx only
(no adapter code). Input: assignments [(item, day, line, qty)] with items
'P' / 'F|pre' / 'F' as produced by the run. Everything computed here is
MEASURED from the plan and the raw sheets."""

import pandas as pd
from collections import defaultdict


def raw_blocks(path):
    x = pd.read_excel(path, sheet_name=None, header=None, dtype=object)

    def b(sh, c0, c1):
        d = x[sh].iloc[1:, c0 : c1 + 1].dropna(how="all").reset_index(drop=True)
        return d

    return x, b


def check(path, assignments, days=101):
    x, b = raw_blocks(path)
    per = [
        (int(r[4]), int(r[6]), int(r[7]))
        for r in x["Gerenal parameters"].iloc[1:9].values
    ]

    def period_of(d):  # engine day d == dataset day d+1
        for p, ld, _ in per:
            if d + 1 <= ld:
                return p
        return per[-1][0]

    ndays = {p: n for p, _, n in per}
    fin = {str(r[0]) for r in b("Products", 0, 1).values}
    alt = {str(r[0]): str(r[1]) for r in b("Production", 3, 5).values if int(r[2]) == 1}
    am = defaultdict(dict)
    for r in b("Production", 7, 9).values:
        am[str(r[0])][str(r[1])] = float(r[2])
    pk = defaultdict(dict)
    for r in b("Packing", 3, 5).values:
        pk[str(r[0])][str(r[1])] = float(r[2])
    reg, ot = {}, {}
    for r in b("Production", 14, 17).values:
        reg[("M" + str(r[0]), int(r[1]))] = float(r[2])
        ot[("M" + str(r[0]), int(r[1]))] = float(r[3])
    for r in b("Packing", 7, 10).values:
        reg[("K" + str(r[0]), int(r[1]))] = float(r[2])
        ot[("K" + str(r[0]), int(r[1]))] = float(r[3])
    minlot = {str(r[0]): float(r[1]) for r in b("Production", 0, 1).values}
    out = {"problems": []}
    # 1 machine hours per dataset period at each line's OWN listed sec/m
    used = defaultdict(float)
    prod = defaultdict(lambda: [0.0] * days)  # base product -> per day
    minlot_viol = 0
    for item, d, line, q in assignments:
        if item.endswith("|pre"):
            base = item[:-4]
            sec = am[alt[base]][line[1:]]
            kind = "make"
        elif item in fin:
            base = item
            sec = pk[item][line[1:]]
            kind = "pack"
        else:
            base = item
            sec = am[alt[base]][line[1:]]
            kind = "make"
        used[(line, period_of(d))] += q * sec / 3600.0
        if kind == "make":
            prod[base][d] += q
            if q + 1e-6 < minlot[base]:
                minlot_viol += 1
        else:
            prod[base + "|packed"][d] += q
    over_reg = [(k, round(v, 3), reg[k]) for k, v in used.items() if v > reg[k] + 1e-6]
    over_ot = [
        (k, round(v, 3), reg[k] + ot[k])
        for k, v in used.items()
        if v > reg[k] + ot[k] + 1e-6
    ]
    out["machine_period_cells_used"] = len(used)
    out["hours_used_total"] = round(sum(used.values()), 1)
    out["hours_regular_available_total"] = round(sum(reg.values()), 1)
    out["cells_over_regular"] = len(over_reg)
    out["cells_over_regular_plus_overtime"] = len(over_ot)
    out["worst_over_regular"] = sorted(
        over_reg, key=lambda t: t[1] - t[2], reverse=True
    )[:3]
    out["min_lot_violations_lots_below_min"] = minlot_viol
    # 2 BOM balance: cumulative (stock + production) must cover consumption
    inv0 = {str(r[0]): float(r[1]) for r in b("Products", 11, 12).values}
    succ = [
        (str(r[0]), str(r[1]), float(r[2]))
        for r in b("Products", 20, 22).values
        if str(r[0]) != str(r[1])
    ]
    # demand per day, same rules as stated in the report (recomputed here)
    last = {p: ld for p, ld, _ in per}
    typ = {str(r[0]): str(r[1]) for r in b("Products", 0, 1).values}
    dem = defaultdict(lambda: [0.0] * days)
    gap_fin = {p for p in fin if p not in alt or alt[p] not in am}
    for r in b("Demand", 0, 4).values:
        p = str(r[1])
        D = int(r[2])
        q = float(r[3])
        if typ[p] == "MTS" and D > last[2]:
            continue
        dem[p][max(D - 1, 0)] += q
    for r in b("Demand", 6, 9).values:
        dem[str(r[0])][last[int(r[1])] - 1] += float(r[2])
    for p in gap_fin:
        dem.pop(p, None)
    # packed output serves sales; pre-pack output feeds pack and successors
    cons = defaultdict(lambda: [0.0] * days)
    for p, s_, q in succ:
        if s_ in prod:
            for d in range(days):
                cons[p][d] += q * prod[s_][d]
    for f in fin:
        for d in range(days):
            cons[f][d] += prod.get(f + "|packed", [0.0] * days)[d]
    short_bom = 0.0
    bom_items = 0
    for p in set(prod) | set(cons):
        if p.endswith("|packed"):
            continue
        if p not in prod:
            continue  # external supply item
        cp = ccn = 0.0
        worst = 0.0
        for d in range(days):
            cp += prod[p][d]
            ccn += cons[p][d]
            worst = max(worst, ccn - (cp + inv0.get(p, 0.0)))
        if worst > 1e-6:
            short_bom += worst
            bom_items += 1
    out["bom_items_short_vs_consumption"] = bom_items
    out["bom_max_cumulative_shortfall_sum_m"] = round(short_bom, 2)
    # 3 sales: packed qty vs demand, cumulative (finished stock on 'F' via inv0)
    tot_d = tot_unmet_end = late_units = 0.0
    for p, dd in dem.items():
        packed = prod.get(p + "|packed", [0.0] * days)
        cp = cd = 0.0
        unmet_at = 0.0
        for d in range(days):
            cp += packed[d]
            cd += dd[d]
            late_units += max(0.0, cd - (cp + inv0.get(p, 0.0))) if dd[d] > 0 else 0.0
        tot_d += cd
        tot_unmet_end += max(0.0, cd - (cp + inv0.get(p, 0.0)))
    out["demand_units_total_recomputed"] = tot_d
    out["unmet_units_at_horizon_end"] = round(tot_unmet_end, 1)
    out["unmet_share_pct"] = round(100 * tot_unmet_end / tot_d, 3) if tot_d else None
    # 4 raw material (report only): consumption vs initial + 4 monthly caps
    rawc = defaultdict(float)
    rawm = b("Products", 14, 18)
    rawcols = [str(h) for h in x["Products"].iloc[0, 14:19]][1:]
    for r in rawm.values:
        p = str(r[0])
        if p in prod:
            for i, c in enumerate(rawcols):
                rawc[c] += float(r[1 + i]) * sum(prod[p])
    out["raw_consumed_kg"] = {k: round(v) for k, v in rawc.items()}
    out["raw_available_kg_initial_plus_4_monthly_caps"] = {
        str(r[0]): float(r[2]) * 4 + float(r[3])
        for r in x["Raw materials acquisition"].iloc[1:5].values
    }
    return out
