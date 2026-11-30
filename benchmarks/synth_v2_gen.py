"""SYNTHETIC company generator for the v2 end-to-end test: "Nordvik Metalworks" (INVENTED).

Every company, product, order, BOM, capacity, cost and rate produced here is synthetic. Nothing is real
or customer data. The generator is seeded (random.Random(seed)); the same (seed, util, calendar, onhand)
gives byte-identical CSV files. It writes ONLY fields the repo's CSV schema (ingest/csv_io.py TABLES) has.
Concepts the schema or the planner lacks are listed in GAPS and never silently mapped.

python benchmarks/synth_v2_gen.py OUTDIR [seed] [util]
"""
import csv
import hashlib
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

LABEL = "SYNTHETIC (invented company 'Nordvik Metalworks'; no real data, no real plant, no customer data)"
START = datetime(2026, 11, 30)  # a Monday
DAYS = 14
CAP_MIN = 1440.0  # minutes per line-day the planner assumes (it has a constant cap_min, no calendar)
PLANT = "PLANT-NMW"

# line -> family
LINES = {"CNC1": "MACHINING", "CNC2": "MACHINING", "PRS1": "STAMPING", "PRS2": "STAMPING", "ASM1": "ASSEMBLY"}
# family -> ordered setup classes
CLASSES = {"MACHINING": ["MACH-A", "MACH-B", "MACH-C", "MACH-D"], "STAMPING": ["STMP-A", "STMP-B", "STMP-C"],
           "ASSEMBLY": ["ASSY-A", "ASSY-B"]}
CONTAMINATING = {"MACH-D"}  # invented: a coolant-contaminating class, long changeover in and out
# sku, family, class, units/hour, unit cost, relative demand weight, raw usage per unit, extra eligible lines
SKUS = [
    ("SHAFT-20", "MACHINING", "MACH-A", 240, 4.0, 3, {"STEEL-BAR": 0.80}, []),
    ("SHAFT-32", "MACHINING", "MACH-A", 160, 6.5, 2, {"STEEL-BAR": 1.40}, []),
    ("GEAR-48", "MACHINING", "MACH-B", 120, 9.0, 2, {"STEEL-BAR": 0.60, "BEARING": 1.0}, []),
    ("GEAR-64", "MACHINING", "MACH-B", 90, 12.0, 1, {"STEEL-BAR": 0.90, "BEARING": 1.0}, []),
    ("HOUSING-A", "MACHINING", "MACH-C", 60, 18.0, 2, {"ALU-BAR": 2.20}, []),
    ("HOUSING-COAT", "MACHINING", "MACH-D", 50, 22.0, 1, {"ALU-BAR": 2.40, "PAINT": 0.10}, []),
    ("BRACKET-S", "STAMPING", "STMP-A", 2400, 0.9, 3, {"STEEL-SHEET": 0.30}, []),
    ("BRACKET-L", "STAMPING", "STMP-A", 1800, 1.4, 2, {"STEEL-SHEET": 0.55}, []),
    ("PANEL-FLAT", "STAMPING", "STMP-B", 1200, 2.2, 3, {"STEEL-SHEET": 1.10}, []),
    ("PANEL-FORM", "STAMPING", "STMP-C", 900, 3.1, 2, {"STEEL-SHEET": 1.30, "PAINT": 0.05}, []),
    ("CLIP-HV", "STAMPING", "STMP-B", 3000, 0.4, 1, {"STEEL-SHEET": 0.10}, ["CNC2"]),  # invented cross-eligible
    ("GEARBOX-S", "ASSEMBLY", "ASSY-A", 100, 40.0, 2, {"FASTENER": 12.0}, []),
    ("GEARBOX-M", "ASSEMBLY", "ASSY-A", 80, 55.0, 2, {"FASTENER": 16.0}, []),
    ("GEARBOX-L", "ASSEMBLY", "ASSY-B", 60, 80.0, 1, {"FASTENER": 24.0}, []),
    ("ACTUATOR", "ASSEMBLY", "ASSY-B", 120, 35.0, 2, {"FASTENER": 8.0, "BEARING": 2.0}, []),
    ("FRAME-KIT", "ASSEMBLY", "ASSY-A", 140, 28.0, 1, {"FASTENER": 20.0}, []),
]
# multi-level BOM (finished goods consuming OTHER produced items): invented; planner does not model this
BOM_CHILDREN = {"GEARBOX-S": {"SHAFT-20": 1.0, "BRACKET-S": 2.0}, "GEARBOX-M": {"SHAFT-32": 1.0, "GEAR-48": 1.0},
                "GEARBOX-L": {"SHAFT-32": 1.0, "GEAR-64": 1.0, "HOUSING-A": 1.0},
                "ACTUATOR": {"SHAFT-20": 2.0, "CLIP-HV": 4.0}, "FRAME-KIT": {"PANEL-FLAT": 2.0, "BRACKET-L": 4.0}}
RAWS = ["STEEL-BAR", "STEEL-SHEET", "ALU-BAR", "BEARING", "FASTENER", "PAINT"]
SCRAP = 1.02  # invented 2% yield loss added to every raw usage

GAPS = [
    ("release dates", "demands.csv has no release/earliest-start column; Demand has due, quantity, priority, "
     "minshipment, maxlateness only. Not generated, not mapped."),
    ("procurement / supplier lead times and MOQs", "No supplier or purchase table in the CSV schema. Raw materials "
     "are items with a cost; their availability is not a planning input. Coupled supplier_cap exists only as a "
     "code parameter of the coupled solvers, not as CSV."),
    ("raw-material and finished-goods on-hand", "buffers.csv carries onhand, but the rolling planner does not read "
     "buffers (grep: no onhand/buffer use in rolling/). Measured in the 'onhand probe'."),
    ("labor", "No labor field in the CSV schema; the rolling planner has no labor input (labor_cap exists only in "
     "the coupled solvers as a code parameter). staffing/roster.py is a separate module with its own inputs, "
     "not linked to the plan."),
    ("shifts and downtime calendars", "calendars/calendarbuckets/maximum_calendar are ingested, but the planner "
     "uses one constant capacity (cap_min) per line-day. Measured in the 'calendar probe'. Downtime is only "
     "handled by reschedule.machine_down (a what-if on a finished plan)."),
    ("multi-level BOM", "Consumed produced items are read as raw usage; no intermediate production, lead time "
     "or availability is enforced. Measured by the audit's BOM check."),
    ("per-line rates", "One rate per SKU (operation duration_per). Line efficiency is only used in the energy "
     "proxy (weight 0), not in capacity time."),
    ("initial line setup state / setup carry-over across days", "Each line-day sequence starts free (start arc "
     "cost 0); the state at the end of a day is not carried into the next."),
    ("parallel-machine capacity > 1", "resources.maximum is ingested; the planner treats each line as one "
     "unit of capacity cap_min per day."),
]
ASSUMPTIONS = [
    "Horizon: 14 days from Monday 2026-11-30, daily buckets, due at the end of day d = midnight starting d+1.",
    "Capacity: 1440 min per line-day (24x7), the planner's own assumption (cap_min).",
    "Setup matrix CHG-STD (one for all lines): same class 0 min; same family up 15 min + 7 min per class step "
    "forward (asymmetric: backward steps cost 15 min); cross family 90 min; into or out of MACH-D 120 min. "
    "Setup cost = 0.5 x minutes (recorded, not used by the planner objective).",
    "Rates in units per hour per SKU, same on every eligible line. Item costs are invented unit costs.",
    "Raw usage includes an invented 2% scrap factor. Procurement is assumed unconstrained (no schema field).",
    "Demand: 2 to 4 order lines per SKU, due days 2..13, priority 1..3, quantities scaled so each family's total work "
    "minutes (before changeovers) = util x that family's line capacity, split by the SKU weights. Quantities rounded to 10.",
    "Seed fixes everything: random.Random(seed), consumed in a fixed order.",
]


def class_state(fam):
    return CLASSES[fam]


def all_states():
    return sorted(s for v in CLASSES.values() for s in v)


def chg(a, b):
    if a == b:
        return 0
    if a in CONTAMINATING or b in CONTAMINATING:
        return 120
    fa = next(f for f, v in CLASSES.items() if a in v)
    fb = next(f for f, v in CLASSES.items() if b in v)
    if fa != fb:
        return 90
    ia, ib = CLASSES[fa].index(a), CLASSES[fa].index(b)
    return 15 + 7 * (ib - ia) if ib > ia else 15


def eligible(sku_row):
    fam = sku_row[1]
    return [l for l, f in LINES.items() if f == fam] + list(sku_row[7])


def demand_rows(seed, util):
    rng = random.Random(seed)
    rows = []
    fam_cap = {f: sum(1 for l in LINES.values() if l == f) * DAYS * CAP_MIN for f in CLASSES}
    fam_w = {f: sum(s[5] for s in SKUS if s[1] == f) for f in CLASSES}
    for sku in SKUS:
        name, fam, cls, uph, _c, w = sku[:6]
        minutes = util * fam_cap[fam] * w / fam_w[fam]  # util applies per FAMILY (each family has its own lines)
        n = rng.randint(2, 4)
        days = sorted(rng.sample(range(2, 14), n))
        shares = [rng.uniform(0.5, 1.5) for _ in range(n)]
        ssum = sum(shares)
        for j, (day, sh) in enumerate(zip(days, shares)):
            q = max(10, round(minutes * (uph / 60.0) * sh / ssum / 10.0) * 10)
            rows.append([f"ORD-{name}-{j}", name, (START + timedelta(days=day + 1)).isoformat(timespec="seconds"),
                         q, PLANT, rng.randint(1, 3), ""])
    return rows


def tables(seed=11, util=0.8, calendar="24x7", onhand=0):
    """Return {filename: (header, rows)}. calendar: '24x7' or 'weekday' (declares Sat/Sun closed)."""
    states = all_states()
    t = {}
    t["locations.csv"] = (["name", "description", "available_calendar"],
                          [[PLANT, "Nordvik Metalworks (invented)", calendar]])
    t["calendars.csv"] = (["name", "default_value"], [[calendar, 1]])
    bks = []
    if calendar == "weekday":
        for k in range(DAYS):
            d = START + timedelta(days=k)
            if d.weekday() >= 5:
                bks.append([calendar, d.isoformat(timespec="seconds"),
                            (d + timedelta(days=1)).isoformat(timespec="seconds"), 0])
    t["calendarbuckets.csv"] = (["calendar", "start", "end", "value"], bks)
    t["items.csv"] = (["name", "description", "cost"],
                      [[r, "raw material (invented)", 0] for r in RAWS]
                      + [[s[0], f"{s[1]} item (invented)", s[4]] for s in SKUS])
    t["resources.csv"] = (["name", "location", "maximum", "efficiency", "setupmatrix", "maximum_calendar"],
                          [[l, PLANT, 1, 1, "CHG-STD", calendar] for l in LINES])
    t["setuprules.csv"] = (["matrix", "fromsetup", "tosetup", "duration_min", "cost"],
                           [["CHG-STD", a, b, chg(a, b), chg(a, b) * 0.5] for a in states for b in states if a != b])
    t["operations.csv"] = (["name", "item", "location", "duration_min", "duration_per_min", "size_minimum", "cost"],
                           [[f"MAKE-{s[0]}", s[0], PLANT, 0, 60.0 / s[3], 1, 0] for s in SKUS])
    t["operationloads.csv"] = (["operation", "resource", "quantity", "setup"],
                               [[f"MAKE-{s[0]}", l, 1, s[2]] for s in SKUS for l in eligible(s)])
    mats = []
    for s in SKUS:
        mats.append([f"MAKE-{s[0]}", s[0], 1])
        for r, q in s[6].items():
            mats.append([f"MAKE-{s[0]}", r, round(-q * SCRAP, 6)])
        for c, q in BOM_CHILDREN.get(s[0], {}).items():
            mats.append([f"MAKE-{s[0]}", c, -q])
    t["operationmaterials.csv"] = (["operation", "item", "quantity"], mats)
    rng = random.Random(seed * 7 + 1)
    buf = [[r, PLANT, 0, 0, ""] for r in RAWS] + [[s[0], PLANT, 0, 0, ""] for s in SKUS]
    if onhand:  # probe: invented finished-goods stock on 4 SKUs
        pick = rng.sample([s[0] for s in SKUS], 4)
        buf = [[i, l, (onhand if i in pick else o), mn, mx] for i, l, o, mn, mx in buf]
    t["buffers.csv"] = (["item", "location", "onhand", "minimum", "maximum"], buf)
    t["demands.csv"] = (["name", "item", "due", "quantity", "location", "priority", "unit"], demand_rows(seed, util))
    return t


def write_company(d, seed=11, util=0.8, calendar="24x7", onhand=0):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    for name, (header, rows) in tables(seed, util, calendar, onhand).items():
        with open(d / name, "w", newline="") as f:
            cw = csv.writer(f, lineterminator="\n")
            cw.writerow(header)
            cw.writerows(rows)
    return dir_sha256(d)


def dir_sha256(d):
    h = hashlib.sha256()
    for p in sorted(Path(d).glob("*.csv")):
        h.update(p.name.encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def file_hashes(d):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(d).glob("*.csv"))}


DICTIONARY = {
    "locations.csv": "name, description, available_calendar. One synthetic plant PLANT-NMW.",
    "calendars.csv": "name, default_value. 24x7 (default 1) or weekday (Sat/Sun buckets value 0; calendar probe only).",
    "calendarbuckets.csv": "calendar, start, end, value. Weekend closure buckets in the calendar probe; empty otherwise.",
    "items.csv": "name, description, cost. 6 raw materials (cost 0) and 16 produced items (invented unit cost).",
    "resources.csv": "name, location, maximum(1), efficiency(1), setupmatrix(CHG-STD), maximum_calendar. 5 lines.",
    "setuprules.csv": "matrix, fromsetup, tosetup, duration_min, cost. Full asymmetric matrix over 9 setup classes.",
    "operations.csv": "name, item, location, duration_min(0), duration_per_min(minutes per unit = 60/uph), "
                      "size_minimum(1), cost(0). One MAKE-<sku> per produced item.",
    "operationloads.csv": "operation, resource, quantity(1), setup(class). One row per eligible line.",
    "operationmaterials.csv": "operation, item, quantity. +1 output; negative = consumed (raw with 2% scrap, or a "
                              "produced child item for multi-level BOM).",
    "buffers.csv": "item, location, onhand, minimum, maximum. Zero except in the onhand probe.",
    "demands.csv": "name, item, due, quantity, location, priority, unit. 2-4 order lines per SKU.",
}


def data_dictionary_md():
    out = [f"# Data dictionary: {LABEL}", "", "All values are invented. Generated by benchmarks/synth_v2_gen.py.", ""]
    out += ["## Files", ""] + [f"- `{k}`: {v}" for k, v in DICTIONARY.items()]
    out += ["", "## Lines", ""] + [f"- {l}: {f}" for l, f in LINES.items()]
    out += ["", "## Products", "", "| item | family | class | units/h | cost | eligible lines | raw usage | BOM children |",
            "|---|---|---|---|---|---|---|---|"]
    for s in SKUS:
        out.append(f"| {s[0]} | {s[1]} | {s[2]} | {s[3]} | {s[4]} | {','.join(eligible(s))} | "
                   f"{json.dumps(s[6])} | {json.dumps(BOM_CHILDREN.get(s[0], {}))} |")
    out += ["", "## Assumptions", ""] + [f"{i + 1}. {a}" for i, a in enumerate(ASSUMPTIONS)]
    out += ["", "## Input concepts the system lacks (gaps, none silently mapped)", ""]
    out += [f"- **{k}**: {v}" for k, v in GAPS]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    out = sys.argv[1]
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 11
    util = float(sys.argv[3]) if len(sys.argv) > 3 else 0.8
    print(write_company(out, seed, util))
