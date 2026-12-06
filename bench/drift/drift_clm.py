"""Planner-drift diagnostic on CLM car-seat instances (same input to both planner trees; diagnostic only).
python drift_clm.py PKGDIR INSTANCE.txt OUT.json"""
import hashlib, json, os, sys, time
pkg, inst, out = sys.argv[1:4]
sys.path.insert(0, pkg)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clm_parse, clm_run_v2 as cm
d = clm_parse.parse(inst)
fac, nreq = cm.build(d)
t0 = time.perf_counter()
plan = cm.solve_window(fac, cm.H0, d["T"], d["cap"][0][0] * 60.0, bucket_time_s=30.0, seq_time_s=8.0)
lots = sorted((a.line, a.day, a.sku, round(a.qty, 6), a.seq_pos) for a in plan.assignments)
chk = cm.check(d, [(int(l[2:]), dy, int(s[1:]), q, sp) for l, dy, s, q, sp in lots])
row = {"tree": pkg, "instance": os.path.basename(inst), "n_lots": len(lots), "lots_sha256": hashlib.sha256(json.dumps(lots).encode()).hexdigest(),
       "bucket_status": plan.bucket.status if plan.bucket else None, "bucket_objective": plan.bucket.objective if plan.bucket else None,
       "final_shortfall_units": chk.get("final_shortfall_units"), "changeover_hours_in_plan": chk.get("changeover_hours_in_plan"),
       "engine_problems": list(plan.problems)[:5], "wall_s": round(time.perf_counter() - t0, 1)}
json.dump(row, open(out, "w"), indent=1, default=str); print(json.dumps(row, default=str))
