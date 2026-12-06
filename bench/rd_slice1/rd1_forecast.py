"""RD-SLICE-1 forecast cases W1 (Wangsa Original) and M1 (MEVGAL). Criteria frozen by the owner 2026-12-07 (see docs).
Engine = brain_core.forecast.forecast (default tune=True, season 7), rolling one-step-ahead over the test window with
actuals up to the previous day (IMPLEMENTATION CHOICE, disclosed: spec did not say rolling vs fixed for the engine).
Baselines as frozen: W1 = mean of same weekday over last 4 weeks of train, held fixed; M1 = value 7 days earlier.
python rd1_forecast.py OUT.json"""
import hashlib, io, json, os, sys, urllib.request, zipfile, warnings
import numpy as np, pandas as pd
from scipy.stats import ks_2samp
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "packages", "brain-core"))
from brain_core.forecast import forecast  # noqa: E402
UA = {"User-Agent": "curl/8.5.0"}
LOG = []


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180).read()


def zenodo_files(rid):
    m = json.loads(get(f"https://zenodo.org/api/records/{rid}"))
    return {f["key"]: (f["links"]["self"], f["checksum"]) for f in m["files"]}, m["metadata"].get("license", {}).get("id")


def mase_parts(train, test, pred):
    sc = np.mean(np.abs(train[7:] - train[:-7])) if len(train) > 7 else 0.0
    mae = float(np.mean(np.abs(test - pred)))
    return mae, float(sc)


def drift(train, test):
    ks = ks_2samp(train, test)
    return {"train_mean": float(np.mean(train)), "test_mean": float(np.mean(test)), "train_std": float(np.std(train)), "test_std": float(np.std(test)),
            "train_zero_share": float(np.mean(train == 0)), "test_zero_share": float(np.mean(test == 0)), "ks_stat": float(ks.statistic), "ks_p": float(ks.pvalue)}


def engine_roll(train, test):
    h = list(train); out = []
    for y in test:
        out.append(forecast(h, 7).mean); h.append(float(y))
    return np.array(out)


def summarize(rows):
    ok = [r for r in rows if r.get("mase_engine") is not None]
    return {"n_series": len(rows), "n_excluded_zero_scale": len(rows) - len(ok),
            "median_mase_engine": float(np.median([r["mase_engine"] for r in ok])) if ok else None,
            "median_mase_baseline": float(np.median([r["mase_baseline"] for r in ok])) if ok else None,
            "n_engine_better": sum(1 for r in ok if r["mase_engine"] < r["mase_baseline"]), "n_compared": len(ok)}


def w1():
    files, lic = zenodo_files("22263092")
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
    rows = []
    for p in daily.columns:
        tr = daily.loc[tr_idx, p].values.astype(float); te = daily.loc[te_idx, p].values.astype(float)
        if (tr > 0).sum() < 20:
            continue
        # baseline: mean of same weekday over last 4 weeks of train, held fixed
        last = daily.loc[tr_idx[-28:], p]; wd = last.groupby(last.index.dayofweek).mean()
        base = np.array([wd.get(d.dayofweek, 0.0) for d in te_idx])
        eng = engine_roll(tr, te)
        me, sc = mase_parts(tr, te, eng); mb, _ = mase_parts(tr, te, base)
        r = {"product": str(p), "train_sales_days": int((tr > 0).sum()), "mae_engine": me, "mae_baseline": mb, "scale": sc, "drift": drift(tr, te)}
        if sc > 0: r["mase_engine"] = me / sc; r["mase_baseline"] = mb / sc
        else: r["mase_engine"] = r["mase_baseline"] = None
        rows.append(r)
    s = summarize(rows)
    s.update({"products_total_in_SO": int(daily.shape[1]), "train_days": len(tr_idx), "test_days": len(te_idx), "licence": lic, "zip_md5": md5,
              "verdict": "CONFIRM" if s["median_mase_engine"] is not None and s["median_mase_engine"] < s["median_mase_baseline"]
              else ("KILL" if s["median_mase_engine"] is not None else "INSUFFICIENT"),
              "median_drift": {k: float(np.median([r["drift"][k] for r in rows])) for k in ("train_mean", "test_mean", "train_zero_share", "test_zero_share", "ks_stat")} if rows else None,
              "per_series": rows})
    s["verdict_note"] = "forecast part only: W1 CONFIRM needs engine median MASE below baseline; the ROP part is reported separately"
    return s


def m1():
    files, lic = zenodo_files("7853252")
    url, chk = files["Product_Sales_Dataset.zip"]
    raw = get(url); md5 = hashlib.md5(raw).hexdigest()
    z = zipfile.ZipFile(io.BytesIO(raw)); rows = []
    for p in range(1, 8):
        frames = []
        for y in (2020, 2021, 2022):
            nm = [n for n in z.namelist() if n.endswith(f"product {p}/product {p} {y}.xlsx")][0]
            df = pd.read_excel(io.BytesIO(z.read(nm)))
            if df["Year"].isna().any():
                k = int(df["Year"].isna().sum()); df["Year"] = df["Year"].fillna(y)
                LOG.append(f"M1: product {p} {y}: rebuilt {k} null Year cells as {y} by row position (spec: product 5/2022, 88 cells)")
            frames.append(df)
        df = pd.concat(frames, ignore_index=True)
        df["date"] = pd.to_datetime(df["Year"].astype(int).astype(str) + " " + df["Month"].astype(str) + " " + df["Day"].astype(str), format="mixed", errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date")
        tr = df[df.date <= "2021-12-31"].daily_unit_sales.values.astype(float); te = df[df.date >= "2022-01-01"].daily_unit_sales.values.astype(float)
        full = list(tr) + list(te)
        base = np.array([full[len(tr) + i - 7] for i in range(len(te))])  # value 7 rows (days) earlier, actuals
        eng = engine_roll(tr, te)
        me, sc = mase_parts(tr, te, eng); mb, _ = mase_parts(tr, te, base)
        r = {"product": p, "train_rows": len(tr), "test_rows": len(te), "negatives_kept_train": int((tr < 0).sum()), "negatives_kept_test": int((te < 0).sum()),
             "mae_engine": me, "mae_baseline": mb, "scale": sc, "drift": drift(tr, te)}
        r["mase_engine"] = me / sc if sc > 0 else None; r["mase_baseline"] = mb / sc if sc > 0 else None
        rows.append(r)
    s = summarize(rows)
    kill = s["n_compared"] - s["n_engine_better"]
    s.update({"licence": lic, "zip_md5": md5, "per_series": rows,
              "verdict": "CONFIRM" if s["n_engine_better"] >= 5 else ("KILL" if kill >= 4 else "UNDECIDED"),
              "verdict_note": "M1 CONFIRM if engine better on >=5 of 7 products; KILL if worse on >=4 of 7"})
    return s


if __name__ == "__main__":
    out = {"w1": w1(), "m1": m1(), "preprocessing_log": LOG,
           "engine": "brain_core.forecast.forecast, tune=True, season=7, rolling one-step",
           "not_tested": ["sequencing", "priority", "shared pools", "multi-plant scale", "lead-time variability", "BOM change over time", "cross-case coupling", "any whole-system claim on real data"]}
    json.dump(out, open(sys.argv[1], "w"), indent=1, default=str)
    print(json.dumps({"w1": {k: out["w1"][k] for k in out["w1"] if k != "per_series"}, "m1": {k: out["m1"][k] for k in out["m1"] if k != "per_series"}}, default=str)[:3000])
