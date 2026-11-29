"""Linking-M v3 vs v2 in the rolling driver (LABELLED TEST, synthetic plant).

python benchmarks/rolling_v3.py SEED OUT.json   (env BRAIN_LINKING_M = v2 | v3)
Same plant, windows and limits; only the model version differs. Records
wall, problems, KPIs and the model version. Window bucket MIPs may end at
the time limit, so plans can differ; the comparison is wall and validity,
not an objective claim."""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "packages", "brain-core"))
from brain_core.rolling.two_level import linking_m_version, solve_rolling  # noqa: E402
from brain_core.synthetic import FnbParams, generate_fnb_factory  # noqa: E402

BUCKET_S, SEQ_S = 60.0, 10.0


def main(seed, out):
    p = generate_fnb_factory(FnbParams(
        seed=seed, n_lines=3, n_skus=30, days=14, active_fraction=0.9,
        utilization=0.5, n_raw_materials=4, families=("DAIRY", "BAKERY")))
    t = time.perf_counter()
    res = solve_rolling(p.factory, p.params.horizon_start, window_days=7,
                        freeze_days=3, n_windows=4,
                        cap_min=p.day_capacity_minutes, chg_allowance=0.3,
                        bucket_time_s=BUCKET_S, seq_time_s=SEQ_S)
    row = {"seed": seed, "linking_m": linking_m_version(),
           "sha": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                                 text=True).stdout.strip(),
           "machine": os.uname().nodename,
           "class": {"lines": 3, "skus": 30, "days": 14, "window": 7,
                     "freeze": 3, "windows": 4, "chg_allowance": 0.3,
                     "bucket_limit_s": BUCKET_S, "seq_limit_s": SEQ_S},
           "wall_s": round(time.perf_counter() - t, 1),
           "problems": list(res.problems)[:5], "kpis": res.kpis}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps(row, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1]), sys.argv[2]))
