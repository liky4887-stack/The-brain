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

SEPARATE GATE, s12 only (owner approval 2026-11-30 23:53): label base-u80-s12-w14, HiGHS time-limit window =
"best incumbent observed within limits" (never optimal, never proven). PROVISIONAL OBSERVED BOUNDS from a small
sample (16 runs per scenario, 32 for the union of two batches); a value outside fails and opens an investigation;
differing incumbents appear at a low rate; bounds are NOT adjusted without a new measurement. See TIME_LIMIT_BOUNDS.
The onhandprobe scenario stays on the FULL existing gate (no KPI bounds): KNOWN LIMIT, it may fail intermittently
when a differing incumbent appears; not loosened until measured under a differing incumbent.
No solver, default, weight or tolerance is changed by this module.
python benchmarks/synth_v2_gate.py LABEL A.json B.json [C.json ...]   (each later file is compared with the first)
"""
import json
import sys

KPI_RTOL = 1e-9
# Provisional observed bounds (small sample, see docstring). Dual bound: relative closeness only, no optimality inference.
TIME_LIMIT_BOUNDS = {
    "base-u80-s12-w14": {
        "objective_rel": 2e-5, "gap_max": 7e-4, "dual_bound_rel": 5e-5,
        "kpi_exact": ("assignments", "setups", "changeover_minutes", "production_minutes", "energy_proxy"),
        "kpi_rel": {"proxy_cost": 2e-5, "early_unit_days": 3e-3},
    },
}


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


def _is_time_limit(w):
    return "time limit" in str(w[0]).lower()


def _highs(d):
    return [c for c in (d.get("solver_trace") or []) if c["solver"].startswith("HiGHS")]


def compare_time_limit_bounds(label, a, b, bd):
    """Separate gate for HiGHS time-limit windows (best incumbent observed within limits)."""
    hard, info = [], []
    if len(a["windows"]) != len(b["windows"]):
        hard.append("window count differs")
        return {"label": label, "ok": False, "hard_failures": hard, "info": info, "cpsat_class": None, "gate": "time-limit-bounds"}
    for i, (wa, wb) in enumerate(zip(a["windows"], b["windows"])):
        if not (_is_time_limit(wa) and _is_time_limit(wb)):
            hard.append(f"window {i}: HiGHS status must stay time limit ({wa[0][-40:]} vs {wb[0][-40:]})")
            continue
        if wa[3] != wb[3] or wa[3] != "ok":
            hard.append(f"window {i}: seq_status differs or not ok")
        oa, ob = float(wa[1]), float(wb[1])
        if abs(oa - ob) > bd["objective_rel"] * abs(oa):
            hard.append(f"window {i}: objective differs by {abs(oa - ob) / abs(oa):.3e} relative (> {bd['objective_rel']})")
        for g in (wa[2], wb[2]):
            if float(g) > bd["gap_max"]:
                hard.append(f"window {i}: gap {g} above {bd['gap_max']}")
    ha, hb = _highs(a), _highs(b)
    if not ha or len(ha) != len(hb):
        hard.append("HiGHS trace missing or call count differs: dual bound cannot be checked")
    else:
        for i, (x, y) in enumerate(zip(ha, hb)):
            da, db = float(x["dual_bound"]), float(y["dual_bound"])
            if abs(da - db) > bd["dual_bound_rel"] * abs(da):
                hard.append(f"HiGHS call {i}: dual bound differs by {abs(da - db) / abs(da):.3e} relative (> {bd['dual_bound_rel']})")
    ka, kb = a["kpis"], b["kpis"]
    if ka.keys() != kb.keys():
        hard.append("KPI key sets differ")
    else:
        for k in ka:
            fa, fb = float(ka[k]), float(kb[k])
            if k in bd["kpi_exact"]:
                if fa != fb:
                    hard.append(f"KPI {k} not exactly equal ({ka[k]} vs {kb[k]})")
            elif k in bd["kpi_rel"]:
                if abs(fa - fb) > bd["kpi_rel"][k] * max(1.0, abs(fa)):
                    hard.append(f"KPI {k} differs beyond {bd['kpi_rel'][k]} relative ({ka[k]} vs {kb[k]})")
            elif abs(fa - fb) > KPI_RTOL * max(1.0, abs(fa)):
                hard.append(f"KPI {k} differs beyond 1e-9 ({ka[k]} vs {kb[k]})")
    if not hard:
        if a["bucket_qty_sha256_per_window"] != b["bucket_qty_sha256_per_window"]:
            info.append("HiGHS best incumbent differs (bucket qty digest); within provisional observed bounds; information only")
        if a["assignments_sha256"] != b["assignments_sha256"]:
            info.append("assignment digest differs; within provisional observed bounds; information only")
    return {"label": label, "ok": not hard, "hard_failures": hard, "info": info, "cpsat_class": None, "gate": "time-limit-bounds"}


def compare(label, a, b):
    if label in TIME_LIMIT_BOUNDS:
        return compare_time_limit_bounds(label, a, b, TIME_LIMIT_BOUNDS[label])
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
