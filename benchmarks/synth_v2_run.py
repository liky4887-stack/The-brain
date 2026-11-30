"""SYNTHETIC end-to-end v2 runner ("Nordvik Metalworks", invented). No real data.

python benchmarks/synth_v2_run.py OUTDIR LABEL SEED UTIL [--calendar weekday] [--onhand N] [--window 7|14] [--paths]

Records: solver statuses (HiGHS bucket MIP and CP-SAT day models, taken by wrapping the solver calls
without changing them), bounds and gaps, the plan CSV, the independent audit, explain/cockpit/reschedule
results, and sha256 of every artifact. --paths also runs the other applicable solver paths (job-shop
CP-SAT, single-machine CP-SAT vs exhaustive, lot-sizing CP-SAT vs DP, roster, coupled HiGHS + CG).
Nothing here changes a model, weight, tolerance or default."""
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "packages", "brain-core"))
sys.path.insert(0, os.path.join(HERE, ".."))
import benchmarks.synth_v2_gen as G  # noqa: E402
from benchmarks.synth_v2_audit import audit  # noqa: E402

CALLS = {"highs": [], "cpsat": []}


def classify_highs(msg, objective, gap):
    m = (msg or "").lower()
    if objective is not None and "optimal" in m and "time limit" not in m and "node limit" not in m:
        return "OPTIMAL"
    if objective is not None:
        return "FEASIBLE"  # incumbent at a limit: not proven optimal
    if "infeasible" in m:
        return "INFEASIBLE"
    if "time limit" in m or "node limit" in m:
        return "TIME_LIMIT"  # limit reached with no incumbent
    return "UNKNOWN"


def classify_cpsat(name):
    return {"OPTIMAL": "OPTIMAL", "FEASIBLE": "FEASIBLE", "INFEASIBLE": "INFEASIBLE", "UNKNOWN": "UNKNOWN",
            "MODEL_INVALID": "ERROR"}.get(name, name)


def instrument():
    """Wrap the solver entry points to RECORD status/bound/gap. Pass-through: results are returned unchanged."""
    from ortools.sat.python import cp_model
    from brain_core.solvers import highs_mip
    from brain_core.rolling import two_level
    orig_solve = cp_model.CpSolver.solve

    def solve(self, model, *a, **k):
        t0 = time.perf_counter()
        st = orig_solve(self, model, *a, **k)
        name = self.status_name(st)
        rec = {"status_raw": name, "status": classify_cpsat(name), "wall_s": round(time.perf_counter() - t0, 3),
               "vars": len(model.proto.variables), "constraints": len(model.proto.constraints)}
        if st in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            rec["objective"] = self.objective_value
            rec["best_bound"] = self.best_objective_bound
        CALLS["cpsat"].append(rec)
        return st
    cp_model.CpSolver.solve = solve
    orig_mip = highs_mip.solve_mip

    def solve_mip(mip, *a, **k):
        t0 = time.perf_counter()
        r = orig_mip(mip, *a, **k)
        CALLS["highs"].append({"status_raw": str(r["status"])[:120],
                               "status": classify_highs(str(r["status"]), r["objective"], r.get("gap")),
                               "objective": r["objective"], "mip_gap": r.get("gap"), "dual_bound": r.get("dual_bound"),
                               "nodes": r.get("node_count"), "wall_s": round(time.perf_counter() - t0, 3),
                               "vars": len(mip.c), "rows": int(mip.A.shape[0]), "binaries": int(mip.integrality.sum()),
                               "time_limit_s": k.get("time_limit_s", a[0] if a else None)})
        return r
    highs_mip.solve_mip = solve_mip
    if hasattr(two_level, "solve_mip"):
        two_level.solve_mip = solve_mip


def stage(rec, name, fn):
    t0 = time.perf_counter()
    try:
        out = fn()
        rec[name] = {"ok": True, "wall_s": round(time.perf_counter() - t0, 2), **(out or {})}
    except Exception as e:  # a failure is a result, recorded in full
        rec[name] = {"ok": False, "wall_s": round(time.perf_counter() - t0, 2),
                     "error": f"{type(e).__name__}: {e}"[:500], "trace": traceback.format_exc()[-900:]}
        print("STAGE FAILED", name, rec[name]["error"], flush=True)
    print("STAGE", name, json.dumps({k: v for k, v in rec[name].items() if k not in ("trace",)}, default=str)[:700],
          flush=True)
    return rec[name]


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_plan_csv(path, res):
    rows = [[a.line, a.day, a.sku, repr(a.qty), a.seq_pos, repr(a.chg_from_prev_min)] for a in res.assignments]
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    with open(path, "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["line", "day", "sku", "qty", "seq_pos", "chg_from_prev_min"])
        w.writerows(rows)


def read_plan_csv(path):
    return [{"line": r["line"], "day": int(r["day"]), "sku": r["sku"], "qty": float(r["qty"]),
             "seq_pos": int(r["seq_pos"]), "chg": float(r["chg_from_prev_min"])} for r in csv.DictReader(open(path))]


def main(out, label, seed, util, calendar="24x7", onhand=0, window=7, paths=False):
    from brain_core.ingest.csv_io import load_csvs
    from brain_core.ingest.data_report import build_data_error_report
    from brain_core.guards.independent_data import raw_sku_data
    from brain_core.guards.manifest import Manifest, stamp, observed_environment
    from brain_core.guards.weights_guard import require_comparable
    from brain_core.rolling.two_level import (solve_rolling, validate_window_plan, DEFAULT_WEIGHTS, linking_m_version,
                                              WindowPlan, BUCKET_NODE_LIMIT)
    from brain_core.cockpit.api import plan_to_dict, late_order_report
    from brain_core.explain.why import explain_plan, explain_late
    from brain_core.copilot.qa import answer
    from brain_core.reschedule.local import machine_down, rush_order
    from brain_core.records.models import Demand
    instrument()
    out = Path(out) / label
    shutil.rmtree(out, ignore_errors=True)
    d = out / "input"
    out.mkdir(parents=True)
    sha = os.environ.get("GITHUB_SHA") or subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    weights = {"setup": DEFAULT_WEIGHTS.setup, "late": DEFAULT_WEIGHTS.late, "early": DEFAULT_WEIGHTS.early}
    rec = {"label": G.LABEL, "scenario": label, "sha": sha, "utc": datetime.now(timezone.utc).isoformat(),
           "machine": platform.node(), "cpus": os.cpu_count(), "concurrency_note": os.environ.get("CONCURRENCY_NOTE", ""),
           "versions": observed_environment(), "linking_m": linking_m_version(), "weights": weights,
           "command": " ".join(sys.argv),
           "env": {k: os.environ.get(k) for k in ("BRAIN_LINKING_M", "PYTHONPATH", "GITHUB_SHA", "GITHUB_RUN_ID")},
           "class": {"seed": seed, "util_target": util, "calendar": calendar, "onhand": onhand, "lines": len(G.LINES),
                     "skus": len(G.SKUS), "days": G.DAYS, "window": window, "freeze": window, "windows": G.DAYS // window,
                     "cap_min": G.CAP_MIN, "bucket_limit_s": 60, "seq_limit_s": 10, "bucket_node_limit": BUCKET_NODE_LIMIT}}
    ctx = {}

    def s0():
        ctx["dir_sha"] = G.write_company(d, seed, util, calendar, onhand)
        (out / "DATA-DICTIONARY.md").write_text(G.data_dictionary_md())
        return {"dir_sha256": ctx["dir_sha"], "file_sha256": G.file_hashes(d),
                "demand_lines": len(G.demand_rows(seed, util))}
    stage(rec, "S0_company_csv", s0)

    def s1():
        rep = load_csvs(d)
        ctx["rep"] = rep
        sev = {}
        for f in rep.findings:
            sev[f.severity] = sev.get(f.severity, 0) + 1
        return {"factory_built": rep.factory is not None, "rows_read": rep.rows_read, "rows_kept": rep.rows_kept,
                "score": rep.score, "findings_by_severity": sev, "findings": [f"{f.severity}/{f.code}/{f.table}: {f.detail}"[:160] for f in rep.findings[:15]]}
    stage(rec, "S1_ingest", s1)
    rep = ctx.get("rep")
    if not rep or rep.factory is None:
        json.dump(rec, open(out / "run.json", "w"), indent=1, default=str)
        return 1
    fac = rep.factory

    def s2():  # planted faults on a copy
        bad = out / "input_bad"
        shutil.copytree(d, bad)
        rows = list(csv.reader(open(bad / "demands.csv")))
        n0 = len(rows) - 1
        rows += [["ORD-BAD-1", "NO-SUCH-SKU", "2026-12-05T00:00:00", "1000", G.PLANT, "1", ""],
                 ["ORD-BAD-2", "SHAFT-20", "not-a-date", "1000", G.PLANT, "1", ""],
                 ["ORD-BAD-3", "SHAFT-20", "2026-12-05T00:00:00", "-500", G.PLANT, "1", ""]]
        csv.writer(open(bad / "demands.csv", "w", newline=""), lineterminator="\n").writerows(rows)
        r2 = load_csvs(bad)
        dr = build_data_error_report(r2, bad)
        shutil.rmtree(bad)
        return {"planted_faults": 3, "findings": len(r2.findings), "demand_rows_clean": n0,
                "demand_rows_kept": len(r2.factory.demands) if r2.factory else None,
                "all_three_caught": len(r2.findings) >= 3 and bool(r2.factory) and len(r2.factory.demands) == n0,
                "report_unattributed": dr.unattributed}
    stage(rec, "S2_fault_injection", s2)

    def s3():  # recompute total work minutes from raw CSV with stdlib, compare with repo-side factory data
        rate = {r["item"]: 1.0 / float(r["duration_per_min"]) for r in csv.DictReader(open(d / "operations.csv"))}
        csv_min = sum(float(r["quantity"]) / rate[r["item"]] for r in csv.DictReader(open(d / "demands.csv")))
        sku = raw_sku_data(fac)
        fac_min = sum(dm.quantity / sku[dm.item][0] for dm in fac.demands)
        cap = len(G.LINES) * G.DAYS * G.CAP_MIN
        return {"demand_work_minutes_csv": round(csv_min, 1), "demand_work_minutes_factory": round(fac_min, 1),
                "equal": abs(csv_min - fac_min) < 1.0, "capacity_minutes": cap, "note_util": "target util is per family; this total is over all lines",
                "utilisation_before_changeovers": round(csv_min / cap, 4), "target_util": util}
    stage(rec, "S3_independent_data_check", s3)

    def s4():
        m = Manifest(declared={"dataset": "nordvik-synthetic", "synthetic": True, "dir_sha256": ctx["dir_sha"],
                               "days": G.DAYS, "cap_min": G.CAP_MIN, "weights": weights, "seed": seed})
        verdict = require_comparable({"weights": weights}, {"weights": dict(weights)}, "synth_v2 self")
        return {"manifest_hash": m.hash(), "weights_guard_verdict": verdict, "stamped_keys": sorted(stamp({"x": 1}, m))}
    stage(rec, "S4_manifest_and_guards", s4)

    def s5():
        t0 = time.perf_counter()
        res = solve_rolling(fac, G.START, window_days=window, freeze_days=window, n_windows=G.DAYS // window,
                            cap_min=G.CAP_MIN, bucket_time_s=60.0, seq_time_s=10.0)
        ctx["res"] = res
        ctx["wall"] = time.perf_counter() - t0
        write_plan_csv(out / "plan.csv", res)
        ws = [{"bucket_status_raw": (w.bucket.status if w.bucket else None)[:100] if w.bucket else None,
               "bucket_objective": w.bucket.objective if w.bucket else None,
               "bucket_mip_gap": w.bucket.mip_gap if w.bucket else None, "seq_status": w.seq_status,
               "problems": w.problems[:5]} for w in res.windows]
        return {"windows": ws, "lots": len(res.assignments), "engine_problems": list(res.problems)[:20], "kpis": res.kpis,
                "restricted_days": res.kpis.get("restricted_days", []), "total_wall_s": round(ctx["wall"], 2)}
    stage(rec, "S5_rolling_plan", s5)
    res = ctx.get("res")
    if res is None:
        rec["solver_calls"] = CALLS
        json.dump(rec, open(out / "run.json", "w"), indent=1, default=str)
        return 1
    rec["solver_calls"] = CALLS  # live reference, summarised again at the end
    # classify the solver outcomes of the plan run
    hs = [c for c in CALLS["highs"]]
    cs = [c for c in CALLS["cpsat"]]
    cnt = lambda xs: {k: sum(1 for x in xs if x["status"] == k) for k in sorted({x["status"] for x in xs})}
    rec["S5_solver_status_summary"] = {"highs_mip_calls": len(hs), "highs_status_counts": cnt(hs),
                                       "highs_max_gap": max([c["mip_gap"] for c in hs if c.get("mip_gap") is not None] or [None]) if any(c.get("mip_gap") is not None for c in hs) else None,
                                       "cpsat_calls": len(cs), "cpsat_status_counts": cnt(cs),
                                       "cpsat_unknown_or_infeasible": [c for c in cs if c["status"] in ("UNKNOWN", "INFEASIBLE", "ERROR")][:10],
                                       "claim_rule": "FEASIBLE = incumbent without proof (limit or gap>0); only OPTIMAL is proven. "
                                                     "UNKNOWN is never reported as infeasible."}
    print("SOLVER STATUS", json.dumps(rec["S5_solver_status_summary"], default=str)[:600], flush=True)

    def s6():
        lots = read_plan_csv(out / "plan.csv")
        a = audit(d, lots, G.START, G.DAYS, G.CAP_MIN, (weights["setup"], weights["late"], weights["early"]))
        (out / "audit.json").write_text(json.dumps(a, indent=1, default=str))
        full = WindowPlan(res.horizon_start, res.days, list(res.assignments), None, "frozen")
        vp, vk = validate_window_plan(fac, full, G.CAP_MIN)
        k = res.kpis
        eq = lambda x, y: abs((x or 0) - (y or 0)) <= 1e-6 * max(1.0, abs(x or 0), abs(y or 0)) + 1e-6
        cmp_ = {"proxy_cost": [a["proxy_objective"], k.get("proxy_cost")], "setups": [a["setups"], k.get("setups")],
                "changeover_minutes": [a["changeover_minutes"], k.get("changeover_minutes")],
                "backlog_unit_days": [a["backlog_unit_days"], k.get("backlog_unit_days")],
                "early_unit_days": [a["early_unit_days"], k.get("early_unit_days")],
                "backlog_units_end": [a["backlog_units_end"], k.get("backlog_units_end")]}
        return {"audit_summary": {x: a[x] for x in ("lots", "over_capacity_line_days", "ineligible_lots", "setups", "changeover_minutes",
                                                    "backlog_unit_days", "early_unit_days", "backlog_units_end", "proxy_objective",
                                                    "late_order_lines_count", "line_utilisation_mean")},
                "engine_validator_problems": vp[:10], "audit_vs_engine_kpis": {x: {"audit": v[0], "engine": v[1], "equal": eq(*v)} for x, v in cmp_.items()},
                "all_equal": all(eq(*v) for v in cmp_.values()), "probes": {x: a[x] for x in ("calendar_probe", "bom_probe", "onhand_probe")},
                "note": "bucket-level MIP objective (S5) is a different quantity than the plan-level proxy objective here; never compared."}
    stage(rec, "S6_independent_audit", s6)
    full = WindowPlan(res.horizon_start, res.days, list(res.assignments), None, "frozen")

    def s7():
        pf = plan_to_dict(fac, full, G.CAP_MIN)
        lf = late_order_report(fac, full, G.CAP_MIN)
        a = json.load(open(out / "audit.json"))
        raw_skus = sorted({r["sku"] for r in a["late_order_lines"]})
        ex = explain_plan(fac, full, G.CAP_MIN)
        el = explain_late(fac, full, G.CAP_MIN)
        import re
        el_units = sum(float(re.search(r"- (\d+) late", l).group(1)) for l in el)
        chk_units = sum(r["short_units"] for r in a["late_order_lines"])
        ex_by = {re.search(r"\((ORD-[^)]+)\)", l).group(1): float(re.search(r"- (\d+) late", l).group(1)) for l in el}
        au_by = {r["order"]: r["short_units"] for r in a["late_order_lines"]}
        both = sorted(set(ex_by) & set(au_by))
        per_line = {"lines_explain": len(ex_by), "lines_audit": len(au_by), "same_order_set": set(ex_by) == set(au_by),
                    "only_in_explain": sorted(set(ex_by) - set(au_by)), "only_in_audit": sorted(set(au_by) - set(ex_by)),
                    "lines_equal_after_whole_unit_rounding": sum(1 for k in both if ex_by[k] == round(au_by[k])),
                    "max_abs_diff_unrounded": max([abs(ex_by[k] - au_by[k]) for k in both] or [0.0]),
                    "total_diff_unrounded": el_units - chk_units}
        top = G.SKUS[0][0]
        qs = [f"why is {top} late?", "which lines are full?", "how many changeovers?", "what if CNC1 is down on day 2?", "what is the weather?"]
        ans = [{"q": q, "intent": (x := answer(q, fac, res, G.CAP_MIN)).intent, "text": x.text[:160]} for q in qs]
        return {"cockpit_late_skus": lf["total_late_skus"], "cockpit_late_sku_names": sorted(x["sku"] for x in lf["late_skus"]),
                "checker_late_skus": raw_skus, "cockpit_equals_checker": sorted(x["sku"] for x in lf["late_skus"]) == raw_skus,
                "plan_problems": pf.get("problems"), "explain_lines": len(ex),
                "explain_late_lines": len(el), "explain_late_short_units": el_units, "checker_lines": len(a["late_order_lines"]),
                "checker_short_units": chk_units,
                "explain_vs_audit_per_line": per_line, "explain_equals_checker": len(el) == len(a["late_order_lines"]) and abs(el_units - chk_units) < 1.0,
                "strict_rule": "equal line count AND |total units explain - audit| < 1 (the original strict rule; explain prints whole units, the audit keeps fractions)",
                "copilot": ans, "reference_note": "the CSV-only audit is the reference for lateness; copilot lateness "
                "for multi-order SKUs is a known unreliable path"}
    stage(rec, "S7_cockpit_explain_copilot", s7)

    def s8():
        o = {}
        r = machine_down(fac, full, "CNC1", 2, 4, G.CAP_MIN, seq_time_s=10.0, absorb_back=1)
        o["machine_down_CNC1_days_2_to_4"] = {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)[:200])
                                             for k, v in vars(r).items() if k != "plan"}
        rp = getattr(r, "plan", None)
        if rp is not None:  # independent check of the rescheduled plan: no production on the down line/days
            lots = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in rp.assignments]
            o["machine_down_lots_on_CNC1_days_2_and_3"] = sum(1 for a in lots if a["line"] == "CNC1" and 2 <= a["day"] < 4)
            a2 = audit(d, lots, G.START, G.DAYS, G.CAP_MIN)
            o["machine_down_audit"] = {x: a2[x] for x in ("over_capacity_line_days", "ineligible_lots", "backlog_units_end", "proxy_objective")}
        dm = Demand(name="RUSH-1", item="ACTUATOR", location=G.PLANT, due=G.START + timedelta(days=5), quantity=600, priority=1)
        r2 = rush_order(fac, full, dm, G.CAP_MIN, seq_time_s=10.0)
        o["rush_ACTUATOR_600_due_day4"] = {k: (v if isinstance(v, (int, float, str, bool, type(None))) else str(v)[:200])
                                          for k, v in vars(r2).items() if k != "plan"}
        return o
    stage(rec, "S8_reschedule", s8)

    if paths:
        run_paths(rec, fac, d, out, seed)

    rec["solver_calls"] = CALLS
    rec["wall_total_s"] = round(sum(v.get("wall_s", 0) for v in rec.values() if isinstance(v, dict)), 1)
    json.dump(rec, open(out / "run.json", "w"), indent=1, default=str)
    # artifact hashes (run.json is hashed in a separate file so the hash list is not self-referential)
    hashes = {str(p.relative_to(out)): sha_file(p) for p in sorted(out.rglob("*")) if p.is_file()}
    (out / "SHA256SUMS.json").write_text(json.dumps({"sha": sha, "files": hashes}, indent=1))
    fails = [k for k, v in rec.items() if isinstance(v, dict) and v.get("ok") is False]
    print("FAILED STAGES:", fails)
    return 0


def run_paths(rec, fac, d, out, seed):
    """Other applicable solver paths. Each stage states what it is and what it is not."""
    import math

    def jobshop():
        from brain_core.compiler.templates import compile_jobshop
        from brain_core.jobshop.cpsat_solver import solve_jobshop
        names = {"GEARBOX-S", "GEARBOX-M", "ACTUATOR", "FRAME-KIT"}
        dem = [x for x in fac.demands if x.item in names][:8]
        sub = fac.model_copy(update={"demands": dem})
        comp = compile_jobshop(sub)
        r = solve_jobshop(comp.instance, time_limit_s=30.0, workers=4, seed=42)
        return {"note": "job-shop model: BOM-chain routes, no changeovers, makespan objective; a different model "
                        "than the rolling plan; 8 demand lines only", "jobs": len(comp.job_names),
                "operations": len(comp.instance.operations()), "status": r.status, "makespan_min_recomputed": r.makespan,
                "validated": r.validated}
    stage(rec, "P1_jobshop_cpsat", jobshop)

    def single():
        from brain_core.problem import SchedulingProblem, ProblemOrder
        from brain_core.solvers.cpsat_solver import solve_cpsat
        from brain_core.validation.validator import validate_plan
        from brain_core.exhaustive import enumerate_best
        rate = {r["item"]: 1.0 / float(r["duration_per_min"]) for r in csv.DictReader(open(Path(d) / "operations.csv"))}
        asm = [x for x in fac.demands if x.item in {"GEARBOX-S", "GEARBOX-M", "GEARBOX-L", "ACTUATOR", "FRAME-KIT"}]
        asm = sorted(asm, key=lambda x: x.due)[:8]
        orders = [ProblemOrder(x.name, max(1, math.ceil(x.quantity / rate[x.item])), int(((x.due - G.START).days) * 1440),
                               float(4 - min(3, x.priority)), None) for x in asm]
        prob = SchedulingProblem("ASM1", orders)
        r = solve_cpsat(prob, time_limit_s=20.0)
        vr = validate_plan(prob, r.assignments, r.objective)
        best, _ = enumerate_best(prob)
        return {"note": "single-machine weighted tardiness (no changeovers), derived from 8 assembly demand lines; "
                        "NOT the rolling model", "orders": len(orders), "status": r.status.value, "objective": r.objective,
                "validator_ok": vr.ok, "validator_recomputed_objective": vr.recomputed_objective,
                "exhaustive_best_objective": best,
                "cpsat_equals_exhaustive": (r.objective is not None and best is not None and abs(r.objective - best) < 1e-6),
                "diagnostics": {k: str(v)[:80] for k, v in r.solver_diagnostics.items()}}
    stage(rec, "P2_single_machine_cpsat_vs_exhaustive", single)

    def uls():
        from brain_core.lotsizing.uls_backlog import solve_uls_backlog, solve_uls_backlog_cpsat, plan_cost
        dd = [0.0] * G.DAYS
        for x in fac.demands:
            if x.item == "SHAFT-20":
                dd[(x.due - G.START).days - 1] += x.quantity
        f, p, hp, hm = 50.0, 0.0, 0.5, 10.0  # illustrative weights, not the planner's objective
        dp = solve_uls_backlog(dd, f, p, hp, hm)
        c = solve_uls_backlog_cpsat(dd, f, p, hp, hm, time_limit_s=30.0)
        return {"note": "single-item uncapacitated lot sizing on SHAFT-20 demand; illustrative costs; DP is exact",
                "dp_cost": plan_cost(dp, dd, f, p, hp, hm), "cpsat_keys": sorted(c.keys()),
                "cpsat_status": c.get("status"), "cpsat_cost": c.get("cost", c.get("objective")),
                "equal": abs((c.get("cost", c.get("objective")) or -1) - plan_cost(dp, dd, f, p, hp, hm)) < 1e-3}
    stage(rec, "P3_lotsizing_cpsat_vs_dp", uls)

    def roster():
        from brain_core.staffing.roster import Employee, ShiftSpec, solve_roster, validate_roster
        emps = [Employee(f"EMP-{i:02d}", frozenset({"CNC"} if i < 4 else {"PRESS"} if i < 7 else {"ASSY"} | ({"CNC"} if i == 9 else set())),
                         max_days=5, can_nights=i % 3 != 0) for i in range(10)]
        shifts = [ShiftSpec("CNC-DAY", "CNC", 1), ShiftSpec("PRESS-DAY", "PRESS", 1), ShiftSpec("ASSY-DAY", "ASSY", 1)]
        r = solve_roster(emps, shifts, 7, time_limit_s=20.0)
        return {"note": "synthetic employees; separate module, NOT linked to the production plan (no labor input in the plan)",
                "status": r.status, "objective": r.objective, "problems": r.problems[:5],
                "independent_validator_problems": validate_roster(emps, shifts, 7, r.assignments)[:5] if r.assignments else None}
    stage(rec, "P4_roster_cpsat", roster)

    def coupled():
        from brain_core.ingest.csv_io import load_csvs
        from brain_core.rolling.two_level import solve_buckets
        from brain_core.rolling.coupled import solve_coupled_cluster, validate_coupled_plan, _plant_usage
        from brain_core.rolling import coupled_dw
        from brain_core.guards.pool_identity import pools_hash
        days = 7
        facs = []
        for sd in (seed, seed + 1):
            dd = Path(out) / f"input_plant{sd}"
            G.write_company(dd, sd, 0.8)
            facs.append(load_csvs(dd).factory)
        mat_t, lab_t, solo = {}, {}, 0.0
        for f in facs:
            b = solve_buckets(f, G.START, days, G.CAP_MIN, time_limit_s=30.0)
            solo += b.objective or 0.0
            m, l = _plant_usage(f, b.qty)
            for k, v in m.items():
                mat_t[k] = mat_t.get(k, 0.0) + v
            for k, v in l.items():
                lab_t[k] = lab_t.get(k, 0.0) + v
        sup = {k: 0.85 * v for k, v in mat_t.items()}
        lab = {k: 0.9 * v for k, v in lab_t.items()}
        ph = pools_hash(sup, lab)
        o = {"note": "two synthetic plants (seeds s, s+1), first 7 days, SHARED supplier caps = 0.85 x and labor cap = 0.9 x "
                     "the uncoupled usage. These pools are invented code parameters, NOT CSV inputs.", "pools_hash": ph,
             "uncoupled_objective_sum_reference": solo}
        mono = solve_coupled_cluster(facs, G.START, days, G.CAP_MIN, sup, lab, time_limit_s=120.0)
        o["monolith"] = {"status_raw": str(mono["status"])[:100], "status": classify_highs(str(mono["status"]), mono["objective"], mono.get("gap")),
                         "objective": mono["objective"], "mip_gap": mono.get("gap"), "vars": mono["n_vars"], "rows": mono["n_rows"]}
        if mono.get("qty_per_plant"):
            probs, k = validate_coupled_plan(facs, mono["qty_per_plant"], G.START, days, G.CAP_MIN, supplier_cap=sup, labor_cap=lab)
            o["monolith"]["independent_validator_problems"] = probs[:8]
            o["monolith"]["validator_kpis"] = {x: v for x, v in k.items() if isinstance(v, (int, float))}
        try:
            cg = coupled_dw.column_generation(facs, G.START, days, G.CAP_MIN, sup, lab, max_iter=30, time_limit_s=30.0, wall_s=150.0)
            cg = coupled_dw.integer_master(cg, facs, G.START, days, time_limit_s=60.0)
            o["column_generation"] = {"lower_bound": cg.lower_bound, "bound_certified": cg.bound_certified, "upper_bound": cg.upper_bound,
                                      "converged": cg.converged, "iterations": cg.iterations, "status": cg.status,
                                      "integer_master_status": cg.im_status, "im_gap": cg.im_gap, "proven_gap": cg.proven_gap,
                                      "problems": cg.problems[:5]}
            if cg.selected_qtys:
                probs, _k = validate_coupled_plan(facs, cg.selected_qtys, G.START, days, G.CAP_MIN, supplier_cap=sup, labor_cap=lab)
                o["column_generation"]["independent_validator_problems"] = probs[:8]
        except Exception as e:
            o["column_generation"] = {"error": f"{type(e).__name__}: {e}"[:300]}
        return o
    stage(rec, "P5_coupled_highs_and_cg", coupled)


if __name__ == "__main__":
    a = sys.argv
    opts = {"calendar": "24x7", "onhand": 0, "window": 7, "paths": False}
    i = 5
    while i < len(a):
        if a[i] == "--calendar":
            opts["calendar"] = a[i + 1]; i += 2
        elif a[i] == "--onhand":
            opts["onhand"] = int(a[i + 1]); i += 2
        elif a[i] == "--window":
            opts["window"] = int(a[i + 1]); i += 2
        elif a[i] == "--paths":
            opts["paths"] = True; i += 1
        else:
            raise SystemExit(f"unknown arg {a[i]}")
    sys.exit(main(a[1], a[2], int(a[3]), float(a[4]), **opts))
