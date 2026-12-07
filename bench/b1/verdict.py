"""B1 verdict aggregation (frozen criteria, spec section 4.4).

Reads all shard summaries for one family and tier from a directory and
applies the frozen criteria. No reference value is read here except the
frozen per-instance status carried in the summaries.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import statistics


def pct(sorted_vals, q):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * q
    lo = int(k)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = k - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--family", required=True)
    ap.add_argument("--tier", type=int, required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    rows = []
    for p in sorted(glob.glob(os.path.join(args.dir, "*.json"))):
        d = json.load(open(p))
        if d["family"] == args.family and d["tier_s"] == args.tier:
            rows.extend(d["results"])
    n = len(rows)
    invalid = [r["name"] for r in rows if r.get("validator_valid") is False]
    mismatch = [r["name"] for r in rows if r.get("objective_match") is False]
    opt_rows = [r for r in rows if r["ref_status"] == "OPTIMAL"]
    below_opt = [r["name"] for r in opt_rows
                 if r.get("validator_objective") is not None and r["validator_objective"] < r["ref"]]
    correct_kill = invalid or mismatch or below_opt
    correct = {
        "family": args.family, "n_instances": n,
        "invalid_schedules": invalid,
        "objective_mismatches": mismatch,
        "below_optimal_reference": below_opt,
        "engine_lb_check": "NOT-APPLICABLE (engine exposes no lower bound; spec 4.6 recorded)",
        "verdict": "KILL" if correct_kill else "PASS",
    }
    gaps = sorted(r["gap"] for r in opt_rows if r.get("gap") is not None)
    accurate = None
    if args.tier == 600 and gaps:
        match = sum(1 for g in gaps if g == 0)
        rate = match / len(gaps)
        med = statistics.median(gaps)
        accurate = {"n_optimal_reference": len(gaps), "match_rate": round(rate, 4),
                    "median_gap": med, "max_gap": gaps[-1],
                    "verdict": ("CONFIRM" if (rate >= 0.95 and gaps[-1] <= 0.01)
                                else "KILL" if (med > 0.01 or rate < 0.80)
                                else "UNDECIDED")}
    bk = sorted(r["gap"] for r in rows if r["ref_status"] == "BEST-KNOWN" and r.get("gap") is not None)
    anytime = {"n_best_known": len(bk),
               "median_gap": statistics.median(bk) if bk else None,
               "p90_gap": pct(bk, 0.9) if bk else None,
               "max_gap": bk[-1] if bk else None,
               "verdict": "none (BEST-KNOWN references can be beaten)"}
    statuses = {}
    for r in rows:
        statuses[r["engine_status"]] = statuses.get(r["engine_status"], 0) + 1
    out = {"family": args.family, "tier_s": args.tier, "n": n,
           "engine_statuses": statuses,
           "correct": correct, "accurate": accurate, "anytime_best_known": anytime,
           "fields_4_6": {"validator_status": True, "objective": True,
                          "lower_bound": False, "gap": True, "solver_status": True,
                          "note": "engine entry points expose no lower bound; TIMEOUT/UNKNOWN plans are flagged and never presented as optimal"},
           "power_note": "B40+B50 have up to 250 OPTIMAL-reference instances; D-small about 25"}
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"family": args.family, "tier": args.tier, "correct": correct["verdict"],
                      "accurate": (accurate or {}).get("verdict"), "n": n}, indent=1))


if __name__ == "__main__":
    main()
