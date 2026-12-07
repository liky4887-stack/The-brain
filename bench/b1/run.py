"""B1 benchmark runner (spec docs/b1-benchmark-spec.md, frozen section 4).

Downloads instance DATA to a temp dir (never committed), reads reference
values ONLY from the frozen bench/b1/reference_table.json, runs the engine
entry points exactly as on main, validates every plan with the independent
bench/b1/validate.py, and writes one summaries JSON per shard.

Families run: B (single-machine weighted tardiness, solve_cpsat) and
D (classic job shop makespan, solve_jobshop). A, C, E are NOT-APPLICABLE
(no engine path; engine not adapted) and F is NOT-TESTED-LICENSE; see the
reference table.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "packages", "brain-core"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from brain_core.problem import ProblemOrder, SchedulingProblem  # noqa: E402
from brain_core.solvers.cpsat_solver import solve_cpsat  # noqa: E402
from brain_core.jobshop.disjunctive import JobShopInstance  # noqa: E402
from brain_core.jobshop.cpsat_solver import solve_jobshop  # noqa: E402
from b1.validate import validate_jsp, validate_wt  # noqa: E402

ORLIB = "https://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/"
MIRROR = "https://raw.githubusercontent.com/cicirello/scheduling-benchmarks/master/wt/"

ENGINE_COMMIT_NOTE = "engine entry points unchanged on the run commit; settings exactly as on main"


def download(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read()


def md5(b: bytes) -> str:
    return hashlib.md5(b).hexdigest()


def parse_wt(raw: bytes, n: int):
    vals = [int(t) for t in raw.decode().split()]
    per = 3 * n
    assert len(vals) % per == 0, f"wt{n}: {len(vals)} ints, expected multiple of {per}"
    out = []
    for i in range(len(vals) // per):
        seg = vals[i * per:(i + 1) * per]
        out.append((seg[:n], seg[n:2 * n], seg[2 * n:]))
    return out


def parse_jobshop1(raw: bytes):
    blocks = {}
    lines = raw.decode().splitlines()
    i = 0
    while i < len(lines):
        parts = lines[i].split()
        if len(parts) == 2 and parts[0] == "instance":
            name = parts[1]
            i += 1
            dims = None
            rows = []
            while i < len(lines):
                toks = lines[i].split()
                if dims is None:
                    if len(toks) == 2 and all(t.isdigit() for t in toks):
                        dims = (int(toks[0]), int(toks[1]))
                    i += 1
                    continue
                if len(toks) == 2 * dims[1] and all(t.lstrip("-").isdigit() for t in toks):
                    rows.append([int(t) for t in toks])
                    if len(rows) == dims[0]:
                        break
                i += 1
            blocks[name] = (dims, rows)
        i += 1
    return blocks


def gap_of(obj, ref):
    if obj is None:
        return None
    if ref == 0:
        return 0.0 if obj == 0 else None
    return (obj - ref) / ref


def crash_entry(rec, family, tier, exc, wall):  # POST-HOC, see docstring
    """An engine exception is a recorded FAIL for that instance (validator_valid
    False), not a reason to lose the rest of the shard. Added after B1 60s run
    47894257693 shard D6 aborted on an engine ValueError (POST-HOC)."""
    return {"name": rec["name"], "family": family, "tier_s": tier, "ref": rec["ref"],
            "ref_status": rec["status"], "engine_status": "ENGINE_EXCEPTION",
            "engine_objective": None, "engine_exception": f"{type(exc).__name__}: {exc}",
            "lb": None, "lb_note": "engine entry point exposes no lower bound (spec 4.6)",
            "wall_time_s": round(wall, 3), "validator_valid": False,
            "validator_objective": None, "validator_error": "engine raised before returning a schedule",
            "objective_match": False, "gap": None}


def run_b(tier, instances, table_md5):
    wt_data = {}
    for n in (40, 50, 100):
        raw = download(ORLIB + f"wt{n}.txt")
        got = md5(raw)
        assert got == table_md5[f"wt{n}"], f"wt{n}.txt md5 {got} != frozen {table_md5[f'wt{n}']}"
        wt_data[n] = parse_wt(raw, n)
    results = []
    for rec in instances:
        n = rec["n"]
        idx = int(rec["name"].split("-")[1]) - 1
        p, w, d = wt_data[n][idx]
        problem = SchedulingProblem(
            machine_id="M1",
            orders=[ProblemOrder(id=str(j), processing_time=int(p[j]), due_date=int(d[j]),
                                 weight=float(w[j]), deadline=None) for j in range(n)],
        )
        t0 = time.monotonic()
        try:
            res = solve_cpsat(problem, time_limit_s=float(tier))
        except Exception as exc:  # POST-HOC harness change: record, never abort the shard
            results.append(crash_entry(rec, "B", tier, exc, time.monotonic() - t0))
            continue
        wall = time.monotonic() - t0
        entry = {"name": rec["name"], "family": "B", "tier_s": tier, "ref": rec["ref"],
                 "ref_status": rec["status"], "engine_status": str(res.status),
                 "engine_objective": res.objective,
                 "lb": None, "lb_note": "engine entry point exposes no lower bound (spec 4.6)",
                 "wall_time_s": round(wall, 3),
                 "workers": "cp-sat library default (entry point exposes no override)",
                 "seed": "library default (entry point exposes no override)"}
        if res.assignments is not None:
            starts = {a.order_id: a.start for a in res.assignments}
            valid, vobj, err = validate_wt([(j, starts[str(j)]) for j in range(n)], p, w, d)
            entry["validator_valid"] = valid
            entry["validator_objective"] = vobj
            entry["validator_error"] = err
            entry["objective_match"] = (abs((vobj or 0) - (res.objective or 0)) < 1e-6) if valid else False
            entry["gap"] = gap_of(vobj if valid else None, rec["ref"])
        else:
            entry.update({"validator_valid": None, "validator_objective": None,
                          "objective_match": None, "gap": None})
        results.append(entry)
    return results


def run_d(tier, instances, table_md5):
    raw = download(ORLIB + "jobshop1.txt")
    got = md5(raw)
    assert got == table_md5["jobshop1"], f"jobshop1.txt md5 {got} != frozen {table_md5['jobshop1']}"
    blocks = parse_jobshop1(raw)
    results = []
    for rec in instances:
        dims, rows = blocks[rec["name"]]
        nj, nm = dims
        routes = tuple(tuple((f"M{r[2 * k]}", r[2 * k + 1]) for k in range(nm)) for r in rows)
        inst = JobShopInstance(routes=routes)
        t0 = time.monotonic()
        try:
            res = solve_jobshop(inst, time_limit_s=float(tier), workers=8, seed=42)
        except Exception as exc:  # POST-HOC harness change: record, never abort the shard
            results.append(crash_entry(rec, "D", tier, exc, time.monotonic() - t0))
            continue
        wall = time.monotonic() - t0
        entry = {"name": rec["name"], "family": "D", "tier_s": tier, "ref": rec["ref"],
                 "ref_status": rec["status"], "engine_status": res.status,
                 "engine_objective": res.makespan,
                 "engine_validated_internally": res.validated,
                 "lb": None, "lb_note": "engine entry point exposes no lower bound (spec 4.6)",
                 "wall_time_s": round(wall, 3), "workers": 8, "seed": 42}
        if res.starts is not None:
            routes_l = [[list(t) for t in route] for route in routes]
            valid, vobj, err = validate_jsp(routes_l, list(res.starts))
            entry["validator_valid"] = valid
            entry["validator_objective"] = vobj
            entry["validator_error"] = err
            entry["objective_match"] = (vobj == res.makespan) if valid else False
            entry["gap"] = gap_of(vobj if valid else None, rec["ref"])
        else:
            entry.update({"validator_valid": None, "validator_objective": None,
                          "objective_match": None, "gap": None})
        results.append(entry)
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--family", choices=["B", "D"], required=True)
    ap.add_argument("--tier", type=int, choices=[60, 600], required=True)
    ap.add_argument("--shard", required=True, help="i/N, 1-based")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    i, nsh = (int(x) for x in args.shard.split("/"))
    table = json.load(open(os.path.join(os.path.dirname(__file__), "reference_table.json")))
    fam = table["families"][args.family]
    instances = [r for k, r in enumerate(fam["instances"]) if k % nsh == i - 1]
    md5s = dict(fam.get("md5", {}))
    if args.family == "D":
        md5s["jobshop1"] = fam["license"].split("md5 ")[1].rstrip(")")
    results = run_b(args.tier, instances, md5s) if args.family == "B" else run_d(args.tier, instances, md5s)
    payload = {"family": args.family, "tier_s": args.tier, "shard": args.shard,
               "engine_commit_note": ENGINE_COMMIT_NOTE, "n_instances": len(results),
               "results": results}
    with open(args.out, "w") as f:
        json.dump(payload, f, indent=1)
    bad = [r["name"] for r in results if r.get("validator_valid") is False or r.get("objective_match") is False]
    print(f"{args.family} tier {args.tier}s shard {args.shard}: {len(results)} instances, invalid/mismatch: {bad}")


if __name__ == "__main__":
    main()
