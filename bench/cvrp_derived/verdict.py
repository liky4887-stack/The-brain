"""Verdict for bench/cvrp_derived - fail closed on anything structural.

PASS requires a COMPLETE record bound to the frozen table: frozen
marker and rules identical, exactly the fixture x seed matrix (no
missing, extra, or duplicate records), valid integer costs, gaps
consistent with cost and the proven optimum, the frozen time limit,
and wall times within it. Any deviation is NOT VALID (exit 2). Only a
structurally valid summary is judged on the frozen criteria: every run
validated, per-fixture best-seed gap == 0 (the proven optimum was
attained - a fixture regression bar, not a solver guarantee) and
worst-seed gap <= 0.05 (PASS exit 0, FAIL exit 1).
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

TABLE = Path(__file__).with_name("reference_table.json")


def structural_problems(summary: dict, table: dict) -> list:
    problems = []
    if summary.get("frozen_table") != table["frozen"]:
        problems.append("frozen marker mismatch with the reference table")
    if summary.get("rules") != table["rules"]:
        problems.append("rules differ from the frozen table")
    runs = summary.get("runs")
    if not isinstance(runs, list):
        return problems + ["runs block missing"]
    expected = {(f["name"], s) for f in table["fixtures"]
                for s in table["rules"]["seeds"]}
    by_name = {f["name"]: f for f in table["fixtures"]}
    limit = table["rules"]["time_limit_s_per_seed"]
    seen = set()
    for r in runs:
        key = (r.get("fixture"), r.get("seed"))
        if key in seen:
            problems.append(f"duplicate record {key}")
        seen.add(key)
        if key not in expected:
            problems.append(f"unexpected record {key}")
            continue
        fx = by_name[key[0]]
        if r.get("proven_optimum") != fx["proven_optimum"]:
            problems.append(f"{key}: proven optimum mismatch with the table")
        cost = r.get("cost")
        if isinstance(cost, bool) or not isinstance(cost, int) or cost < 0:
            problems.append(f"{key}: invalid cost {cost!r}")
        else:
            gap = r.get("gap")
            want = (cost - fx["proven_optimum"]) / fx["proven_optimum"]
            if not isinstance(gap, (int, float)) or abs(gap - want) > 1e-12:
                problems.append(f"{key}: gap inconsistent with cost and optimum")
            if cost < fx["proven_optimum"]:
                problems.append(f"{key}: cost below the proven optimum - "
                                f"the run record or the fixture is broken")
        if r.get("time_limit_s") != limit:
            problems.append(f"{key}: time limit mismatch")
        wall = r.get("wall_s")
        if not isinstance(wall, (int, float)) or wall > limit + 1.0:
            problems.append(f"{key}: wall time beyond the limit")
    missing = expected - seen
    if missing:
        problems.append(f"missing {len(missing)} record(s): {sorted(missing)[:3]}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("summary", help="summaries JSON from run.py")
    args = ap.parse_args()
    summary = json.load(open(args.summary))
    table = json.loads(TABLE.read_text())

    problems = structural_problems(summary, table)
    if problems:
        for p in problems:
            print("NOT VALID:", p)
        return 2

    by_fx = collections.defaultdict(list)
    for r in summary["runs"]:
        by_fx[r["fixture"]].append(r)
    overall = True
    for name, runs in sorted(by_fx.items()):
        gaps = [r["gap"] for r in runs]
        valid = all(r["validation"] == "OK" for r in runs)
        best, worst = min(gaps), max(gaps)
        ok = valid and best == 0.0 and worst <= 0.05
        overall &= ok
        print(f"{name}: best gap {100 * best:.3f}% worst {100 * worst:.3f}% "
              f"validated={'yes' if valid else 'NO'} -> {'PASS' if ok else 'FAIL'}")
    print("OVERALL:", "PASS" if overall else "FAIL")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
