"""SYNTHETIC v2: digest of the rolling solution (solve path only). Run with PYTHONPATH pointing at the
brain_core under test (e.g. a checkout of an older commit) to compare solutions bit for bit.
python benchmarks/synth_v2_digest.py OUT.json WORKDIR SEED UTIL WINDOW [calendar] [onhand]"""
import hashlib
import json
import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import benchmarks.synth_v2_gen as G  # noqa: E402  (no brain_core import)
from brain_core.ingest.csv_io import load_csvs  # noqa: E402
from brain_core.rolling.two_level import solve_rolling  # noqa: E402
import brain_core  # noqa: E402
import brain_core.rolling.two_level as TL  # noqa: E402

# MEASUREMENT ONLY, opt-in via env SYNTH_PIN=1 (default off; no default in brain_core is changed): uses the
# existing opt-in knobs seq_num_workers=1 (CP-SAT single worker, library default seed) and
# BUCKET_NODE_LIMIT=10000000 (set on the module by this script only; non-binding if the bucket is OPTIMAL).
# HiGHS threads/seed are not exposed by scipy.optimize.milp and are NOT pinned.
if os.environ.get("SYNTH_TRACE") == "1":
    import benchmarks.synth_v2_trace as TR  # noqa: E402
    TR.install()
else:
    TR = None
PIN = os.environ.get("SYNTH_PIN") == "1"
# MEASUREMENT ONLY probe, opt-in via env SYNTH_NODE_CAP=N: sets the existing opt-in BUCKET_NODE_LIMIT (default None)
# in this harness only. Wall time_limit stays as the safety net. Not a solver default.
NODE_CAP = int(os.environ["SYNTH_NODE_CAP"]) if os.environ.get("SYNTH_NODE_CAP") else None


def main(out, work, seed, util, window, calendar="24x7", onhand=0):
    G.write_company(work, seed, util, calendar, onhand)
    fac = load_csvs(work).factory
    if PIN:
        TL.BUCKET_NODE_LIMIT = 10_000_000
    if NODE_CAP:
        TL.BUCKET_NODE_LIMIT = NODE_CAP
    res = solve_rolling(fac, G.START, window_days=window, freeze_days=window, n_windows=G.DAYS // window,
                        cap_min=G.CAP_MIN, bucket_time_s=60.0, seq_time_s=10.0,
                        seq_num_workers=1 if PIN else None)
    asg = sorted([a.line, a.day, a.sku, repr(a.qty), a.seq_pos, repr(a.chg_from_prev_min)] for a in res.assignments)
    ws = [[w.bucket.status, repr(w.bucket.objective), repr(w.bucket.mip_gap), w.seq_status] for w in res.windows]
    bq = [hashlib.sha256(json.dumps(sorted([k[0], k[1], k[2], repr(v)] for k, v in w.bucket.qty.items())).encode()).hexdigest() for w in res.windows]
    bq_full = [sorted([k[0], k[1], k[2], repr(v)] for k, v in w.bucket.qty.items()) for w in res.windows]
    kp = {k: repr(v) for k, v in sorted(res.kpis.items()) if isinstance(v, (int, float))}
    body = json.dumps({"assignments": asg, "windows": ws, "kpis": kp, "problems": sorted(res.problems)}, sort_keys=True)
    asg_sha = hashlib.sha256(json.dumps(asg).encode()).hexdigest()
    rec = {"assignments_sha256": asg_sha, "digest_sha256": hashlib.sha256(body.encode()).hexdigest(), "lots": len(asg), "assignments": asg, "windows": ws, "kpis": kp,
           "bucket_qty_sha256_per_window": bq, "bucket_qty": bq_full, "solver_trace": (TR.TRACE if TR else None), "pinned": PIN, "node_cap": NODE_CAP, "brain_core_path": os.path.dirname(brain_core.__file__)}
    json.dump(rec, open(out, "w"), indent=1)
    print(json.dumps({k: rec[k] for k in ("assignments_sha256", "digest_sha256", "lots", "brain_core_path")}))


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]), float(a[4]), int(a[5]), a[6] if len(a) > 6 else "24x7", int(a[7]) if len(a) > 7 else 0)
