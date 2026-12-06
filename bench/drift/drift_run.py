"""Planner-drift diagnostic (owner approved 2026-12-07). Same input, same adapter, two planner code trees.
python drift_run.py PKGDIR DATA.xlsx INST CHG OUT.json   (PKGDIR = .../packages/brain-core of the tree under test)
Diagnostic only; does not change any equivalence verdict."""
import hashlib, json, os, sys, time
pkg, data, inst, chg, out = sys.argv[1:6]
sys.path.insert(0, pkg)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tablets_adapter as ta  # same file for both trees
from tablets_run_ref import raw_check
from brain_core.rolling.two_level import solve_rolling, linking_m_version
tables = ta.load_tables(data)
fac, info = ta.build(tables, inst)
t0 = time.perf_counter()
res = solve_rolling(fac, info["horizon_start"], window_days=10, freeze_days=5, n_windows=10,
                    cap_min=info["cap_min_per_period"], chg_allowance=float(chg), bucket_time_s=60, seq_time_s=10)
asg = sorted([(a.line, a.day, a.sku, round(a.qty, 6), a.seq_pos) for a in res.assignments])
raw = raw_check(tables, inst, [{"line": a[0], "day": a[1], "sku": a[2], "qty": a[3], "seq_pos": a[4]} for a in asg], res.days)
row = {"tree": os.path.abspath(pkg), "linking_m": linking_m_version(), "instance": inst, "chg": float(chg),
       "n_assignments": len(asg), "assignments_sha256": hashlib.sha256(json.dumps(asg).encode()).hexdigest(),
       "window_status_raw": [w.bucket.status if w.bucket else None for w in res.windows],
       "window_objective": [w.bucket.objective if w.bucket else None for w in res.windows],
       "backlog_units_end": raw["backlog_units_end"], "validator_problems": list(res.problems)[:5], "raw_problems": raw["problems"][:5],
       "kpis": res.kpis, "wall_s": round(time.perf_counter() - t0, 1)}
json.dump(row, open(out, "w"), indent=1, default=str)
print(json.dumps({k: row[k] for k in ("instance", "chg", "n_assignments", "assignments_sha256", "backlog_units_end")}))
