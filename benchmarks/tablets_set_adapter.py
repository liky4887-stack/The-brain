"""Adapter extension: multi-level SET1..SET5 of Mendeley wt4s58xwj3 v5
-> Brain records, for the link_bom (F3) mapping attempt.

Same source, licence (CC BY 4.0, attribution Michael Simonis, KIT, DOI
10.17632/wt4s58xwj3.5), time mapping and honesty rules as
benchmarks/tablets_adapter.py: every deviation is listed here and in
the result row. Multi-level differences from the single-level adapter:
  one Resource per machine (Capacity has one row per machine),
  one SetupMatrix per machine (SetupMatrix rows are per machine),
  BOMItem rows become negative OperationMaterial entries (ratio kept),
  materials without a BOMHeader would be raw (none in SET1);
  shelflifetype "MIN" on SET BOMHeaders is NOT modelled (semantics not
  confirmed in the dataset docs; unit unverified, same as MODEL).
"""
from __future__ import annotations

from datetime import timedelta

MIN_PER_DAY = 1440.0

DEVIATIONS = [
    "shelf life (BOMHeader.shelflifetype/shelflifefix, SET rows use "
    "type MIN) is not modelled; unit/semantics unverified",
    "same-product setup charged 0; no setup before the first lot of a "
    "period (as in the single-level mapping)",
    "dataset cost fields unused by the fixed objective; recomputed "
    "independently for reporting only",
    "periods are weekly; 1 period maps to 1 Brain day bucket",
    "BOM alternative ALT001 chosen where alternatives exist "
    "(bomalternative column); other alternatives dropped, counted",
    "intermediate lots carry the dataset's per-BOMHeader lot size and "
    "production time; sequence-dependent setups per machine kept",
    "zero-quantity demand rows dropped; demand outside periods dropped",
]


class MappingError(ValueError):
    pass


def _need(row, keys, where):
    for k in keys:
        if row.get(k) is None:
            raise MappingError(f"{where}: missing field {k!r} in {row}")
    return row


def build_multi(tables, inst):
    """-> (Factory, info). Raises MappingError on missing/odd data."""
    from brain_core.records.models import (
        Buffer, Calendar, Demand, Factory, Item, Location, Operation,
        OperationMaterial, OperationResource, Resource, SetupMatrix,
        SetupRule)
    pi = [r for r in tables["ProblemInstance"]
          if r["probleminstanceid"] == inst]
    if len(pi) != 1:
        raise MappingError(f"{inst}: ProblemInstance rows {len(pi)}")
    pi = _need(pi[0], ("planningbuckets", "planningstartdate",
                       "productionstages"), "ProblemInstance")
    if str(pi["planningbuckets"]).strip().upper() != "1 WEEK":
        raise MappingError(f"unsupported bucket {pi['planningbuckets']!r}")
    stages = int(pi["productionstages"])
    if stages < 2:
        raise MappingError(f"{inst}: productionstages {stages} < 2; use "
                           "the single-level adapter")
    start = pi["planningstartdate"]
    caps = [_need(r, ("machineid", "validitydateto", "validitydatefrom",
                      "capacity"), "Capacity")
            for r in tables["Capacity"] if r["probleminstanceid"] == inst]
    if not caps:
        raise MappingError(f"{inst}: no capacity rows")
    spans = {(c["validitydateto"] - start).days for c in caps}
    if len(spans) != 1:
        raise MappingError(f"{inst}: capacity spans differ {spans}")
    if any(c["validitydatefrom"] != start for c in caps):
        raise MappingError("capacity validity does not start at start")
    periods = spans.pop() // 7 + 1
    machines = sorted(c["machineid"] for c in caps)
    cap_per = {c["machineid"]: float(c["capacity"]) / periods
               for c in caps}
    cap_min_by_line = None
    if len(set(cap_per.values())) != 1:
        # F6 (main, opt-in cap_min_by_line): differing per-machine
        # capacities map onto per-line capacity; the scalar cap_min
        # stays as the max fallback (every machine carries its own
        # entry). Before F6 this case raised MappingError.
        cap_min_by_line = {m: cap_per[m] * MIN_PER_DAY
                           for m in machines}
    cap_min = max(cap_per.values()) * MIN_PER_DAY
    mats = sorted(r["materialid"] for r in tables["Material"]
                  if r["probleminstanceid"] == inst)
    headers = [r for r in tables["BOMHeader"]
               if r["probleminstanceid"] == inst]
    bom = {}
    for r in headers:
        _need(r, ("bomheaderid", "materialid", "machineid",
                  "productiontime"), "BOMHeader")
        if r["machineid"] not in machines:
            raise MappingError(f"{inst}: BOMHeader on unknown machine "
                               f"{r['machineid']}")
        bom[r["bomheaderid"]] = r
    consumed: dict = {}
    alt_dropped = 0
    by_header: dict = {}
    for r in tables["BOMItem"]:
        if r["probleminstanceid"] != inst:
            continue
        _need(r, ("bomheaderid", "bomalternative", "materialid",
                  "ratio"), "BOMItem")
        key = (r["bomheaderid"], r["bomalternative"])
        by_header.setdefault(key, []).append(r)
    for hid in bom:
        alts = sorted(k[1] for k in by_header if k[0] == hid)
        if not alts:
            continue
        keep = alts[0]
        alt_dropped += len(alts) - 1
        for r in by_header[(hid, keep)]:
            consumed.setdefault(hid, {})[r["materialid"]] = float(r["ratio"])
    produced = {bom[h]["materialid"] for h in bom}
    raw = sorted({m for cons in consumed.values() for m in cons}
                 - produced)
    for m in mats:
        if m not in produced and m not in raw:
            raise MappingError(f"{inst}: {m} neither produced nor consumed")
    rules_by_machine: dict = {mc: [] for mc in machines}
    for r in tables["SetupMatrix"]:
        if r["probleminstanceid"] != inst:
            continue
        _need(r, ("machineid", "materialidfrom", "materialidto",
                  "setuptime", "setupcost"), "SetupMatrix")
        if r["materialidfrom"] == r["materialidto"]:
            continue
        rules_by_machine[r["machineid"]].append(
            SetupRule(from_setup=r["materialidfrom"],
                      to_setup=r["materialidto"],
                      duration=timedelta(
                          minutes=float(r["setuptime"]) * MIN_PER_DAY),
                      cost=float(r["setupcost"])))
    dropped = {"zero": 0, "outside": 0}
    demands = []
    sim = sorted({r["simulationinstanceid"] for r in tables["Demand"]
                  if r["probleminstanceid"] == inst})
    if len(sim) != 1:
        raise MappingError(f"{inst}: simulation ids {sim}")
    for i, r in enumerate(x for x in tables["Demand"]
                          if x["probleminstanceid"] == inst):
        _need(r, ("materialid", "deliverydate", "quantity"), "Demand")
        if float(r["quantity"]) == 0:
            dropped["zero"] += 1
            continue
        dd = (r["deliverydate"] - start).days
        t = dd // 7 + 1 if dd >= 0 else 0
        if not (1 <= t <= periods):
            dropped["outside"] += 1
            continue
        demands.append(Demand(name=f"D{i}-{r['materialid']}-t{t}",
                              item=r["materialid"], location="PLANT",
                              due=start + timedelta(days=t),
                              quantity=float(r["quantity"])))
    fac = Factory(
        locations=[Location(name="PLANT", available_calendar="ALWAYS")],
        items=[Item(name=m, unit="PC") for m in mats],
        calendars=[Calendar(name="ALWAYS", default_value=1.0)],
        setup_matrices=[SetupMatrix(name=f"SM-{mc}",
                                    rules=rules_by_machine[mc])
                        for mc in machines],
        resources=[Resource(name=mc, location="PLANT",
                            setup_matrix=f"SM-{mc}") for mc in machines],
        operations=[Operation(
            name=f"MAKE-{bom[h]['materialid']}",
            item=bom[h]["materialid"], location="PLANT",
            duration_per=timedelta(
                minutes=float(bom[h]["productiontime"]) * MIN_PER_DAY),
            size_minimum=float(bom[h].get("lotsizemin") or 1.0),
            materials=[OperationMaterial(item=bom[h]["materialid"],
                                         quantity=1.0)]
            + [OperationMaterial(item=m, quantity=-q)
               for m, q in sorted(consumed.get(h, {}).items())],
            loads=[OperationResource(resource=bom[h]["machineid"],
                                     setup=bom[h]["materialid"])])
            for h in sorted(bom)],
        buffers=[Buffer(item=m, location="PLANT", onhand=0.0)
                 for m in mats],
        demands=demands)
    probs = fac.validate_references()
    if probs:
        raise MappingError("; ".join(probs))
    info = {"instance": inst, "horizon_start": start, "periods": periods,
            "cap_min_per_period": cap_min,
            "cap_min_by_line": cap_min_by_line, "machines": machines,
            "materials": mats, "produced": sorted(produced), "raw": raw,
            "alternatives_dropped": alt_dropped,
            "demand_lines": len(demands), "dropped": dropped,
            "demand_units": sum(d.quantity for d in demands),
            "deviations": DEVIATIONS}
    return fac, info
