#!/usr/bin/env python3
"""Bit-identity digest of the solve path. usage: digest_run.py CODE_ROOT OUT.json
CODE_ROOT = worktree whose packages/brain-core is imported. Per solve_mip call hashes ONLY the pre-existing
return keys (status, objective, gap, dual_bound, node_count, x bytes); new keys are ignored by design.
Rolling cases: MODEL001-003 v2 (chg 0.15), MODEL004 v3 (optimal, deterministic proofs); SET1-5 first-window buckets (link_bom, days 5)."""
import hashlib, json, os, sys
root, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(root, "packages/brain-core")); sys.path.insert(0, "/tmp/bench/harness"); sys.path.insert(0, "/tmp/wm/bench/public-2026-12-01-tablets-bucket")
import numpy as np
import brain_core.rolling.two_level as tl
from brain_core.rolling.two_level import solve_rolling, solve_buckets
import tablets_adapter as ta, tablets_set_adapter as tsa, tablets_set_adapter_f6 as tsa6, bucket_run
real = tl.solve_mip; log = []
def w(mip, *a, **k):
    r = real(mip, *a, **k)
    h = hashlib.sha256()
    for key in ("status", "objective", "gap", "dual_bound", "node_count"):
        h.update(f"{key}={r.get(key)!r};".encode())
    x = r.get("x"); h.update(b"x=none" if x is None else np.asarray(x, dtype=float).tobytes())
    log.append({"status": str(r["status"])[-40:], "digest": h.hexdigest()}); return r
tl.solve_mip = w
tabs = bucket_run.load_tables("/tmp/tablets/data.xlsx"); res = {}
def rolling(inst, m):
    os.environ["BRAIN_LINKING_M"] = m; log.clear(); fac, info = ta.build(tabs, inst)
    r = solve_rolling(fac, info["horizon_start"], window_days=10, freeze_days=5, n_windows=10, cap_min=info["cap_min_per_period"], chg_allowance=0.15, bucket_time_s=60.0, seq_time_s=10.0)
    asg = hashlib.sha256(json.dumps([(a.line, a.day, a.sku, repr(a.qty), a.seq_pos) for a in r.assignments]).encode()).hexdigest()
    bk = [(wp.bucket.status, repr(wp.bucket.objective), repr(wp.bucket.mip_gap)) for wp in r.windows]
    res[f"{inst}_{m}"] = {"solve_mip_calls": list(log), "assignments_sha256": asg, "bucket_status_obj_gap_sha256": hashlib.sha256(repr(bk).encode()).hexdigest(), "problems": list(r.problems)[:5]}
for inst in ("MODEL001", "MODEL002", "MODEL003"): rolling(inst, "v2")
rolling("MODEL004", "v3")
os.environ["BRAIN_LINKING_M"] = "v2"
for inst in ("SET1", "SET2", "SET3", "SET4", "SET5"):
    log.clear()
    try: fac, info = tsa.build_multi(tabs, inst); kw = {}
    except Exception:
        try: fac, info = tsa6.build_multi(tabs, inst); kw = dict(cap_min_by_line=info.get("cap_min_by_line"), bom_lead_days=1)
        except Exception as e: res[f"{inst}_first_window"] = {"not_buildable": type(e).__name__}; continue
    b = solve_buckets(fac, info["horizon_start"], 5, info["cap_min_per_period"], 0.15, 20.0, link_bom=True, **kw)
    res[f"{inst}_first_window"] = {"solve_mip_calls": list(log), "bucket": [b.status, repr(b.objective), repr(b.mip_gap)], "qty_sha256": hashlib.sha256(repr(sorted(b.qty.items())).encode()).hexdigest()}
json.dump(res, open(out, "w"), indent=1)
print("OK", {k: len(v.get("solve_mip_calls", [])) for k, v in res.items()})
