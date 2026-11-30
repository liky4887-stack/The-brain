"""SYNTHETIC company: digest of the rolling solution and objective (assignments, KPIs, per-window bucket
status/objective), to prove explain/copilot changes did not touch the solve. Invented data only.
python benchmarks/synth_digest.py OUT.json WORKDIR"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import benchmarks.synthetic_company_e2e as m
from pathlib import Path
sys.path.insert(0, str(Path(m.__file__).resolve().parents[1] / "packages" / "brain-core"))
from brain_core.ingest.csv_io import load_csvs
from brain_core.rolling.two_level import solve_rolling


def main(out, work):
    d = Path(work) / "fiktiva"
    m.write_company(d)
    fac = load_csvs(d).factory
    res = solve_rolling(fac, m.START, window_days=m.WINDOW, freeze_days=m.WINDOW, n_windows=m.DAYS // m.WINDOW,
                        cap_min=m.CAP_MIN, bucket_time_s=60.0, seq_time_s=10.0)
    asg = sorted([a.line, a.day, a.sku, repr(a.qty), a.seq_pos, repr(a.chg_from_prev_min)] for a in res.assignments)
    ws = [[w.bucket.status, repr(w.bucket.objective), repr(w.bucket.mip_gap), w.seq_status] for w in res.windows]
    kp = {k: repr(v) for k, v in sorted(res.kpis.items()) if isinstance(v, (int, float))}
    body = json.dumps({"assignments": asg, "windows": ws, "kpis": kp, "problems": sorted(res.problems)}, sort_keys=True)
    rec = {"digest_sha256": hashlib.sha256(body.encode()).hexdigest(), "lots": len(asg), "windows": ws, "kpis": kp,
           "assignments": asg, "scale": m.SNACK_SCALE, "window": m.WINDOW}
    json.dump(rec, open(out, "w"), indent=1)
    print(json.dumps({k: rec[k] for k in ("digest_sha256", "lots", "scale", "window")}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
