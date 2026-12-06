"""G9 equivalence check D1 (docs/G9-REAL-DATA-SPEC-2026-12-06.md).

python bench/g9_equiv/tablets_equiv.py DATA.xlsx INSTANCE CHG OUT.json

Path: tablets adapter -> Factory F -> dump_csvs -> MasterDataStore ->
source().pull() -> Factory F2 -> solve_rolling(F2) with the reference class
(10 windows, freeze 5, 60 s / 10 s, M v2, default weights). Compared with the
RECORDED reference rows below (docs/REAL-DATA-DISCOVERY.md on
tablets/run3, SHA 1d3d003). The reference logic is NOT recomputed. Any
difference is written as found, no explanation. Verdict per pinned criteria:
PASS only if backlog and all window statuses equal the recorded row."""
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "packages", "brain-core"))
sys.path.insert(0, HERE)
import tablets_adapter as ta  # noqa: E402
from tablets_run_ref import raw_check  # noqa: E402
from brain_core.connectors import MasterDataStore  # noqa: E402
from brain_core.ingest import dump_csvs, load_csvs  # noqa: E402
from brain_core.rolling.two_level import DEFAULT_WEIGHTS, linking_m_version, solve_rolling  # noqa: E402

# RECORDED rows (copied from the reference table, not recomputed):
REF = {("MODEL001", "0.3"): (16800, ["OPTIMAL"] * 10), ("MODEL001", "0.15"): (0, ["OPTIMAL"] * 10),
       ("MODEL002", "0.3"): (341033, ["OPTIMAL"] * 10), ("MODEL002", "0.15"): (129967, ["OPTIMAL"] * 10),
       ("MODEL003", "0.3"): (0, ["OPTIMAL"] * 10), ("MODEL003", "0.15"): (0, ["OPTIMAL"] * 10)}


def canon(fac):
    d = fac.model_dump()
    for k in ("locations", "items", "setup_matrices", "resources", "operations", "demands"):
        d[k] = sorted(d[k], key=lambda r: r["name"])
    d["buffers"] = sorted(d["buffers"], key=lambda r: (r["item"], r["location"]))
    return d


def fh(fac):
    return hashlib.sha256(json.dumps(canon(fac), sort_keys=True, default=str).encode()).hexdigest()


def main(path, inst, chg, out):
    sha = ta.sha256_file(path)
    if sha != ta.DATA_SHA256:
        raise SystemExit(f"checksum mismatch {sha}")
    tables = ta.load_tables(path)
    fac, info = ta.build(tables, inst)
    with tempfile.TemporaryDirectory() as d:
        csvd = Path(d) / "csv"
        dump_csvs(fac, csvd)
        direct = load_csvs(csvd)
        store = MasterDataStore(Path(d) / "md.sqlite")
        store.import_csv_dir(csvd)
        rep = store.source().pull()
        snap = store.snapshot_hash()
        store.close()
    f2 = rep.factory
    c1 = f2 is not None and canon(f2) == canon(fac)
    fnd = lambda r: sorted((f.severity, f.code, f.table, f.row, f.detail) for f in r.findings)  # noqa: E731
    c2 = fnd(rep) == fnd(direct)
    print("C1", c1, "C2", c2, flush=True)
    t0 = time.perf_counter()
    res = solve_rolling(f2, info["horizon_start"], window_days=10, freeze_days=5, n_windows=10,
                        cap_min=info["cap_min_per_period"], chg_allowance=float(chg),
                        bucket_time_s=60, seq_time_s=10)
    wall = time.perf_counter() - t0
    asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in res.assignments]
    raw = raw_check(tables, inst, asg, res.days)
    raw_st = [w.bucket.status if w.bucket else None for w in res.windows]
    # Representation only: the recorded table writes "OPTIMAL"; the solver returns the HiGHS
    # text "... (HiGHS Status 7: Optimal)". Mapped before the CI run (harness fix, disclosed).
    st = ["OPTIMAL" if (s_ and "optimal" in s_.lower() and "status 7" in s_.lower()) else s_ for s_ in raw_st]
    ref_bl, ref_st = REF[(inst, chg)]
    bl = raw["backlog_units_end"]
    diffs = []
    if round(bl) != ref_bl:
        diffs.append(f"backlog_units_end: recorded {ref_bl}, measured {bl}")
    if st != ref_st:
        diffs.append(f"window statuses: recorded {ref_st}, measured {st}")
    c3 = not res.problems and not raw["problems"]
    c4 = linking_m_version() == "v2" and (DEFAULT_WEIGHTS.setup, DEFAULT_WEIGHTS.late, DEFAULT_WEIGHTS.early) == (50, 1000, 0.001)
    verdict = "PASS" if (not diffs and c1 and c2 and c3 and c4) else "FAIL"
    row = {"instance": inst, "chg_allowance": float(chg), "verdict": verdict, "differences_vs_recorded": diffs,
           "C1_factory_equal": c1, "C2_findings_equal": c2, "C3_validators_clean": c3,
           "C4_m_weights_as_reference": c4, "C5_data_sha256": sha,
           "snapshot_hash": snap, "factory_hash_direct": fh(fac), "factory_hash_via_store": fh(f2) if f2 else None,
           "recorded": {"backlog": ref_bl, "statuses": ref_st}, "measured": {"backlog": bl, "statuses": st, "raw_statuses": raw_st},
           "validator_problems": list(res.problems)[:10], "raw_problems": raw["problems"][:10],
           "code_sha": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "linking_m": linking_m_version(), "wall_s": round(wall, 1), "machine": platform.node()}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps(row, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]))
