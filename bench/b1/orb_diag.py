"""D-ORB-1 diagnostic runner (spec docs/d-orb-1-spec.md, owner-approved
2026-12-08 18:19). Repeats orb01-orb10 solves on the CI runner to
localize the orb07 crash seen in the B1 D-family run (validate_schedule
"overlap on machine M0" from a FEASIBLE/OPTIMAL CP-SAT solution, 1.96s,
workers=8, seed=42, 600s tier). Local reproduction failed: 34/34 clean
solves hitting the proven optimum 397. Diagnostic only: no engine,
default, solver or limit change. jobshop1.txt is downloaded at run time
and never committed (license rule); md5 checked against the frozen
reference table.

Usage: python -m b1.orb_diag --instance orb07 --workers 8 --reps 20 --tier 60 --out out.json
"""
import argparse
import json
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent
                       / "packages" / "brain-core"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from b1.run import download, md5, ORLIB, parse_jobshop1  # noqa: E402
from b1.validate import validate_jsp  # noqa: E402
from brain_core.jobshop.disjunctive import JobShopInstance  # noqa: E402
from brain_core.jobshop.cpsat_solver import solve_jobshop  # noqa: E402

REFS = {"orb01": 1059, "orb02": 888, "orb03": 1005, "orb04": 1005,
        "orb05": 887, "orb06": 1010, "orb07": 397, "orb08": 899,
        "orb09": 934, "orb10": 944}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True, choices=sorted(REFS))
    ap.add_argument("--workers", type=int, required=True)
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--tier", type=int, default=60)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    table = json.loads((Path(__file__).resolve().parent
                        / "reference_table.json").read_text())
    fam = table["families"]["D"]
    raw = download(ORLIB + "jobshop1.txt")
    got = md5(raw)
    frozen_md5 = fam["license"].split("md5 ")[1].rstrip(")")
    assert got == frozen_md5, f"jobshop1.txt md5 {got} != frozen {frozen_md5}"
    dims, rows = parse_jobshop1(raw)[a.instance]
    nj, nm = dims
    routes = tuple(tuple((f"M{r[2 * k]}", r[2 * k + 1])
                         for k in range(nm)) for r in rows)
    inst = JobShopInstance(routes=routes)
    routes_l = [[list(t) for t in route] for route in routes]

    entries = []
    for rep in range(a.reps):
        t0 = time.monotonic()
        try:
            res = solve_jobshop(inst, time_limit_s=float(a.tier),
                                workers=a.workers, seed=42)
        except Exception as exc:
            entries.append({"rep": rep, "crashed": True,
                            "exception": repr(exc),
                            "traceback": traceback.format_exc(),
                            "wall_time_s": round(time.monotonic() - t0, 3)})
            continue
        wall = time.monotonic() - t0
        e = {"rep": rep, "crashed": False, "status": res.status,
             "makespan": res.makespan, "validated": res.validated,
             "wall_time_s": round(wall, 3)}
        if res.starts is not None:
            valid, vobj, err = validate_jsp(routes_l, list(res.starts))
            e["validator_valid"] = valid
            e["validator_objective"] = vobj
            e["validator_error"] = err
            e["objective_match"] = (vobj == res.makespan) if valid else False
        entries.append(e)
    out = {"diagnostic": "D-ORB-1", "instance": a.instance,
           "workers": a.workers, "reps": a.reps, "tier_s": a.tier,
           "seed": 42, "proven_ref": REFS[a.instance], "results": entries}
    Path(a.out).write_text(json.dumps(out, indent=1))
    crashes = sum(1 for e in entries if e["crashed"])
    print(f"{a.instance} workers={a.workers}: {crashes}/{a.reps} crashes")


if __name__ == "__main__":
    main()
