"""W1-FOLLOW-UP-1, owner-approved 2026-12-07 03:06 EET after reviewing the final criteria text (docs head 99c04a6).
Runs EXACTLY the frozen draft docs/w1-followup-1-spec-DRAFT.md: same W1 data/prep/engine/baselines as the frozen
RD-SLICE-1 run (recomputed, nothing re-tuned); drift ratio d = train mean / test mean; sort (d desc, product id asc);
ranks 1-60 COLLAPSED, 61-119 STABLE; e = max(0, MASE_engine - MASE_baseline); E = SUM over 119; share = E_collapsed / E;
CONFIRM iff engine median MASE <= baseline on STABLE and share >= 0.70; KILL iff engine worse on STABLE; else UNDECIDED.
This result EXPLAINS the original W1 forecast KILL; it never cancels it.
python w1_followup1.py OUT.json"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import rd1_forecast as rd1

w = rd1.w1()  # identical frozen W1 computation (same prep log lines are emitted)
rows = w["per_series"]
assert len(rows) == 119 and all(r["mase_engine"] is not None for r in rows), "frozen spec expects 119 series with defined MASE"
for r in rows:
    r["d"] = r["drift"]["train_mean"] / r["drift"]["test_mean"] if r["drift"]["test_mean"] > 0 else float("inf")
    r["e"] = max(0.0, r["mase_engine"] - r["mase_baseline"])
order = sorted(rows, key=lambda r: (-r["d"], r["product"]))
collapsed, stable = order[:60], order[61 - 1:]
med = lambda xs: float(np.median(xs))
E = sum(r["e"] for r in rows); Ec = sum(r["e"] for r in collapsed)
share = (Ec / E) if E > 0 else None
me_s = med([r["mase_engine"] for r in stable]); mb_s = med([r["mase_baseline"] for r in stable])
me_c = med([r["mase_engine"] for r in collapsed]); mb_c = med([r["mase_baseline"] for r in collapsed])
if E == 0: v = "UNDECIDED"
elif me_s <= mb_s and share >= 0.70: v = "CONFIRM"
elif me_s > mb_s: v = "KILL"
else: v = "UNDECIDED"
out = {"verdict": v, "verdict_note": "explains the original W1 forecast KILL, never cancels it (owner instruction 3:04 AM)",
       "n_series": len(rows), "stable": {"n": len(stable), "median_mase_engine": me_s, "median_mase_baseline": mb_s},
       "collapsed": {"n": len(collapsed), "median_mase_engine": me_c, "median_mase_baseline": mb_c},
       "excess_total_E": E, "excess_collapsed_Ec": Ec, "share": share,
       "median_drift_ratio": float(np.median([r["d"] for r in rows])),
       "w1_recomputed_summary": {k: w[k] for k in ("median_mase_engine", "median_mase_baseline", "n_engine_better", "n_compared", "zip_md5")},
       "preprocessing_log": rd1.LOG,
       "not_tested": ["anything beyond the approved question; this follow-up cannot revise, soften, or replace the original W1 KILL"]}
json.dump(out, open(sys.argv[1], "w"), indent=1, default=str)
print(json.dumps({k: out[k] for k in ("verdict", "stable", "collapsed", "excess_total_E", "share")}, default=str))
