"""Z1 verdict aggregation - frozen criteria 4.6 (see z1_run.py header). Reads the three scope JSONs of one
repeat, applies the criteria exactly, writes a verdict JSON. python z1_verdict.py OUT.json 4M.json 7M.json 16M.json"""
import json, sys
import numpy as np
from scipy.stats import binomtest


def main():
    out = sys.argv[1]
    runs = []
    for f in sys.argv[2:]:
        d = json.load(open(f))
        for r in d["runs"]:
            r["scope"] = d["scope"]
        runs.extend(d["runs"])
    n = len(runs)
    fails = [r for r in runs if r["engine_failed"]]
    viol = [r for r in runs if not r["engine_failed"] and r["engine"]["viol"]]
    ok = [r for r in runs if not r["engine_failed"]]
    worse = sum(1 for r in ok if r["engine"]["wt"] > r["b1"]["wt"])
    ties = sum(1 for r in ok if r["engine"]["wt"] == r["b1"]["wt"])
    wins = sum(1 for r in ok if r["engine"]["wt"] < r["b1"]["wt"])
    share = wins / n if n else 0.0
    p = float(binomtest(wins, wins + worse, 0.5).pvalue) if wins + worse else None
    red = [(r["b1"]["wt"] - r["engine"]["wt"]) / r["b1"]["wt"] for r in ok if r["b1"]["wt"] > 0]
    med_red = float(np.median(red)) if red else None
    e_chg = float(np.median([r["engine"]["chg"] for r in ok])) if ok else None
    b2_chg = float(np.median([r["b2"]["chg"] for r in ok])) if ok else None
    chg_ok = (e_chg is not None and b2_chg is not None and e_chg <= 1.10 * b2_chg)
    zero_b1_engine_pos = sum(1 for r in ok if r["b1"]["wt"] == 0 and r["engine"]["wt"] > 0)
    if fails:
        verdict, why = "KILL", f"engine failed to return a schedule in {len(fails)} runs"
    elif viol:
        verdict, why = "KILL", f"hard-constraint violations in {len(viol)} runs"
    elif worse >= 0.5 * n:
        verdict, why = "KILL", f"engine worse than B1 in {worse}/{n} runs"
    elif share >= 0.75 and (med_red is not None and med_red >= 0.10) and chg_ok:
        verdict, why = "CONFIRM", f"all criteria hold: wins {wins}/{n} ({share:.1%}), median reduction {med_red:.1%}, chg {e_chg:.0f} vs B2 {b2_chg:.0f}"
    else:
        verdict, why = "UNDECIDED", f"wins {wins}/{n} ({share:.1%}, need 75%), median reduction {med_red}, chg {e_chg} vs B2 {b2_chg} (need <=110%)"
    out_d = {"verdict": verdict, "why": why, "n_runs": n, "wins": wins, "worse": worse, "ties": ties,
             "win_share": share, "sign_test_p_optimistic": p,
             "median_relative_reduction": med_red, "n_in_reduction_median": len(red),
             "zero_b1_engine_positive": zero_b1_engine_pos,
             "engine_median_chg_min": e_chg, "b2_median_chg_min": b2_chg, "chg_within_110pct": chg_ok,
             "engine_failures": len(fails), "runs_with_engine_violations": len(viol),
             "engine_statuses": sorted({r.get("engine_status", "FAILED") for r in runs}),
             "dropped_total": sum(int(r["engine_status"].split("dropped=")[1]) for r in runs if "dropped=" in r.get("engine_status", "")),
             "label": "REAL-PART-MODIFIED, value-scaling UNKNOWN; crane figures INFERRED-STANDARD (5 distinct values)",
             "not_tested": ["food or beverage sequencing", "processing-time variability", "lead-time variability",
                            "comparison with what the plant actually did (no executed schedule)", "real stock-outs",
                            "BOM change over time"]}
    json.dump(out_d, open(out, "w"), indent=1, default=str)
    print(json.dumps(out_d, default=str)[:1200])


if __name__ == "__main__":
    main()
