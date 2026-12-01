"""ABLATION, not product default. Calls the unchanged harness run_one.main, but the product call
solve_window gets chg_allowance=MARGIN (an existing argument; no product code is changed).
Usage: run_ablation_one.py CLASS SEED SYSTEM REP OUTDIR   with SYSTEM in {A-m0, A-m05}."""
import sys, functools, json
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one
MARGINS = {"A-m0": 0.0, "A-m05": 0.05}
orig = run_one.run_system

def run_system(system, p, budget, t0):
    import brain_core.rolling.two_level as T
    real = T.solve_window
    T.solve_window = functools.partial(real, chg_allowance=MARGINS[system])
    try:
        lots, info = orig("A", p, budget, t0)
    finally:
        T.solve_window = real
    info.update(chg_allowance=MARGINS[system], ablation="ABLATION, not product default",
                solve_kwargs={"chg_allowance": MARGINS[system]})
    return lots, info

run_one.run_system = run_system
if __name__ == "__main__":
    run_one.main(*sys.argv[1:6])
