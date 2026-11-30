"""SYNTHETIC v2 verification gate for solve-path digests. Classification matches what was MEASURED
(solver trace, CI run 46512851778): stage 1 = HiGHS (scipy.optimize.milp, solve_mip) bucket MIP; stage 2 = CP-SAT
day models (solve_day_exact), default workers; in the 3 probed scenarios and in w7 every CP-SAT solve was OPTIMAL, with
equal objectives across runs even when assignments differed (tied alternative optima).

Hard (bit) gate on every comparison: HiGHS stage output (bucket qty digest per window), window status/objective/gap/
seq_status (this includes the HiGHS gap), and KPIs (1e-9 relative).
Assignment digest differences (CP-SAT stage output) are information only iff ALL hold, measured from the solver trace:
  - both digests carry a solver trace and have the same number of CP-SAT solves;
  - every CP-SAT solve has the same status in both runs and status in {OPTIMAL (tied), FEASIBLE (time limit)};
  - every OPTIMAL CP-SAT solve has the same objective in both runs (a real objective change is a FAILURE);
  - the HiGHS stage output is identical (above).
Anything else, including any difference in a HiGHS output, is a FAILURE with evidence. No label allowlist.
No solver, default, weight or tolerance is changed by this module.
python benchmarks/synth_v2_gate.py LABEL A.json B.json [C.json ...]   (each later file is compared with the first)
"""
import json
import sys

KPI_RTOL = 1e-9


def kpis_close(x, y):
    return x.keys() == y.keys() and all(
        abs(float(x[k]) - float(y[k])) <= KPI_RTOL * max(1.0, abs(float(x[k]))) for k in x)


def cpsat(d):
    return [c for c in (d.get("solver_trace") or []) if c["solver"] == "CP-SAT"]


def cpsat_class(a, b):
    """(kind, reason). kind in {'tied','time-limit','tied+time-limit'} when the assignment difference is attributable
    to the CP-SAT stage; None with a reason otherwise."""
    if not a.get("solver_trace") or not b.get("solver_trace"):
        return None, "no solver trace: cannot attribute the difference to CP-SAT"
    ca, cb = cpsat(a), cpsat(b)
    if not ca or len(ca) != len(cb):
        return None, "CP-SAT solve count differs or is zero"
    kinds = set()
    for i, (x, y) in enumerate(zip(ca, cb)):
        if x["status"] != y["status"]:
            return None, f"CP-SAT solve {i}: status differs ({x['status']} vs {y['status']})"
        if x["status"] == "OPTIMAL":
            if x["objective"] != y["objective"]:
                return None, f"CP-SAT solve {i}: OPTIMAL objective differs ({x['objective']} vs {y['objective']})"
            kinds.add("tied")
        elif x["status"] == "FEASIBLE":
            kinds.add("time-limit")
        else:
            return None, f"CP-SAT solve {i}: status {x['status']} not covered"
    return "+".join(sorted(kinds)), ""


def compare(label, a, b):
    hard, info = [], []
    if a["windows"] != b["windows"]:
        hard.append("HiGHS/window record differs (bucket status, objective, gap or seq_status): FAILURE, HiGHS bit gate")
    if not kpis_close(a["kpis"], b["kpis"]):
        hard.append("KPIs differ beyond 1e-9 relative")
    ba, bb = a.get("bucket_qty_sha256_per_window"), b.get("bucket_qty_sha256_per_window")
    if ba is None or bb is None or ba != bb:
        hard.append("HiGHS bucket output (bucket.qty) differs or is missing: FAILURE, HiGHS bit gate")
    kind = None
    if a["assignments_sha256"] != b["assignments_sha256"]:
        kind, why = cpsat_class(a, b)
        if kind and not hard:
            info.append(f"assignment digest differs; HiGHS output identical; CP-SAT class {kind}; information only")
        else:
            hard.append("assignment digest differs (bit gate): " + (why or "see other failures"))
    return {"label": label, "ok": not hard, "hard_failures": hard, "info": info, "cpsat_class": kind}


def main(argv):
    label, files = argv[1], argv[2:]
    ds = [json.load(open(f)) for f in files]
    res = [compare(label, ds[0], d) for d in ds[1:]]
    print(json.dumps(res))
    json.dump(res, open(files[0].rsplit("/", 1)[0] + "/gate.json", "w"), indent=1)
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
