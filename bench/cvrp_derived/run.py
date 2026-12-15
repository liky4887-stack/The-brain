"""Measured PyVRP gaps against the self-proven optima of the DERIVED
fixtures (bench/cvrp_derived/reference_table.json).

All data is committed in the frozen table (derived from MIT-licensed
OR-Library material, attribution in the table); nothing is downloaded.
The unmodified nint capacity-only solver (brain_core.routing.solve_cvrp)
is used as-is; every output is independently validated; gaps are
measured, never asserted. Claims scope: these labeled derived subsets
only - not the original full instance, not published BKS, not a
competitive benchmark.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "packages", "brain-core"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brain_core.routing import CvrpInstance, dist_matrix, solve_cvrp  # noqa: E402
from cvrp_derived.oracle import validate_routes  # noqa: E402

TABLE = os.path.join(os.path.dirname(__file__), "reference_table.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True, help="output summaries JSON path")
    args = ap.parse_args()

    table = json.load(open(TABLE))
    rules = table["rules"]
    runs = []
    for fx in table["fixtures"]:
        inst = CvrpInstance(
            fx["name"], float(fx["capacity"]), tuple(fx["depot"]),
            [tuple(c) for c in fx["customers"]])
        demands = [0.0] + [c[2] for c in fx["customers"]]
        D = dist_matrix(inst)
        for seed in rules["seeds"]:
            res = solve_cvrp(inst, max_runtime_s=rules["time_limit_s_per_seed"],
                             seed=seed)
            problems = validate_routes(fx["K"], fx["capacity"], demands, D,
                                       res.routes, res.cost)
            gap = (res.cost - fx["proven_optimum"]) / fx["proven_optimum"]
            runs.append({
                "fixture": fx["name"], "seed": seed,
                "cost": res.cost, "proven_optimum": fx["proven_optimum"],
                "gap": gap, "wall_s": round(res.wall_s, 1),
                "time_limit_s": rules["time_limit_s_per_seed"],
                "routes": len(res.routes),
                "validation": problems or "OK",
            })
            print(f"{fx['name']} seed {seed}: cost {res.cost} "
                  f"(proven optimum {fx['proven_optimum']}, "
                  f"gap {100 * gap:.3f}%) validation={problems or 'OK'}")

    summary = {
        "frozen_table": table["frozen"],
        "kind": table["kind"],
        "engine": "brain_core.routing.solve_cvrp (PyVRP), unmodified, nint capacity-only",
        "rules": rules,
        "runs": runs,
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w") as fh:
        json.dump(summary, fh, indent=1)
    print(f"wrote {args.out} ({len(runs)} runs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
