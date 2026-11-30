"""END-TO-END PIPELINE TEST on a FULLY SYNTHETIC, INVENTED company ("Fiktiva Foods").

python benchmarks/synthetic_company_e2e.py OUT.json WORKDIR
EVERY NUMBER HERE IS INVENTED BY HAND. This is not real data, not a real plant, and
no result says anything about real performance. It exercises the pipeline stages
(CSV export -> ingest -> data report -> independent data check -> manifest -> rolling plan ->
validators -> cockpit -> explain -> copilot -> reschedule -> serving queue) and records the
status of each, failures included. The company is written as CSV by this script, NOT by the
repo's generator, so ingestion is exercised on a file set the engine did not write."""
import copy, csv, hashlib, json, os, platform, shutil, subprocess, sys, time, traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packages", "brain-core"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

LABEL = "SYNTHETIC (invented company; no real data, no real plant)"
START = datetime(2026, 11, 30)          # a Monday
CAP_MIN = 1440.0                        # minutes per line-day (24x7 calendar)
DAYS = 14
LINES = {"L1": "BEVERAGE", "L2": "BEVERAGE", "L3": "SAUCE", "L4": "SNACK"}
# family -> units per hour, item cost
FAM = {"BEVERAGE": (3000, 0.50), "SAUCE": (1500, 1.50), "SNACK": (1800, 1.10)}
# sku, family, setup state, units per demand total over 14 days, raw material usage per unit
SKUS = [
    ("COLA-330", "BEVERAGE", "BEVERAGE-C0", 520000, {"SYRUP": 0.05, "CO2": 0.01}),
    ("COLA-500", "BEVERAGE", "BEVERAGE-C0", 310000, {"SYRUP": 0.08, "CO2": 0.015}),
    ("LEMON-330", "BEVERAGE", "BEVERAGE-C1", 260000, {"SYRUP": 0.04, "CO2": 0.01}),
    ("TONIC-250", "BEVERAGE", "BEVERAGE-C2", 140000, {"SYRUP": 0.03, "CO2": 0.012}),
    ("TOMATO-SAUCE", "SAUCE", "SAUCE-C0", 150000, {"TOMATO": 0.30}),
    ("PESTO", "SAUCE", "SAUCE-C1", 60000, {"BASIL": 0.20, "OIL": 0.10}),
    ("BBQ-SAUCE", "SAUCE", "SAUCE-C0", 90000, {"TOMATO": 0.15, "SUGAR": 0.05}),
    ("CHIPS-SALT", "SNACK", "SNACK-C0", 330000, {"POTATO": 0.25, "OIL": 0.05}),
    ("CHIPS-PAPRIKA", "SNACK", "SNACK-C0", 190000, {"POTATO": 0.25, "OIL": 0.05}),
    ("PEANUT-MIX", "SNACK", "SNACK-C1", 80000, {"PEANUT": 0.40}),   # allergen state
]
RAWS = ["SYRUP", "CO2", "TOMATO", "BASIL", "OIL", "SUGAR", "POTATO", "PEANUT"]
ALLERGEN = {"SNACK-C1"}
STATES = sorted({s[2] for s in SKUS})
CROSS_CLASS_MIN, CROSS_FAMILY_MIN, ALLERGEN_MIN = 20, 60, 120
# scenario knob: share of the invented SNACK demand (1.0 = as first written, L4 near 99% before changeovers;
# 0.8 = a balanced variant). Both are invented numbers.
WINDOW = int(os.environ.get('SYN_WINDOW', '7'))   # window = freeze; 7 -> 2 windows, 14 -> 1 window (sees all demand)
SNACK_SCALE = float(os.environ.get('SYN_SNACK_SCALE', '1.0'))


def chg(a, b):
    if a == b:
        return 0
    if a in ALLERGEN or b in ALLERGEN:
        return ALLERGEN_MIN
    return CROSS_FAMILY_MIN if a.split("-")[0] != b.split("-")[0] else CROSS_CLASS_MIN


def demand_rows():
    """Order lines: each SKU split in 3 or 4 lines on explicit due days (day index, share)."""
    plan = {"COLA-330": [(3, .2), (6, .2), (9, .3), (12, .3)], "COLA-500": [(4, .3), (8, .4), (13, .3)],
            "LEMON-330": [(5, .5), (11, .5)], "TONIC-250": [(7, 1.0)],
            "TOMATO-SAUCE": [(4, .4), (10, .6)], "PESTO": [(6, 1.0)], "BBQ-SAUCE": [(9, .5), (13, .5)],
            "CHIPS-SALT": [(2, .2), (6, .3), (10, .3), (13, .2)], "CHIPS-PAPRIKA": [(5, .5), (12, .5)],
            "PEANUT-MIX": [(8, 1.0)]}
    rows = []
    for sku, fam, st, total, _ in SKUS:
        for j, (day, share) in enumerate(plan[sku]):
            q = round(total * (SNACK_SCALE if fam == 'SNACK' else 1.0) * share / 100.0) * 100
            rows.append([f"ORD-{sku}-{j}", sku, (START + timedelta(days=day + 1)).isoformat(timespec="seconds"),
                         q, "PLANT-FIK", 1 + (j % 3), ""])
    return rows


def write_company(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    def w(name, header, rows):
        with open(d / name, "w", newline="") as f:
            cw = csv.writer(f); cw.writerow(header); cw.writerows(rows)
    w("locations.csv", ["name", "description", "available_calendar"], [["PLANT-FIK", "Fiktiva Foods, invented", "24x7"]])
    w("calendars.csv", ["name", "default_value"], [["24x7", 1]])
    w("calendarbuckets.csv", ["calendar", "start", "end", "value"], [])
    w("items.csv", ["name", "description", "cost"],
      [[r, "raw material (invented)", 0] for r in RAWS] + [[s[0], f"{s[1]} finished good (invented)", FAM[s[1]][1]] for s in SKUS])
    w("resources.csv", ["name", "location", "maximum", "efficiency", "setupmatrix", "maximum_calendar"],
      [[l, "PLANT-FIK", 1, 1, "CHG-STD", "24x7"] for l in LINES])
    w("setuprules.csv", ["matrix", "fromsetup", "tosetup", "duration_min", "cost"],
      [["CHG-STD", a, b, chg(a, b), chg(a, b) * 0.5] for a in STATES for b in STATES if a != b])
    w("operations.csv", ["name", "item", "location", "duration_min", "duration_per_min", "size_minimum", "cost"],
      [[f"MAKE-{s[0]}", s[0], "PLANT-FIK", 0, 60.0 / FAM[s[1]][0], 1, 0] for s in SKUS])
    w("operationloads.csv", ["operation", "resource", "quantity", "setup"],
      [[f"MAKE-{s[0]}", l, 1, s[2]] for s in SKUS for l, f in LINES.items() if f == s[1]])
    w("operationmaterials.csv", ["operation", "item", "quantity"],
      [[f"MAKE-{s[0]}", s[0], 1] for s in SKUS] + [[f"MAKE-{s[0]}", r, -q * 1.02] for s in SKUS for r, q in s[4].items()])
    w("buffers.csv", ["item", "location", "onhand", "minimum", "maximum"],
      [[s[0], "PLANT-FIK", 0, 0, ""] for s in SKUS])
    w("demands.csv", ["name", "item", "due", "quantity", "location", "priority", "unit"], demand_rows())


def sha_dir(d: Path):
    h = hashlib.sha256()
    for p in sorted(d.glob("*.csv")):
        h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()


def raw_check(fac_dir, assignments, days):
    """Independent of the engine: reads the CSV files only. Capacity per line-day INCLUDING sequence
    changeovers (matrix from setuprules.csv), and per-SKU cumulative production vs demand by due day."""
    rd = lambda n: list(csv.DictReader(open(Path(fac_dir) / n)))
    rate = {r["item"]: 1.0 / float(r["duration_per_min"]) for r in rd("operations.csv")}
    rule = {(r["fromsetup"], r["tosetup"]): float(r["duration_min"]) for r in rd("setuprules.csv")}
    state = {r["operation"].replace("MAKE-", ""): r["setup"] for r in rd("operationloads.csv")}
    dem = {}
    for r in rd("demands.csv"):
        dd = (datetime.fromisoformat(r["due"]) - START).days - 1
        dem.setdefault(r["item"], []).append((dd, float(r["quantity"])))
    by = {}
    for a in assignments:
        by.setdefault((a["line"], a["day"]), []).append(a)
    problems, over = [], 0
    used_by = {}
    for (line, day), lots in by.items():
        lots.sort(key=lambda a: a["seq_pos"]); used, prev = 0.0, None
        for a in lots:
            used += a["qty"] / rate[a["sku"]]
            if prev is not None and state[prev] != state[a["sku"]]:
                used += rule[(state[prev], state[a["sku"]])]
            prev = a["sku"]
        used_by[(line, day)] = used
        if used > CAP_MIN + 1e-6:
            over += 1; problems.append(f"{line} day {day}: {used:.1f} min > {CAP_MIN}")
    prod = {}
    for a in assignments:
        prod.setdefault(a["sku"], []).append((a["day"], a["qty"]))
    short_units = 0.0
    late_at_due = []
    for sku, ds in dem.items():
        for dd, q in ds:
            cum_d = sum(x for d2, x in ds if d2 <= dd)
            cum_p = sum(x for d2, x in prod.get(sku, []) if d2 <= dd)
        for dd, q in ds:   # cumulative lateness at each order's due day (end of day dd)
            cum_d = sum(x for d2, x in ds if d2 <= dd)
            cum_p = sum(x for d2, x in prod.get(sku, []) if d2 <= dd)
            if cum_d > cum_p + 1e-6:
                late_at_due.append({"sku": sku, "due_day": dd, "short_units": round(cum_d - cum_p)})
        tot_d = sum(x for _, x in ds); tot_p = sum(x for _, x in prod.get(sku, []))
        short_units += max(0.0, tot_d - tot_p)
    util = {}
    for (line, day), u in used_by.items():
        util.setdefault(line, {})[day] = round(u)
    return {"late_at_due_day_cumulative": late_at_due, "used_minutes_by_line_day": util,
            "over_capacity_line_days": over, "problems": problems[:10], "unproduced_units_total": short_units,
            "demand_units": {k: sum(x for _, x in v) for k, v in dem.items()},
            "produced_units": {k: sum(x for _, x in v) for k, v in prod.items()}}


def stage(rec, name, fn):
    t0 = time.perf_counter()
    try:
        out = fn()
        rec[name] = {"ok": True, "wall_s": round(time.perf_counter() - t0, 2), **(out or {})}
    except Exception as e:  # failure is a result, recorded
        rec[name] = {"ok": False, "wall_s": round(time.perf_counter() - t0, 2),
                     "error": f"{type(e).__name__}: {e}"[:400], "trace": traceback.format_exc()[-600:]}
        print("STAGE FAILED", name, rec[name]["error"])
    print("STAGE", name, json.dumps({k: v for k, v in rec[name].items() if k != "trace"}, default=str)[:900])
    return rec[name]


def main(out, work):
    from brain_core.ingest.csv_io import load_csvs
    from brain_core.ingest.data_report import build_data_error_report
    from brain_core.guards.independent_data import raw_sku_data
    from brain_core.guards.manifest import Manifest, stamp, observed_environment
    from brain_core.rolling.two_level import solve_rolling, validate_window_plan, DEFAULT_WEIGHTS, linking_m_version
    from brain_core.cockpit.api import plan_to_dict, late_order_report
    from brain_core.explain.why import explain_plan
    from brain_core.copilot.qa import answer
    from brain_core.reschedule.local import machine_down, rush_order
    from brain_core.records.models import Demand
    work = Path(work); d = work / "fiktiva"
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rec = {"label": LABEL, "sha": sha, "utc": datetime.now(timezone.utc).isoformat(), "machine": platform.node(),
           "cpus": os.cpu_count(), "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "versions": observed_environment(), "linking_m": linking_m_version(),
           "weights": {"setup": DEFAULT_WEIGHTS.setup, "late": DEFAULT_WEIGHTS.late, "early": DEFAULT_WEIGHTS.early},
           "scenario": {"snack_scale": SNACK_SCALE},
           "class": {"lines": len(LINES), "skus": len(SKUS), "days": DAYS, "window": WINDOW, "freeze": WINDOW, "windows": DAYS // WINDOW,
                     "cap_min": CAP_MIN, "bucket_limit_s": 60, "seq_limit_s": 10}}
    ctx = {}

    def s0():
        write_company(d); ctx["sha_dir"] = sha_dir(d)
        tot_min = sum(sum(r[3] for r in demand_rows() if r[1] == s[0]) / (FAM[s[1]][0] / 60.0) for s in SKUS)
        cap = len(LINES) * DAYS * CAP_MIN
        return {"files": sorted(p.name for p in d.glob("*.csv")), "dir_sha256": ctx["sha_dir"],
                "demand_lines": len(demand_rows()), "work_minutes_before_changeovers": round(tot_min),
                "capacity_minutes": cap, "utilisation_before_changeovers": round(tot_min / cap, 3)}
    stage(rec, "S0_company_csv_export", s0)

    def s1():
        rep = load_csvs(d); ctx["rep"] = rep
        sev = {}
        for f in rep.findings:
            sev[f.severity] = sev.get(f.severity, 0) + 1
        return {"factory_built": rep.factory is not None, "rows_read": rep.rows_read, "rows_kept": rep.rows_kept,
                "score": rep.score, "findings_by_severity": sev,
                "findings": [f"{f.severity}/{f.code}/{f.table}/{f.row}: {f.detail}"[:160] for f in rep.findings[:15]]}
    stage(rec, "S1_ingest_clean", s1)
    rep = ctx.get("rep")
    if not rep or rep.factory is None:
        json.dump(rec, open(out, "w"), indent=1, default=str); return 1
    fac = rep.factory

    def s2():  # negative test on a COPY with 3 planted faults: findings must catch each, rows dropped, nothing silent
        bad = work / "fiktiva_bad"; shutil.rmtree(bad, ignore_errors=True); shutil.copytree(d, bad)
        rows = list(csv.reader(open(bad / "demands.csv")))
        n0 = len(rows) - 1
        rows.append(["ORD-BAD-1", "NO-SUCH-SKU", "2026-12-05T00:00:00", "1000", "PLANT-FIK", "1", ""])
        rows.append(["ORD-BAD-2", "COLA-330", "not-a-date", "1000", "PLANT-FIK", "1", ""])
        rows.append(["ORD-BAD-3", "COLA-330", "2026-12-05T00:00:00", "-500", "PLANT-FIK", "1", ""])
        csv.writer(open(bad / "demands.csv", "w", newline="")).writerows(rows)
        r2 = load_csvs(bad)
        dr = build_data_error_report(r2, bad)
        names = [e.message for e in dr.entries]
        return {"planted_faults": 3, "findings": len(r2.findings), "score": r2.score,
                "demand_rows_kept": len(r2.factory.demands) if r2.factory else None, "demand_rows_clean": n0,
                "all_three_caught": len(r2.findings) >= 3 and (len(r2.factory.demands) == n0 if r2.factory else False),
                "report_entries": [e.get("code") for e in dr.to_dict()["entries"]][:10],
                "report_unattributed": dr.unattributed, "report_method": [e.method for e in dr.entries][:10]}
    stage(rec, "S2_ingest_faults_and_data_error_report", s2)

    def s3():  # independent data check: recompute utilisation from raw records, compare with the CSV-side number
        sku = raw_sku_data(fac)
        dem_min = 0.0
        for dm in fac.demands:
            dem_min += dm.quantity / (sku[dm.item][0])
        return {"skus_with_rate": len(sku), "demand_work_minutes_from_factory": round(dem_min),
                "equals_csv_side": abs(dem_min - rec["S0_company_csv_export"]["work_minutes_before_changeovers"]) < 5,
                "lines_eligible": {k: v[1] for k, v in sorted(sku.items())}}
    stage(rec, "S3_independent_data_check", s3)

    def s4():
        m = Manifest(declared={"dataset": "fiktiva-foods", "synthetic": True, "dir_sha256": ctx["sha_dir"],
                               "days": DAYS, "cap_min": CAP_MIN, "weights": rec["weights"]})
        row = stamp({"x": 1}, m)
        return {"manifest_hash": m.hash(), "stamped_row_keys": sorted(row)}
    stage(rec, "S4_manifest", s4)

    def s5():
        t0 = time.perf_counter()
        res = solve_rolling(fac, START, window_days=WINDOW, freeze_days=WINDOW, n_windows=DAYS // WINDOW, cap_min=CAP_MIN,
                            bucket_time_s=60.0, seq_time_s=10.0)
        ctx["res"] = res
        ws = [{"bucket_status": w.bucket.status if w.bucket else None, "mip_gap": w.bucket.mip_gap if w.bucket else None,
               "objective": w.bucket.objective if w.bucket else None, "seq_status": w.seq_status,
               "problems": w.problems[:5]} for w in res.windows]
        return {"windows": ws, "days": res.days, "lots": len(res.assignments), "engine_problems": list(res.problems)[:20],
                "kpis": res.kpis}
    stage(rec, "S5_rolling_plan", s5)
    res = ctx.get("res")
    if res is None:
        json.dump(rec, open(out, "w"), indent=1, default=str); return 1

    def s6():
        asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in res.assignments]
        raw = raw_check(d, asg, res.days); ctx['raw'] = raw
        per = []
        for i, w in enumerate(res.windows[:1]):   # window 0 only: later windows need carried inventory, which this
            p, k = validate_window_plan(fac, w, CAP_MIN, day0=0)   # script does not pass; the rolling driver's own
            per.append({"window": i, "validator_problems": p[:5], "kpis": k})   # check is res.problems (S5)
        return {"raw_checker_reads_csv_only": raw, "engine_validator_per_window": per,
                "engine_backlog_units_end": res.kpis.get("backlog_units_end"),
                "raw_unproduced_equals_engine_backlog": abs(raw["unproduced_units_total"] - (res.kpis.get("backlog_units_end") or 0)) < 1.0}
    stage(rec, "S6_independent_validation", s6)

    w0 = res.windows[0]
    from brain_core.rolling.two_level import WindowPlan
    full = WindowPlan(res.horizon_start, res.days, list(res.assignments), None, "frozen")   # the WHOLE rolling result
    import re
    from brain_core.explain.why import explain_late

    def s7():   # cockpit: whole rolling result vs window 0 alone
        pf = plan_to_dict(fac, full, CAP_MIN); lf = late_order_report(fac, full, CAP_MIN)
        p0 = plan_to_dict(fac, w0, CAP_MIN); l0 = late_order_report(fac, w0, CAP_MIN)
        raw = ctx["raw"]["late_at_due_day_cumulative"]
        # the cockpit reports the FIRST late day per SKU; compare the set of late SKUs with the CSV-only checker
        raw_skus = sorted({r["sku"] for r in raw})
        return {"full_result": {"days": pf["days"], "lots": len(pf["assignments"]), "plan_problems": pf.get("problems"),
                                "late_skus": lf["total_late_skus"], "late_sku_names": sorted(x["sku"] for x in lf["late_skus"]),
                                "backlog_units_end": lf["backlog_units_end"]},
                "window0_only": {"days": p0["days"], "lots": len(p0["assignments"]), "late_skus": l0["total_late_skus"],
                                 "late_sku_names": sorted(x["sku"] for x in l0["late_skus"]),
                                 "backlog_units_end": l0["backlog_units_end"]},
                "csv_only_checker_late_skus": raw_skus,
                "full_result_late_skus_equal_checker": sorted(x["sku"] for x in lf["late_skus"]) == raw_skus}
    stage(rec, "S7_cockpit_full_result_vs_window0", s7)

    def s8():   # explain and copilot read the WHOLE rolling result
        ex = explain_plan(fac, full, CAP_MIN)
        qs = ["why is COLA-330 late?", "how much of COLA-330 is late?", "which lines are full?", "how many changeovers?",
              "when is ORD-PESTO-0 produced?", "what if L3 is down on day 2?", "what is the weather?"]
        ans = []
        for q in qs:
            a = answer(q, fac, res, CAP_MIN)
            ans.append({"q": q, "intent": a.intent, "text": a.text[:200]})
        w0a = answer("why is COLA-330 late?", fac, w0, CAP_MIN)
        el = explain_late(fac, full, CAP_MIN)
        el_units = sum(float(re.search(r"- (\d+) late", l).group(1)) for l in el)
        raw = ctx["raw"]["late_at_due_day_cumulative"]
        return {"explain_lines": len(ex), "copilot_on_full_result": ans,
                "copilot_on_window0_alone": {"intent": w0a.intent, "scope_refused": bool(w0a.evidence.get("scope_refused")),
                                             "text": w0a.text[:200]} if w0.days < res.days else "n/a (window 0 is the whole horizon)",
                "explain_late_lines": len(el), "explain_late_short_units": el_units,
                "csv_only_checker_lines": len(raw), "csv_only_checker_short_units": sum(r["short_units"] for r in raw),
                "explain_equals_checker": len(el) == len(raw) and abs(el_units - sum(r["short_units"] for r in raw)) < 1.0}
    stage(rec, "S8_explain_and_copilot_full_result", s8)

    def s9():   # reschedule on the WHOLE rolling result (14 days), not one window
        out9 = {}
        r = machine_down(fac, full, "L1", 2, 4, CAP_MIN, seq_time_s=10.0, absorb_back=1)
        out9["machine_down_L1_days_2_to_4"] = {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)[:200])
                                              for k, v in vars(r).items() if k not in ("plan",)}
        o = Demand(name="RUSH-1", item="PESTO", location="PLANT-FIK", due=START + timedelta(days=4), quantity=20000, priority=1)
        r2 = rush_order(fac, full, o, CAP_MIN, seq_time_s=10.0)
        out9["rush_PESTO_20000_due_day3"] = {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)[:200])
                                             for k, v in vars(r2).items() if k not in ("plan",)}
        out9["base_horizon_days"] = full.days
        return out9
    stage(rec, "S9_reschedule_full_result", s9)

    def s10():
        from serving.job_queue import JobQueue
        from serving import worker as wk
        q = JobQueue("sqlite", ":memory:")
        spec = {"seed": 1, "n_lines": 3, "n_skus": 12, "days": 7, "window_days": 7, "freeze_days": 7, "n_windows": 1,
                "bucket_time_s": 20.0, "seq_time_s": 5.0}
        jid = q.submit(spec)
        wk.serve(q, once=True)
        j = q.get(jid)
        return {"note": "queue path runs the repo's own seeded generator from a spec, NOT Fiktiva Foods",
                "accepted_spec_keys": sorted(wk.SPEC_KEYS), "can_submit_csv_company": False,
                "spec_validation_problems": wk.validate_spec(spec), "job_status": j["status"],
                "result_keys": sorted((j["result"] or {}).keys())[:12],
                "result_problems": (j["result"] or {}).get("problems")}
    stage(rec, "S10_serving_queue", s10)

    json.dump(rec, open(out, "w"), indent=1, default=str)
    fails = [k for k, v in rec.items() if isinstance(v, dict) and v.get("ok") is False]
    print("FAILED STAGES:", fails)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
