"""Task 1 (rust-anything): profile The-brain to find any measured
Python bottleneck. cProfile over representative solves; native solver
time (HiGHS/CP-SAT inside scipy/ortools) is separated from Python-side
work. Measured, not estimated."""
import cProfile
import pstats
import sys
import time
from pathlib import Path

sys.path.insert(0, "/tmp/bench-f7")
sys.path.insert(0, "/tmp/wm/packages/brain-core")

from tablets_set_adapter import build_multi  # noqa: E402
from brain_core.rolling import solve_window  # noqa: E402
from brain_core.synthetic import FnbParams, generate_fnb_factory  # noqa: E402


def load_tables(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(values_only=True))
        hdr = [str(c) for c in rows[0]]
        out[ws.title] = [dict(zip(hdr, r)) for r in rows[1:]
                         if any(c is not None for c in r)]
    return out


def run_set3():
    tables = load_tables("/tmp/tablets/data.xlsx")
    fac, info = build_multi(tables, "SET3")
    return solve_window(fac, info["horizon_start"], 5,
                        info["cap_min_per_period"], 0.15,
                        bucket_time_s=60, seq_time_s=10,
                        link_bom=True, bom_lead_days=1,
                        cap_min_by_line=info["cap_min_by_line"])


def run_synth():
    p = generate_fnb_factory(FnbParams(seed=11, n_lines=4, n_skus=40,
                                       days=5, active_fraction=0.8,
                                       utilization=0.6,
                                       n_raw_materials=8,
                                       families=("DAIRY", "BAKERY",
                                                 "SAUCE")))
    return solve_window(p.factory, p.params.horizon_start,
                        p.params.days, p.day_capacity_minutes, 0.15,
                        bucket_time_s=30, seq_time_s=5)


def profile(name, fn, out):
    pr = cProfile.Profile()
    t0 = time.perf_counter()
    pr.enable()
    fn()
    pr.disable()
    wall = time.perf_counter() - t0
    with open(out, "w") as fh:
        fh.write(f"wall_s {wall:.3f}\n")
        st = pstats.Stats(pr, stream=fh)
        st.sort_stats("tottime").print_stats(25)
        st.sort_stats("cumulative").print_stats(15)
    print(f"{name}: wall {wall:.3f}s -> {out}")


if __name__ == "__main__":
    profile("set3", run_set3, "/tmp/eval/profile_set3.txt")
    profile("synth", run_synth, "/tmp/eval/profile_synth.txt")
