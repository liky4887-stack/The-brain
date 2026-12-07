"""D-W1-1 stable-half mechanism diagnostic - owner-approved 2026-12-07 13:29 EET as drafted in
docs/w1-stable-half-diagnostic-spec-DRAFT.md (docs/book-check-2026-12-07 head 78bdce4).
Mechanism only: it cannot reopen, revise, or soften W1 (closed at KILL); no engine-quality verdict.
Same W1 data, same prep (lines copied verbatim from the frozen bench/rd_slice1/rd1_forecast.py w1()),
same 59 stable-half series (drift ratio d = train mean / test mean, sort d desc + product id asc, ranks 61-119).

Per series, rolling one-step over the 28 test days:
 (a) engine selector exactly as run (cand = brain_core _select(h, 7); prediction = _predict(h, 7, cand);
     identical values to forecast(h, 7, tune=True).mean), chosen member recorded per origin;
 (b) always fixed additive Holt-Winters - IMPLEMENTATION CHOICE (disclosed): the spec's "fixed additive HW"
     is the engine's own tune=False default candidate ("hw", 0.3, 0.05, 0.1, additive);
 (c) always seasonal-naive ("sn"); (d) always seasonal-naive-with-drift ("sn_drift").
Baseline unchanged (mean of same weekday over last 4 weeks of train, held fixed). MASE scale as frozen.
Excess e = max(0, MASE_selector - MASE_baseline), same definition as the approved follow-up.

Criteria (approved text, frozen before the run):
 CONFIRM "selection explains the loss": share of stable-half excess carried by series where at least one
   fixed member beats the selector is >= 70%, AND on those series the selector chose a non-best member on
   >= 50% of origins. Per-origin "best" = min |err| over the three fixed members at that origin; the chosen
   member is non-best when its own |err| is strictly above that minimum (disclosed rule for the per-origin term).
 KILL "not the selection - the engine family itself loses": on the smallest set of top-excess series carrying
   >= 70% of the stable-half excess (disclosed carrying-set rule), EVERY fixed member's MASE is above the baseline's.
 Else UNDECIDED. Guard: stable-half total excess 0 -> UNDECIDED (vacuous), per the approved spec.
python d_w1_1.py OUT.json"""
import hashlib, io, json, os, sys, warnings, zipfile
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "packages", "brain-core"))
from brain_core.forecast.holt_winters import _select, _predict  # noqa: E402  (read-only use, engine unchanged)
UA = {"User-Agent": "curl/8.5.0"}
LOG = []
SEASON = 7
HW_FIXED = ("hw", 0.3, 0.05, 0.1, False)
FIXED = {"hw_fixed": HW_FIXED, "sn": "sn", "sn_drift": "sn_drift"}


def get(url):
    import urllib.request
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()


def main():
    # --- data prep identical to frozen rd1_forecast.w1() (verbatim lines) ---
    m = json.loads(get("https://zenodo.org/api/records/22263092"))
    files = {f["key"]: (f["links"]["self"], f["checksum"]) for f in m["files"]}
    lic = m["metadata"].get("license", {}).get("id")
    url, chk = files["UPLOAD ZENODO.zip"]
    raw = get(url); md5 = hashlib.md5(raw).hexdigest()
    z = zipfile.ZipFile(io.BytesIO(raw))
    name = [n for n in z.namelist() if n.endswith("Sales Order (Original).xlsx")][0]
    so = pd.read_excel(io.BytesIO(z.read(name)))
    LOG.append(f"W1: {len(so)} SO rows read from Original file")
    so["Order Reference"] = so["Order Reference"].ffill(); so["Order Date"] = pd.to_datetime(so["Order Date"]).ffill()
    LOG.append("W1: forward-filled Order Reference and Order Date on continuation rows")
    n0 = len(so); so = so[so["Order Lines/Product"].notna()]
    LOG.append(f"W1: dropped {n0 - len(so)} SO rows with no product (spec says 146)")
    so["day"] = so["Order Date"].dt.normalize()
    tr_idx = pd.date_range("2025-07-07", "2026-01-31"); te_idx = pd.date_range("2026-02-01", "2026-02-28")
    daily = so.groupby(["Order Lines/Product", "day"])["Order Lines/Quantity"].sum().unstack(0).reindex(pd.date_range("2025-07-07", "2026-02-28")).fillna(0.0)
    # --- end verbatim prep ---
    rows = []
    for p in daily.columns:
        tr = daily.loc[tr_idx, p].values.astype(float); te = daily.loc[te_idx, p].values.astype(float)
        if (tr > 0).sum() < 20:
            continue
        last = daily.loc[tr_idx[-28:], p]; wd = last.groupby(last.index.dayofweek).mean()
        base = np.array([wd.get(d.dayofweek, 0.0) for d in te_idx])
        sc = float(np.mean(np.abs(tr[7:] - tr[:-7]))) if len(tr) > 7 else 0.0
        if sc <= 0:
            continue
        # selector roll (chosen member recorded per origin)
        h = list(tr); sel_pred = []; chosen = []
        for y in te:
            cand = _select(np.asarray(h, dtype=float), SEASON)
            chosen.append(str(cand)); sel_pred.append(_predict(np.asarray(h, dtype=float), SEASON, cand)); h.append(float(y))
        mase_sel = float(np.mean(np.abs(te - np.array(sel_pred)))) / sc
        mase_base = float(np.mean(np.abs(te - base))) / sc
        d = float(np.mean(tr)) / float(np.mean(te)) if np.mean(te) > 0 else float("inf")
        rows.append({"product": str(p), "d": d, "mase_selector": mase_sel, "mase_baseline": mase_base,
                     "e": max(0.0, mase_sel - mase_base), "chosen": chosen, "tr": tr.tolist(), "te": te.tolist()})
    assert len(rows) == 119, f"frozen spec expects 119 series, got {len(rows)}"
    order = sorted(rows, key=lambda r: (-r["d"], r["product"]))
    stable = order[60:]
    # fixed members on the stable half only (spec scope)
    for r in stable:
        tr = np.array(r.pop("tr"), dtype=float); te = np.array(r.pop("te"), dtype=float)
        r["n_test"] = len(te)
        sc = float(np.mean(np.abs(tr[7:] - tr[:-7])))
        r["fixed_mase"] = {}; r["per_origin_err"] = {"selector": []}
        sel_pred = []
        for fname, cand in FIXED.items():
            h = list(tr); preds = []
            for y in te:
                preds.append(_predict(np.asarray(h, dtype=float), SEASON, cand)); h.append(float(y))
            preds = np.array(preds)
            r["fixed_mase"][fname] = float(np.mean(np.abs(te - preds))) / sc
            r["per_origin_err"][fname] = [float(x) for x in np.abs(te - preds)]
        h = list(tr)
        for y in te:  # selector predictions again for per-origin errors (chosen already recorded)
            cand = _select(np.asarray(h, dtype=float), SEASON)
            sel_pred.append(_predict(np.asarray(h, dtype=float), SEASON, cand)); h.append(float(y))
        r["per_origin_err"]["selector"] = [float(x) for x in np.abs(te - np.array(sel_pred))]
    for r in order[:60]:
        r.pop("tr"); r.pop("te")
    # --- criteria ---
    E_stable = sum(r["e"] for r in stable)
    if E_stable == 0:
        verdict, note = "UNDECIDED", "vacuous: stable-half total excess is 0 (approved guard)"
        share_fix = nonbest = None
    else:
        win_series = [r for r in stable if min(r["fixed_mase"].values()) < r["mase_selector"]]
        share_fix = sum(r["e"] for r in win_series) / E_stable
        nonbest_n = nonbest_d = 0
        for r in win_series:
            for i in range(r["n_test"]):
                best_fixed = min(r["per_origin_err"][f][i] for f in FIXED)
                nonbest_d += 1
                if r["per_origin_err"]["selector"][i] > best_fixed:
                    nonbest_n += 1
        nonbest = nonbest_n / nonbest_d if nonbest_d else None
        carrying = []
        acc = 0.0
        for r in sorted(stable, key=lambda r: (-r["e"], r["product"])):
            if acc >= 0.7 * E_stable:
                break
            carrying.append(r); acc += r["e"]
        all_lose = all(all(r["fixed_mase"][f] > r["mase_baseline"] for f in FIXED) for r in carrying) if carrying else False
        if share_fix >= 0.70 and nonbest is not None and nonbest >= 0.50:
            verdict, note = "CONFIRM", "selection explains the loss (mechanism only; W1 stays closed at KILL)"
        elif all_lose:
            verdict, note = "KILL", "not the selection - every fixed member also loses to the baseline on the carrying series"
        else:
            verdict, note = "UNDECIDED", "neither approved criterion met"
    out = {"verdict": verdict, "verdict_note": note,
           "n_series": len(rows), "stable_n": len(stable),
           "stable_median_mase_selector": float(np.median([r["mase_selector"] for r in stable])),
           "stable_median_mase_baseline": float(np.median([r["mase_baseline"] for r in stable])),
           "stable_excess_total": E_stable,
           "share_excess_with_better_fixed_member": share_fix,
           "origin_nonbest_share_on_those_series": nonbest,
           "chosen_member_counts_stable": {m: sum(r["chosen"].count(m) for r in stable) for m in sorted({c for r in stable for c in r["chosen"]})},
           "per_series_stable": [{"product": r["product"], "d": r["d"], "mase_selector": r["mase_selector"], "mase_baseline": r["mase_baseline"],
                                  "e": r["e"], "fixed_mase": r["fixed_mase"], "chosen": r["chosen"]} for r in stable],
           "licence": lic, "zip_md5": md5, "preprocessing_log": LOG,
           "not_tested": ["any engine-quality verdict; W1 stays closed at KILL; any engine change; any tuning; the collapsed half is outside this diagnostic's scope"]}
    json.dump(out, open(sys.argv[1], "w"), indent=1, default=str)
    print(json.dumps({k: out[k] for k in ("verdict", "verdict_note", "stable_n", "stable_median_mase_selector", "stable_median_mase_baseline", "stable_excess_total", "share_excess_with_better_fixed_member", "origin_nonbest_share_on_those_series")}, default=str))


if __name__ == "__main__":
    main()
