"""Adapter: Mendeley Data kg63y3j7pd v1 (Pereira 2020, CC BY 4.0) ->
Brain records. "S&OP-level, no changeover, real cable manufacturer".
Page: https://data.mendeley.com/datasets/kg63y3j7pd/1 (licence CC BY 4.0
shown on the page; DOI 10.17632/kg63y3j7pd.1). No value is invented;
every mapping choice that is not a dataset field is listed in DEVIATIONS
and tagged INFERENCE."""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

import pandas as pd

ZIP_URL = "https://data.mendeley.com/public-api/zip/kg63y3j7pd/download/1"
XLSX_SHA256 = "0dbdb4a8e9afaf49c5f8e43afdf6bf5471521526e4474a7b1312bccf71dbdd6d"
import os

VARIANT = os.environ.get(
    "CABLE_VARIANT", "conservative"
)  # or 'optimistic' (sensitivity)
H0 = datetime(2000, 1, 3)  # arbitrary day 0; only offsets matter

DEVIATIONS = [
    "DATA GAP: finished product 7202031 has forecast demand but NO production "
    "alternative or machine time in the dataset; its demand is excluded "
    "(amount in info) and nothing is invented for it",
    "INFERENCE rate: the engine keeps one rate per SKU; a main alternative "
    "with several eligible machines uses the SLOWEST listed sec/m for all of "
    "them (conservative: a plan feasible at that rate is feasible at any "
    "listed rate)",
    "INFERENCE capacity: the engine takes one constant daily capacity per "
    "line; each machine gets the MINIMUM over the 8 dataset periods of "
    "regular hours*60/days in period (conservative). Overtime hours are not used",
    "INFERENCE alternatives: only the dataset's 'Main alternative?'=1 "
    "alternative of each product is mapped; the other alternatives are not "
    "selectable by the engine",
    "INFERENCE demand: MTO products use their orders; MTS products use their "
    "orders due on or before day 15 (periods 1-2 have no forecast rows) and "
    "the 'Total demand - adjusted if orders are greater than forecasts' "
    "rows for periods 3-8 (due on the period's last day); MTS orders after "
    "day 15 are taken as already inside those adjusted totals",
    "orders due on day <= 0 (already late in the dataset) are clipped to "
    "engine day 0 and counted",
    "due day D (1..101) maps to engine day D-1 (end of day D)",
    "INFERENCE packing: each finished product gets a second step "
    "(PACK-F on its packing machines, slowest listed sec/m) after its "
    "production step; successor consumption takes the pre-pack output",
    "target stock / safety stock, holding cost, late penalty, margin, price "
    "and all cost fields are not used by the fixed objective",
    "raw material (Cu, AL, Almelec, Outros) consumption is modelled as "
    "external supply; purchase caps and initial raw stock are checked "
    "afterwards by the independent checker, not enforced",
    "products the dataset lets the plant BUY (4 of the 10 without machine "
    "rows) are external supply: purchase price/cap not enforced. 6 products "
    "have a main alternative with NO machine row (or no alternative) and are "
    "not purchasable per the dataset: DATA GAP, treated as external supply "
    "(INFERENCE, listed in info)",
    "no changeover data exists in the dataset: setup time is 0 and the "
    "run uses chg_allowance=0 (the engine default reserves a share of "
    "capacity for changeovers)",
    "minimum lot size maps to Operation.size_minimum; whether the engine "
    "enforces it at bucket level is checked by the independent checker",
]


class MappingError(ValueError):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def blk(x, sheet, c0, c1, first_header):
    df = x[sheet].iloc[:, c0 : c1 + 1]
    hdr = [str(h) for h in df.iloc[0]]
    if hdr[0] != first_header:
        raise MappingError(
            f"{sheet} cols {c0}-{c1}: header {hdr[0]!r} != {first_header!r}"
        )
    b = df.iloc[1:].dropna(how="all").reset_index(drop=True)
    b.columns = hdr
    return b


def load(path):
    x = pd.read_excel(path, sheet_name=None, header=None, dtype=object)
    T = {}
    g = x["Gerenal parameters"]
    T["periods"] = [(int(r[4]), int(r[6]), int(r[7])) for r in g.iloc[1:9].values]
    T["fin"] = blk(x, "Products", 0, 1, "Finished product")
    T["inv"] = blk(x, "Products", 11, 12, "Product")
    T["raw_per_m"] = blk(x, "Products", 14, 18, "Product")
    T["succ"] = blk(x, "Products", 20, 22, "Product")
    T["orders"] = blk(x, "Demand", 0, 4, "Order")
    T["fc"] = blk(x, "Demand", 6, 9, "Finished product")
    T["minlot"] = blk(x, "Production", 0, 1, "Product")
    T["alt"] = blk(x, "Production", 3, 5, "Product")
    T["alt_m"] = blk(x, "Production", 7, 9, "Alternative")
    T["mcap"] = blk(x, "Production", 14, 17, "Machine")
    T["pk"] = blk(x, "Packing", 3, 5, "Finished products")
    T["pkcap"] = blk(x, "Packing", 7, 10, "Packing machine")
    T["raw_buy"] = x["Raw materials acquisition"].iloc[1:5].values.tolist()
    T["semi_buy"] = blk(
        x,
        "Semi-finished prod acquisition",
        0,
        2,
        "Semi-finished products that can be acquired from the market",
    )
    return T


def s(v):
    return str(v)


def build(T):
    from brain_core.records.models import (
        Buffer,
        Calendar,
        Demand,
        Factory,
        Item,
        Location,
        Operation,
        OperationMaterial,
        OperationResource,
        Resource,
    )

    per = T["periods"]  # (period, last_day, ndays)
    last = {p: ld for p, ld, _ in per}
    ndays = {p: nd for p, _, nd in per}
    fin = {s(r["Finished product"]): s(r["MTS/MTO"]) for _, r in T["fin"].iterrows()}
    allp = [s(v) for v in T["inv"]["Product"]]
    # machines
    alt = {}
    for _, r in T["alt"].iterrows():
        if int(r["Main alternative?"]) == 1:
            if s(r["Product"]) in alt:
                raise MappingError("two main alternatives " + s(r["Product"]))
            alt[s(r["Product"])] = s(r["Alternative"])
    am = {}
    for _, r in T["alt_m"].iterrows():
        am.setdefault(s(r["Alternative"]), []).append(
            (s(r["Machine"]), float(r["Production time (sec/m)"]))
        )
    minlot = {
        s(r["Product"]): float(r["Minimum lot size (m)"])
        for _, r in T["minlot"].iterrows()
    }
    buy = {s(v) for v in T["semi_buy"].iloc[:, 0]}
    unmapped = [p for p in allp if p not in alt or alt[p] not in am]
    bought = [p for p in unmapped if p in buy]
    gaps = [p for p in unmapped if p not in buy]
    excl_fin = [p for p in unmapped if p in fin]  # sold, no production step in data
    gaps = [p for p in gaps if p not in fin]
    external = set(unmapped) - set(
        excl_fin
    )  # purchasable (dataset) or data gap (listed in info)
    pk = {}
    for _, r in T["pk"].iterrows():
        pk.setdefault(s(r["Finished products"]), []).append(
            (s(r["Packing machine"]), float(r["Packing time (sec/m)"]))
        )
    for f in fin:
        if f not in pk:
            raise MappingError("finished product without packing machine " + f)
    # per-line capacity: min over periods of regular min per day
    cap = {}
    for _, r in T["mcap"].iterrows():
        m = "M" + s(r["Machine"])
        p = int(r["Period"])
        cap.setdefault(m, {})[p] = (
            float(r["Available regular time (h)"]) * 60.0 / ndays[p]
        )
    for _, r in T["pkcap"].iterrows():
        m = "K" + s(r["Packing machine"])
        p = int(r["Period"])
        cap.setdefault(m, {})[p] = (
            float(r["Available regular time (h)"]) * 60.0 / ndays[p]
        )
    if VARIANT == "conservative":
        cap_line = {m: min(v.values()) for m, v in cap.items()}
    else:  # SENSITIVITY: total regular minutes over the horizon / 101 days, fastest rate
        cap_line = {
            m: sum(h * ndays[p] for p, h in v.items()) / sum(ndays.values())
            for m, v in cap.items()
        }
    # BOM
    bom = {}
    for _, r in T["succ"].iterrows():
        p, sc, q = (
            s(r["Product"]),
            s(r["Successor product"]),
            float(r["Quantity of product used in successor (m/m)"]),
        )
        if p != sc:
            bom.setdefault(sc, []).append((p, q))
    raw_cols = [c for c in T["raw_per_m"].columns if c != "Product"]
    raw = {
        s(r["Product"]): {c: float(r[c]) for c in raw_cols if float(r[c]) > 0}
        for _, r in T["raw_per_m"].iterrows()
    }

    def out_item(p):  # item produced by the production step
        return p + "|pre" if p in fin else p

    ops = []
    items = set()
    for p in allp:
        if p in excl_fin:
            continue
        if p in external:
            items.add(p)
            continue
        mach = am[alt[p]]
        rate = (max if VARIANT == "conservative" else min)(
            t for _, t in mach
        ) / 60.0  # minutes per metre
        mats = [OperationMaterial(item=out_item(p), quantity=1.0)]
        for ip, q in bom.get(p, []):
            mats.append(OperationMaterial(item=out_item(ip), quantity=-q))
        for c, v in raw.get(p, {}).items():
            mats.append(OperationMaterial(item="RM:" + c, quantity=-v))
        ops.append(
            Operation(
                name="MAKE-" + p,
                item=out_item(p),
                location="PLANT",
                duration_per=timedelta(minutes=rate),
                size_minimum=minlot.get(p, 1.0),
                materials=mats,
                loads=[OperationResource(resource="M" + m) for m, _ in mach],
            )
        )
        items.add(out_item(p))
        items.update(m.item for m in mats)
    for f in fin:
        if f in excl_fin:
            continue
        rate = (max if VARIANT == "conservative" else min)(t for _, t in pk[f]) / 60.0
        ops.append(
            Operation(
                name="PACK-" + f,
                item=f,
                location="PLANT",
                duration_per=timedelta(minutes=rate),
                materials=[
                    OperationMaterial(item=f, quantity=1.0),
                    OperationMaterial(item=f + "|pre", quantity=-1.0),
                ],
                loads=[OperationResource(resource="K" + m) for m, _ in pk[f]],
            )
        )
        items.add(f)
    # demand
    dem, clipped = [], 0
    orders = T["orders"]
    for _, r in orders.iterrows():
        p = s(r["Finished product"])
        D = int(r["Due date (days in the planning horizon)"])
        if fin[p] == "MTS" and D > last[2]:
            continue  # inside adjusted period totals (INFERENCE)
        day = D - 1
        if day < 0:
            day = 0
            clipped += 1
        dem.append((f"O{int(r['Order'])}-{p}", p, day, float(r["Quantity (m)"])))
    for _, r in T["fc"].iterrows():
        p = s(r["Finished product"])
        pe = int(r["Period"])
        q = float(r["Total demand (m) - adjusted if orders are greater than forecasts"])
        if q > 0:
            dem.append((f"F{pe}-{p}", p, last[pe] - 1, q))
    excl_units = sum(q for n, p, d, q in dem if p in excl_fin)
    dem = [t for t in dem if t[1] not in excl_fin]
    demands = [
        Demand(name=n, item=p, location="PLANT", due=H0 + timedelta(days=d), quantity=q)
        for n, p, d, q in dem
        if q > 0
    ]
    buffers = []
    for _, r in T["inv"].iterrows():
        p = s(r["Product"])
        q = float(r["Initial inventory (m)"])
        if q > 0:
            buffers.append(
                Buffer(item=p if p in fin else p, location="PLANT", onhand=q)
            )
            # finished-product stock sits on the sold item
    fac = Factory(
        locations=[Location(name="PLANT", available_calendar="ALWAYS")],
        items=[Item(name=i, unit="m") for i in sorted(items)],
        calendars=[Calendar(name="ALWAYS", default_value=1.0)],
        resources=[Resource(name=m, location="PLANT") for m in sorted(cap_line)],
        operations=ops,
        buffers=buffers,
        demands=demands,
    )
    probs = fac.validate_references()
    if probs:
        raise MappingError("; ".join(probs[:10]))
    info = {
        "horizon_start": H0,
        "days": per[-1][1],
        "cap_min_by_line": cap_line,
        "cap_min": max(cap_line.values()),
        "n_items": len(items),
        "n_ops": len(ops),
        "n_demand": len(demands),
        "demand_units": sum(d.quantity for d in demands),
        "clipped_due_le_0": clipped,
        "n_resources": len(cap_line),
        "initial_stock_units": sum(b.onhand for b in buffers),
        "excluded_finished_no_production_step": excl_fin,
        "excluded_demand_units": excl_units,
        "external_bought_in_dataset": bought,
        "external_data_gap": gaps,
    }
    return fac, info
