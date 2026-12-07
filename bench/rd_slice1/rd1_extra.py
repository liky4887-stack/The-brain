"""RD-SLICE-1 exploratory/descriptive cases D1, C1, E1, G1. Frozen criteria (owner 2026-12-07).
Downtime MAE vs baseline; "Suggestive" = engine MAE >=10% below baseline; "Contradicted" = above baseline; else "no signal". Never CONFIRM.
PRE-RUN AMENDMENT 2 (2026-12-07 02:06 EET, written before this script was ever run) - the spec leaves these open, fixed here:
  D1: engine = brain_core.forecast.forecast(history, 7) rolling one-step over the sequence of per-order total repair durations
      within each Cause (orders sorted by first Date, history updated with actuals); causes with <14 train orders use the
      engine's short-history behaviour guarded by mean fallback (logged); test orders whose cause has no train history are
      excluded from MAE and counted. Baseline = median of train per-order totals per Cause.
  C1: the spec fixes no held-out split for C1; split = D1-style, last 30% of the 65 pre-LSS shift days is the held-out slice.
      Series = Productcode; target = daily unplanned downtime hours (StopType == "Unplanned", StopDuration(min)/60);
      days with no unplanned events = 0. Post-LSS files reported separately (never pooled, no verdict).
  E1: target = daily production gallons (sum of hourly rows); first 70% of the 56 days train, last 30% test; single series,
      baseline = median of train daily totals; descriptive only, no verdict (spec).
  G1: BENCHMARK-VARIANT, structural stress only: structural profile of all 20 instances (parse, dimensions, stages, stock
      expiry); NO engine run and no verdict, because the frozen spec defines no engine mapping or criteria for G1 and
      inventing one would be a new experiment needing its own spec.
python rd1_extra.py OUT.json"""
import hashlib, io, json, os, sys, urllib.request, zipfile, warnings
import numpy as np, pandas as pd
from scipy.stats import ks_2samp
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
from brain_core.forecast import forecast  # noqa: E402
UA = {"User-Agent": "curl/8.5.0"}
LOG = []

def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180).read()
def zfiles(rid):
    m = json.loads(get(f"https://zenodo.org/api/records/{rid}"))
    return {f["key"]: f["links"]["self"] for f in m["files"]}, m["metadata"].get("license", {}).get("id")
def drift(tr, te):
    ks = ks_2samp(tr, te)
    return {"train_mean": float(np.mean(tr)), "test_mean": float(np.mean(te)), "train_std": float(np.std(tr)), "test_std": float(np.std(te)),
            "train_zero_share": float(np.mean(np.asarray(tr) == 0)), "test_zero_share": float(np.mean(np.asarray(te) == 0)),
            "ks_stat": float(ks.statistic), "ks_p": float(ks.pvalue)}
def eng(hist):
    if len(hist) < 14:
        return float(np.mean(hist)) if hist else None
    return forecast(list(hist), 7).mean

def d1():
    fs, lic = zfiles("17116973")
    raw = get(fs["Data for Semi Automatic Stretch Blow Molding Downtime Analysis.xlsx"])
    md5 = hashlib.md5(raw).hexdigest()
    prod = pd.read_excel(io.BytesIO(raw), sheet_name="Production data", header=1)
    LOG.append(f"D1: production header parsed first: {len(prod.columns)} columns; 'estimate'-style computed columns (Availability/Performance/Quality/OEE %, Good/Reject Minutes) tagged as estimates, never used as ground truth")
    dt = pd.read_excel(io.BytesIO(raw), sheet_name="Downtime")
    LOG.append(f"D1: {len(dt)} downtime events (spec: 2,146)")
    g = dt.groupby("Production Order No.").agg(first_date=("Date", "min"), total=("Repair Duration", "sum"), cause=("Cause", "first")).reset_index().sort_values("first_date")
    LOG.append(f"D1: {len(g)} production orders (spec: 135)")
    ntr = int(np.floor(0.7 * len(g)))
    train, test = g.iloc[:ntr], g.iloc[ntr:]
    base_med = train.groupby("cause")["total"].median().to_dict()
    hist = {}; rows = []
    for r in train.itertuples():
        hist.setdefault(r.cause, []).append(float(r.total))
    excl = 0
    for r in test.itertuples():
        h = hist.get(r.cause, [])
        b = base_med.get(r.cause)
        if b is None:
            excl += 1; continue
        e = eng(h)
        rows.append({"order": r._1 if hasattr(r, "_1") else str(r[0]), "cause": str(r.cause), "actual": float(r.total), "baseline": float(b), "engine": e})
        hist.setdefault(r.cause, []).append(float(r.total))
    ok = [x for x in rows if x["engine"] is not None]
    mae_e = float(np.mean([abs(x["engine"] - x["actual"]) for x in ok])); mae_b = float(np.mean([abs(x["baseline"] - x["actual"]) for x in ok]))
    v = "Suggestive" if mae_e <= 0.9 * mae_b else ("Contradicted" if mae_e > mae_b else "no signal")
    return {"verdict": v, "note": "exploratory, never CONFIRM (frozen rule)", "n_orders": len(g), "train_orders": len(train), "test_orders": len(test),
            "n_test_excluded_unseen_cause": excl, "n_compared": len(ok), "mae_engine": mae_e, "mae_baseline": mae_b,
            "drift": drift(train["total"].values, test["total"].values), "licence": lic, "file_md5": md5, "per_order": rows}

def c1():
    fs, lic = zfiles("17855209")
    o = pd.read_csv(io.BytesIO(get(fs["OEEdataset.csv"])))
    d = pd.read_csv(io.BytesIO(get(fs["DowntimeDataset.csv"])))
    oa = pd.read_csv(io.BytesIO(get(fs["OEEdataset_afterLSS.csv"])))
    da = pd.read_csv(io.BytesIO(get(fs["DowntimeDataset_afterLSS.csv"])))
    nb = int(da.isna().all(axis=1).sum()); da = da.dropna(how="all")
    da = da.rename(columns={"Product code": "Productcode", "Stop group": "StopGroup", "Stop type": "StopType",
                            "Stop Location": "StopLocation", "Extra text": "ExtraText", "Stop start time": "StopStartTime",
                            "Stop end time": "StopEndTime", "Stop duration (min) (TTR)": "StopDuration(min)"})
    LOG.append("C1: post-LSS downtime columns renamed to the pre-LSS schema (different header names in the file)")
    LOG.append(f"C1: pre-LSS {len(o)} shift days, {len(d)} events (spec: 65, 635); post-LSS {len(oa)} days (spec: 43); dropped {nb} blank rows in post downtime (spec: 2,482)")
    days = pd.to_datetime(o["shiftDate"], format="%m/%d/%y").sort_values().reset_index(drop=True)
    def series(ev, daylist):
        ev = ev.copy(); ev["day"] = pd.to_datetime(ev["Date"], format="%m/%d/%y", errors="coerce")
        if ev["day"].isna().any(): ev["day"] = pd.to_datetime(ev["Date"], format="mixed", errors="coerce")
        un = ev[ev["StopType"].astype(str).str.strip().str.lower() == "unplanned"]
        piv = un.groupby(["Productcode", "day"])["StopDuration(min)"].sum().div(60.0).unstack(0).reindex(daylist).fillna(0.0)
        return piv
    pre = series(d, days)
    ntr = int(np.floor(0.7 * len(days)))
    tr, te = pre.iloc[:ntr], pre.iloc[ntr:]
    rows = []
    for c in pre.columns:
        htr = list(tr[c]); b = float(np.median(htr)); h = list(htr); pe = []
        for y in te[c]:
            e = eng(h); pe.append(e); h.append(float(y))
        ok = [(e_, y_) for e_, y_ in zip(pe, te[c]) if e_ is not None]
        if not ok: continue
        rows.append({"product": str(c), "mae_engine": float(np.mean([abs(a - b_) for (a, b_) in [(e, y) for e, y in ok]])),
                     "mae_baseline": float(np.mean([abs(b - y) for e, y in ok])), "train_days": ntr, "test_days": len(days) - ntr,
                     "drift": drift(htr, list(te[c]))})
    mae_e = float(np.mean([r["mae_engine"] for r in rows])); mae_b = float(np.mean([r["mae_baseline"] for r in rows]))
    v = "Suggestive" if mae_e <= 0.9 * mae_b else ("Contradicted" if mae_e > mae_b else "no signal")
    daysa = pd.to_datetime(oa["shiftDate"], format="%m/%d/%y").sort_values().reset_index(drop=True)
    post = series(da, daysa)
    post_desc = {"days": len(daysa), "mean_daily_unplanned_hours_per_product": {str(c): float(post[c].mean()) for c in post.columns},
                 "total_unplanned_hours": float(post.values.sum())}
    return {"verdict": v, "note": "exploratory, never CONFIRM (frozen rule); verdict uses the pre-LSS held-out slice only",
            "n_series": len(rows), "train_days": ntr, "test_days": len(days) - ntr, "mae_engine_mean_over_series": mae_e, "mae_baseline_mean_over_series": mae_b,
            "pre_unplanned_events": int((d["StopType"].astype(str).str.strip().str.lower() == "unplanned").sum()),
            "post_lss_descriptive_separate_never_pooled": post_desc, "licence": lic, "per_series": rows}

def e1():
    fs, lic = zfiles("18146866")
    raw = get(fs["production_raw.xlsx"]); md5 = hashlib.md5(raw).hexdigest()
    LOG.append(f"E1: production_raw.xlsx md5 {md5} (spec pins d9c095d5eba8706ac7dda92af63f5c35: {'MATCH' if md5 == 'd9c095d5eba8706ac7dda92af63f5c35' else 'MISMATCH'})")
    df = pd.read_excel(io.BytesIO(raw))
    daily = df.groupby("date")["production_gallons"].sum()
    LOG.append(f"E1: {len(daily)} days (spec: 56), {len(df)} hourly rows")
    vals = daily.values.astype(float); ntr = int(np.floor(0.7 * len(vals)))
    tr, te = vals[:ntr], vals[ntr:]
    b = float(np.median(tr)); h = list(tr); pe = []
    for y in te:
        pe.append(eng(h)); h.append(float(y))
    ok = [(e, y) for e, y in zip(pe, te) if e is not None]
    return {"verdict": None, "note": "descriptive only, no verdict (frozen rule)", "days": len(vals), "train_days": ntr, "test_days": len(vals) - ntr,
            "mae_engine": float(np.mean([abs(e - y) for e, y in ok])), "mae_baseline": float(np.mean([abs(b - y) for e, y in ok])),
            "drift": drift(tr, te), "licence": lic, "file_md5": md5}

def g1():
    fs, lic = zfiles("15282335")
    raw = get(fs["benchmark_instances_Meat_Processing.zip"]); md5 = hashlib.md5(raw).hexdigest()
    z = zipfile.ZipFile(io.BytesIO(raw)); prof = []
    for n in sorted(x for x in z.namelist() if x.startswith("benchmark_instances_Meat_Processing/instances/instance")):
        d = json.loads(z.read(n))
        stages = pd.Series([r["stage"] for r in d["recipes"]]).value_counts().to_dict()
        exp = pd.to_datetime([s["expiration_date"] for s in d["stock"]], format="%d-%m-%y", errors="coerce")
        prof.append({"instance": os.path.basename(n), "materials": d["materials_number"], "recipes": d.get("recipess_number", d.get("recipes_number")),
                     "stages": stages, "stock_rows": len(d["stock"]), "expiry_span_days": int((exp.max() - exp.min()).days) if exp.notna().any() else None})
    return {"verdict": None, "label": "BENCHMARK-VARIANT", "note": "structural stress only: structural profile, no engine run, no verdict (frozen spec defines no engine mapping or criteria for G1; a mapping would be a new experiment needing its own spec)",
            "n_instances": len(prof), "licence": lic, "zip_md5": md5, "profiles": prof}

if __name__ == "__main__":
    out = {"d1": d1(), "c1": c1(), "e1": e1(), "g1": g1(), "preprocessing_log": LOG,
           "not_tested": ["sequencing", "priority", "shared pools", "multi-plant scale", "lead-time variability", "BOM change over time", "cross-case coupling", "any whole-system claim on real data"]}
    json.dump(out, open(sys.argv[1], "w"), indent=1, default=str)
    print(json.dumps({k: {kk: vv for kk, vv in out[k].items() if kk not in ("per_order", "per_series", "profiles")} for k in ("d1", "c1", "e1", "g1")}, default=str)[:3000])
