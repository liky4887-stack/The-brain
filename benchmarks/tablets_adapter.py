"""Adapter: Mendeley Data wt4s58xwj3 v5 (tablets CLSP-L-B, CC BY 4.0,
anonymised real-world-derived) -> Brain records. Single-level instances
MODEL001..MODEL004 only. No value is invented; every deviation is listed
in DEVIATIONS and written to the result row.

Time mapping (a unit rescale, not a data change): one dataset planning
period (1 WEEK) = one Brain "day" bucket. Capacity per period is the
dataset's capacity days / periods, expressed in minutes (1 dataset day =
1440 min), so every duration keeps the dataset's own ratio.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timedelta

DATA_URL = ("https://data.mendeley.com/public-files/datasets/wt4s58xwj3/"
            "files/ff281dbf-063e-4ded-8867-3c3f054bb3d9/file_downloaded")
DATA_SHA256 = "dd5ecd947dcfc26ebd2d82716879d600a10d99e04166c18174c33976cc60f5d2"
MIN_PER_DAY = 1440.0
SINGLE_LEVEL = ("MODEL001", "MODEL002", "MODEL003", "MODEL004")

DEVIATIONS = [
    "same-product setup (dataset setuptime P->P > 0) is not representable: "
    "the Brain charges 0 for consecutive lots of one SKU",
    "no setup before the first lot of a period (Brain charges changeovers "
    "between consecutive lots only)",
    "shelf life (BOMHeader.shelflifetype/shelflifefix) is not modelled; "
    "stock age is reported afterwards, unit of shelflifefix unverified",
    "dataset cost fields are not used by the fixed Brain objective "
    "(50/1000/0.001); they are recomputed independently for reporting only",
    "zero-quantity demand rows dropped (no demand); demand outside periods "
    "1..T dropped per the dataset's own loading rule; counts are reported",
    "periods are weekly; 1 period maps to 1 Brain day bucket",
]


class MappingError(ValueError):
    pass


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_tables(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = [str(c) for c in rows[0]]
        out[ws.title] = [dict(zip(hdr, r)) for r in rows[1:]
                         if any(c is not None for c in r)]
    return out


def _need(row, keys, where):
    for k in keys:
        if row.get(k) is None:
            raise MappingError(f"{where}: missing field {k!r} in {row}")
    return row


def build(tables, inst):
    """-> (Factory, info). Raises MappingError on missing/odd data."""
    from datetime import datetime as _dt  # noqa: F401
    from brain_core.records.models import (
        Buffer, Calendar, Demand, Factory, Item, Location, Operation,
        OperationMaterial, OperationResource, Resource, SetupMatrix,
        SetupRule)
    if inst not in SINGLE_LEVEL:
        raise MappingError(f"{inst}: only single-level instances supported")
    pi = [r for r in tables["ProblemInstance"] if r["probleminstanceid"] == inst]
    if len(pi) != 1:
        raise MappingError(f"{inst}: ProblemInstance rows {len(pi)}")
    pi = _need(pi[0], ("planningbuckets", "planningstartdate", "productionstages"), "ProblemInstance")
    if str(pi["planningbuckets"]).strip().upper() != "1 WEEK":
        raise MappingError(f"unsupported bucket {pi['planningbuckets']!r}")
    if int(pi["productionstages"]) != 1:
        raise MappingError("not single-level")
    start = pi["planningstartdate"]
    caps = [r for r in tables["Capacity"] if r["probleminstanceid"] == inst]
    if len(caps) != 1:
        raise MappingError(f"{inst}: capacity rows {len(caps)}")
    cap = _need(caps[0], ("machineid", "validitydateto", "validitydatefrom", "capacity"), "Capacity")
    span = (cap["validitydateto"] - start).days
    periods = span // 7 + 1
    if cap["validitydatefrom"] != start:
        raise MappingError("capacity validity does not start at planning start")
    cap_day_per_period = float(cap["capacity"]) / periods
    cap_min = cap_day_per_period * MIN_PER_DAY
    mats = sorted(r["materialid"] for r in tables["Material"]
                  if r["probleminstanceid"] == inst)
    if not mats:
        raise MappingError(f"{inst}: no materials")
    bom = {r["materialid"]: _need(r, ("productiontime", "machineid"), "BOMHeader")
           for r in tables["BOMHeader"] if r["probleminstanceid"] == inst}
    for m in mats:
        if m not in bom:
            raise MappingError(f"{inst}: no BOMHeader for {m}")
        if bom[m]["machineid"] != cap["machineid"]:
            raise MappingError(f"{inst}: {m} on another machine")
        if not bom[m]["productiontime"] > 0:
            raise MappingError(f"{inst}: {m} productiontime <= 0")
    rules = []
    seen = set()
    for r in tables["SetupMatrix"]:
        if r["probleminstanceid"] != inst or r["machineid"] != cap["machineid"]:
            continue
        _need(r, ("materialidfrom", "materialidto", "setuptime", "setupcost"), "SetupMatrix")
        if r["materialidfrom"] == r["materialidto"]:
            continue
        key = (r["materialidfrom"], r["materialidto"])
        if key in seen:
            raise MappingError(f"duplicate setup row {key}")
        seen.add(key)
        rules.append(SetupRule(from_setup=r["materialidfrom"],
                               to_setup=r["materialidto"],
                               duration=timedelta(minutes=float(r["setuptime"]) * MIN_PER_DAY),
                               cost=float(r["setupcost"])))
    for a in mats:
        for b in mats:
            if a != b and (a, b) not in seen:
                raise MappingError(f"{inst}: missing setup {a}->{b}")
    dropped = {"zero": 0, "outside": 0}
    demands = []
    sim = sorted({r["simulationinstanceid"] for r in tables["Demand"]
                  if r["probleminstanceid"] == inst})
    if len(sim) != 1:
        raise MappingError(f"{inst}: simulation ids {sim}")
    for i, r in enumerate(x for x in tables["Demand"]
                          if x["probleminstanceid"] == inst):
        _need(r, ("materialid", "deliverydate", "quantity"), "Demand")
        if r["materialid"] not in bom:
            raise MappingError(f"demand for unknown material {r['materialid']}")
        if float(r["quantity"]) < 0:
            raise MappingError("negative demand")
        dd = (r["deliverydate"] - start).days
        t = dd // 7 + 1 if dd >= 0 else 0
        if not (1 <= t <= periods):
            dropped["outside"] += 1
            continue
        if float(r["quantity"]) == 0:
            dropped["zero"] += 1
            continue
        demands.append(Demand(name=f"D{i}-{r['materialid']}-t{t}",
                              item=r["materialid"], location="PLANT",
                              due=start + timedelta(days=t), quantity=float(r["quantity"])))
    loc = [Location(name="PLANT", available_calendar="ALWAYS")]
    fac = Factory(
        locations=loc, items=[Item(name=m, unit="PC") for m in mats],
        calendars=[Calendar(name="ALWAYS", default_value=1.0)],
        setup_matrices=[SetupMatrix(name="SM", rules=rules)],
        resources=[Resource(name=cap["machineid"], location="PLANT",
                            setup_matrix="SM")],
        operations=[Operation(
            name=f"MAKE-{m}", item=m, location="PLANT",
            duration_per=timedelta(minutes=float(bom[m]["productiontime"]) * MIN_PER_DAY),
            size_minimum=float(bom[m].get("lotsizemin") or 1.0),
            materials=[OperationMaterial(item=m, quantity=1.0)],
            loads=[OperationResource(resource=cap["machineid"], setup=m)])
            for m in mats],
        buffers=[Buffer(item=m, location="PLANT", onhand=0.0) for m in mats],
        demands=demands)
    probs = fac.validate_references()
    if probs:
        raise MappingError("; ".join(probs))
    info = {"instance": inst, "horizon_start": start, "periods": periods,
            "cap_min_per_period": cap_min, "materials": mats,
            "demand_lines": len(demands), "dropped": dropped,
            "demand_units": sum(d.quantity for d in demands),
            "machine": cap["machineid"]}
    return fac, info
