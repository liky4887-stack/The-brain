"""Research-only profiling of candidate real datasets (item 4 follow-up, owner 2026-12-07 12:44).
Descriptive summaries only: NO verdict, NO engine run, downloads never committed. CC0 / CC BY 4.0 only.
python profile.py {z1|t1|l1|c1|m6} OUT.json"""
import hashlib, io, json, sys, urllib.request, zipfile
UA = {"User-Agent": "curl/8.5.0"}
def get(u, timeout=300): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read()

def z1(out):
    import numpy as np, pandas as pd, re
    url = "https://zenodo.org/records/24548679/files/Dataset.zip"
    raw = get(url); md5 = hashlib.md5(raw).hexdigest()
    z = zipfile.ZipFile(io.BytesIO(raw))
    files = [{"name": n, "size": z.getinfo(n).file_size} for n in z.namelist() if not n.endswith("/")]
    def rd_csv(frag):
        return pd.read_csv(io.BytesIO(z.read([n for n in z.namelist() if frag in n and n.endswith(".csv")][0])))
    def rd_npy(frag):
        return np.load(io.BytesIO(z.read([n for n in z.namelist() if frag in n and n.endswith(".npy")][0])), allow_pickle=True)
    summ = {"md5_ok": md5 == "7b61808dfba811506e20f152b302d545", "md5": md5, "files": files}
    # scopes: scope_<X>.txt has "PRODUCTS:" then ids, blank line, "MACHINES:" then ids
    scopes = {}
    for sc in ("4M", "7M", "16M"):
        try:
            txt = z.read(f"Dataset/Basic Info/scope_{sc}.txt").decode()
            prods = txt.split("PRODUCTS:")[1].split("MACHINES:")[0].split()
            machs = txt.split("MACHINES:")[1].split()
            scopes[sc] = {"products": len(prods), "machines": len(machs)}
        except Exception as e:
            scopes[sc] = {"error": str(e)[:200]}
    summ["scopes"] = scopes
    # matrices: 133x133 object arrays, first row/col are component labels, numeric core [1:,1:]
    mats = {}
    for frag, key in (("changeover_time", "changeover_time"), ("changeover_cost", "changeover_cost"), ("crane_occupation", "crane_time")):
        try:
            m = rd_npy(frag)
            core = m[1:, 1:].astype(float)
            labels = [str(x) for x in m[0, 1:]]
            off = core[~np.eye(core.shape[0], dtype=bool)]
            dv = int(len(np.unique(np.round(off, 6))))
            mats[key] = {"shape": list(core.shape), "n_labels": len(labels),
                         "distinct_offdiag_values": dv,
                         "zero_offdiag_share": float(np.mean(off == 0)),
                         "asymmetry_share": float(np.mean(~np.isclose(core, core.T))),
                         "nonzero_offdiag_share": float(np.mean(off != 0)),
                         "min_max_offdiag": [float(off.min()), float(off.max())],
                         "templated_lt10_distinct": bool(dv < 10)}
        except Exception as e:
            mats[key] = {"error": str(e)[:200]}
    summ["matrices"] = mats
    summ["label_note"] = "matrices with <10 distinct values => INFERRED-STANDARD per worker spec 4.2; crane_time templated check included"
    # demands per epoch; epoch seconds from filename suffix, window from the verified mapping file
    dem_files = [n for n in z.namelist() if re.search(r"demands_\d+\.csv$", n)]
    win = {}
    try:
        wm = pd.read_csv(io.BytesIO(z.read("Dataset/demands/rolling_window_mapping_verified.csv")))
        win = {f"{r.period}/{r.reschedule_epoch_sec}": float(r.window_end_sec) for r in wm.itertuples()}
    except Exception:
        pass
    prods_info = rd_csv("products_info")
    subs = rd_csv("sub_parts_info")
    cyc = {str(r.Component): float(r.Cycletime) for r in subs.itertuples()}
    prod_subs = {}
    for r in prods_info.itertuples():
        ids = re.findall(r"Lp\d+", str(getattr(r, "Sub Parts No.", getattr(r, "_5", ""))))
        prod_subs[str(r._1)] = ids
    epochs = {}
    tot_rows = 0; in_win = 0; in14 = 0; slacks = []
    sample = {}
    for n in sorted(dem_files):
        d = pd.read_csv(io.BytesIO(z.read(n)))
        per = n.split("/")[-2]; ep = int(re.search(r"demands_(\d+)\.csv", n).group(1))
        rq = d["req_time_sec"].astype(float); qty = d["Qty"].astype(float)
        we = win.get(f"{per}/{ep}")
        tot_rows += len(d); in14 += int(((rq - ep) <= 14 * 86400).sum())
        if we: in_win += int(((rq > ep) & (rq <= we)).sum())
        for (p, q, t) in zip(d["Product No."].astype(str), qty, rq):
            c = sum(cyc.get(s, 0.0) for s in prod_subs.get(p, []))
            if c > 0: slacks.append(float((t - (ep + q * c)) / 86400.0))
        if len(sample) < 8:
            sample[n.split("/")[-2] + "/" + n.split("/")[-1]] = {"rows": len(d), "due_in_14d_share": float(((rq - ep) <= 14 * 86400).mean()),
                                                                 "due_range_sec": [float(rq.min()), float(rq.max())], "window_end_sec": we}
    sl = np.array(slacks) if slacks else np.array([np.nan])
    summ["demands"] = {"n_files": len(dem_files), "total_rows": tot_rows,
                       "due_in_14d_share_all": float(in14 / tot_rows) if tot_rows else None,
                       "due_in_mapping_window_share_all": float(in_win / tot_rows) if win and tot_rows else None,
                       "mapping_note": "measured mapping file gives window_end = epoch + 864000 s (10 days), while the README text says 14-day look-ahead; both shares reported",
                       "per_file_sample": sample,
                       "slack_days_INFERRED": {"assumption": "earliest finish = epoch + qty * sum(cycletime of the product's sub parts); one of each sub part per unit; disclosed INFERRED",
                                               "n": int(len(slacks)), "median": float(np.nanmedian(sl)), "p10": float(np.nanpercentile(sl, 10)), "negative_share": float(np.nanmean(sl < 0))}}
    # snapshot-to-snapshot demand changes, chronological within period (epoch suffix ascending)
    chg = []
    per_period = {}
    for n in dem_files:
        per_period.setdefault(n.split("/")[-2], []).append(n)
    for key, ns in per_period.items():
        ns = sorted(ns, key=lambda x: int(re.search(r"demands_(\d+)\.csv", x).group(1)))
        for a, b in zip(ns, ns[1:]):
            da = pd.read_csv(io.BytesIO(z.read(a))); db = pd.read_csv(io.BytesIO(z.read(b)))
            pa = da.groupby(da.columns[0])[da.columns[1]].sum(); pb = db.groupby(db.columns[0])[db.columns[1]].sum()
            added = len(set(pb.index) - set(pa.index)); removed = len(set(pa.index) - set(pb.index))
            both = set(pa.index) & set(pb.index); changed = sum(1 for i in both if pa[i] != pb[i])
            chg.append({"period": key, "added": added, "removed": removed, "qty_changed": changed, "common": len(both)})
    summ["snapshot_demand_changes"] = {"note": "chronological pairing (epoch suffix ascending); supersedes the 12:53 run whose pairing was lexicographic", "pairs": chg}
    # tooling shared across machines
    tool = rd_csv("toolings_info")
    am = [c for c in tool.columns if "machine" in c.lower()][0]
    counts = tool[am].astype(str).apply(lambda s: len(re.findall(r"M\d+", s)))
    summ["tooling"] = {"rows": int(len(tool)), "shared_gt1_machine": int((counts > 1).sum()), "machines_per_tool_median": float(counts.median())}
    startish = [n for n in z.namelist() if "execut" in n.lower() or ("actual" in n.lower())]
    summ["executed_start_columns_found"] = sorted(set(startish))[:10]
    json.dump(summ, open(out, "w"), indent=1, default=str); print(json.dumps({k: v for k, v in summ.items() if k not in ("files", "snapshot_demand_changes")}, default=str)[:1800])

def t1(out):
    import numpy as np, pandas as pd, subprocess, tempfile, os
    url = "https://zenodo.org/records/15487235/files/Dataset.rar"
    raw = get(url); md5 = hashlib.md5(raw).hexdigest()
    with tempfile.TemporaryDirectory() as td:
        open(f"{td}/d.rar", "wb").write(raw)
        r = subprocess.run(["bash", "-c", f"cd {td} && (bsdtar -xf d.rar 2>/dev/null || unar -quiet -force-overwrite d.rar >/dev/null 2>&1 || 7zz x -y d.rar >/dev/null 2>&1)"])
        if r.returncode != 0:
            try:
                import libarchive
                with libarchive.file_reader(os.path.join(td, "d.rar")) as es:
                    for e in es:
                        p = os.path.join(td, e.pathname)
                        if e.isdir or e.pathname.endswith("/"):
                            os.makedirs(p, exist_ok=True); continue
                        os.makedirs(os.path.dirname(p), exist_ok=True)
                        with open(p, "wb") as of:
                            for blk in e.get_blocks(): of.write(blk)
            except Exception as e:
                raise RuntimeError(f"no rar extractor available (cli exit {r.returncode}, libarchive: {e})")
        listing = subprocess.run(["find", td, "-type", "f", "-printf", "%P %s\n"], capture_output=True, text=True).stdout
        frames = {}
        for root, _, fs in os.walk(td):
            for f in fs:
                if f.endswith(".csv"):
                    frames[os.path.join(root, f).replace(td + "/", "")] = pd.read_csv(os.path.join(root, f))
    summ = {"md5_ok": md5 == "64008b541a8207b2ad04d985bfc6d7aa", "md5": md5, "files": listing.strip().splitlines()}
    real = None
    for k, d in frames.items():
        if "i100_f5_k10" in k and "jobs" in k.lower():
            real = (k, d); break
    if real is None:
        for k, d in frames.items():
            if "i100_f5_k10" in k: real = (k, d); break
    if real is None:
        for k, d in frames.items():
            if "jobs" in k.lower() and len(d) == 100: real = (k, d); break
    if real:
        k, d = real
        duc = [c for c in d.columns if "due" in c.lower()]; wc = [c for c in d.columns if "weight" in c.lower()]; fc = [c for c in d.columns if "famil" in c.lower()]
        summ["real_instance"] = {"file": k, "rows": len(d), "columns": list(d.columns),
                                 "due_date_range": [str(d[duc[0]].min()), str(d[duc[0]].max())] if duc else None,
                                 "weight_stats": {"min": float(d[wc[0]].min()), "median": float(d[wc[0]].median()), "max": float(d[wc[0]].max())} if wc else None,
                                 "n_families": int(d[fc[0]].nunique()) if fc else None}
    su = [k for k in frames if "setup" in k.lower() and "i100_f5_k10" in k] or [k for k in frames if "setup" in k.lower()]
    if su:
        sdf = frames[su[0]]
        cols = [c.lower() for c in sdf.columns]
        if set(["j1", "j2"]) <= set(cols):  # long format -> square matrix
            vc = sdf.columns[2]
            m = sdf.pivot(index=sdf.columns[0], columns=sdf.columns[1], values=vc).values
        else:
            m = sdf.select_dtypes("number").values
        summ["setup_matrix"] = {"file": su[0], "shape": list(m.shape), "asymmetry_share": float(np.mean(~np.isclose(m, m.T))) if m.shape[0] == m.shape[1] else None, "zero_share": float(np.mean(m == 0)), "distinct_values": int(len(np.unique(m)))}
    json.dump(summ, open(out, "w"), indent=1, default=str); print(json.dumps(summ, default=str)[:1800])

def l1(out):
    import xml.etree.ElementTree as ET
    url = "https://data.4tu.nl/ndownloader/items/35ed7122-966a-484e-a0e1-749b64e3366d/versions/1"
    req = urllib.request.Request(url, headers=UA)
    resp = urllib.request.urlopen(req, timeout=120)
    h = hashlib.md5(); acts = {}; attrs = {}; tmin = None; tmax = None
    vendors = {}; ntr = 0
    class P:  # minimal streaming XES parse
        pass
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        fp = os.path.join(td, "l1.xes")
        with open(fp, "wb") as f:
            while True:
                b = resp.read(1 << 22)
                if not b: break
                h.update(b); f.write(b)
        md5 = h.hexdigest()
        with open(fp, "rb") as chk:
            magic = chk.read(4)
        if magic[:2] == b"PK":  # 4tu ships a zip wrapping the .xes
            import zipfile
            with zipfile.ZipFile(fp) as z:
                names = [n for n in z.namelist() if n.lower().endswith(".xes")]
                with z.open(names[0]) as zi, open(fp + ".x", "wb") as f:
                    import shutil; shutil.copyfileobj(zi, f, 1 << 22)
            os.replace(fp + ".x", fp)
        elif magic[:2] == b"\x1f\x8b":
            import gzip, shutil
            gz = fp + ".gz"; os.rename(fp, gz)
            with gzip.open(gz, "rb") as g, open(fp, "wb") as f:
                shutil.copyfileobj(g, f, 1 << 22)
        for ev, el in ET.iterparse(fp, events=("end",)):
            tag = el.tag.split("}")[-1]
            if tag == "trace":
                ntr += 1; vend = None; create = None; gr = None
                for ch in el:
                    ctag = ch.tag.split("}")[-1]
                    if ctag == "string" and ch.get("key") in ("Vendor", "case:Vendor"):
                        vend = ch.get("value")
                    elif ctag == "event":
                        nm = None; ts = None
                        for a in ch:
                            at = a.tag.split("}")[-1]
                            if at == "string" and a.get("key") == "concept:name": nm = a.get("value"); acts[nm] = acts.get(nm, 0) + 1
                            elif at == "date" and a.get("key") == "time:timestamp": ts = a.get("value")
                            elif a.get("key") not in (None, "concept:name", "time:timestamp"):
                                attrs[a.get("key")] = attrs.get(a.get("key"), 0) + 1
                        if ts:
                            tmin = ts if tmin is None or ts < tmin else tmin; tmax = ts if tmax is None or ts > tmax else tmax
                            if nm and "create" in nm.lower() and "item" in nm.lower() and create is None: create = ts
                            if nm and "goods receipt" in nm.lower() and gr is None: gr = ts
                if vend:
                    v = vendors.setdefault(vend, {"items": 0, "lead_days": []})
                    v["items"] += 1
                    if create and gr:
                        from datetime import datetime
                        try:
                            d0 = datetime.fromisoformat(create.replace("Z", "+00:00")); d1 = datetime.fromisoformat(gr.replace("Z", "+00:00"))
                            v["lead_days"].append((d1 - d0).total_seconds() / 86400.0)
                        except Exception: pass
                el.clear()
    import numpy as np
    vend_out = {}
    for k, v in vendors.items():
        if len(v["lead_days"]) >= 30:
            a = np.array(v["lead_days"])
            vend_out[k] = {"items": v["items"], "n_lead": len(a), "median_days": float(np.median(a)), "p90_days": float(np.percentile(a, 90))}
    promised = [k for k in attrs if any(w in k.lower() for w in ("promis", "schedul", "delivery", "due"))]
    summ = {"md5_ok": md5 == "4eb909242351193a61e1c15b9c3cc814", "md5": md5, "n_traces": ntr,
            "n_activities": len(acts), "activities": dict(sorted(acts.items(), key=lambda kv: -kv[1])),
            "attribute_names_top": dict(sorted(attrs.items(), key=lambda kv: -kv[1])[:40]),
            "promised_date_like_attributes": promised, "timestamp_range": [tmin, tmax],
            "vendors_ge30": vend_out, "n_vendors_ge30": len(vend_out)}
    json.dump(summ, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: summ[k] for k in ("md5_ok", "n_traces", "n_activities", "promised_date_like_attributes", "timestamp_range", "n_vendors_ge30")}, default=str))

def c1(out):
    try:
        raw = get("https://data.mendeley.com/public-api/zip/kg63y3j7pd/download/1", timeout=90)
        ok = raw[:4] == b"PK\x03\x04"
    except Exception:
        raw = b""; ok = False
    if not ok:
        summ = {"status": "INSUFFICIENT (unreadable)", "detail": "Mendeley public-api/zip not returning a zip"}
    else:
        import pandas as pd, numpy as np
        z = zipfile.ZipFile(io.BytesIO(raw))
        detail = {}
        for n in z.namelist():
            if not n.endswith((".xlsx", ".xls")):
                continue
            xl = pd.ExcelFile(io.BytesIO(z.read(n)))
            sd = {}
            for s in xl.sheet_names:
                df = xl.parse(s)
                ent = {"rows": len(df), "columns": [str(c) for c in df.columns]}
                dcols = [c for c in df.columns if any(k in str(c).lower() for k in ("date", "due", "delivery", "lead"))]
                dd = {}
                for c in dcols:
                    v = pd.to_datetime(df[c], errors="coerce")
                    if v.notna().mean() > 0.5:
                        dd[str(c)] = [str(v.min()), str(v.max()), int(v.notna().sum())]
                    else:
                        dd[str(c)] = {"non_date_sample": [str(x) for x in df[c].dropna().head(3)]}
                if dd: ent["date_like_columns"] = dd
                sd[s] = ent
            detail[n] = sd
        # alternatives structure: look for product->machine/alternative mappings in any sheet
        alt_note = {}
        for n, sd in detail.items():
            for s, ent in sd.items():
                cols = [c.lower() for c in ent["columns"]]
                if any("altern" in c or "machine" in c or "resource" in c for c in cols):
                    alt_note[f"{n}::{s}"] = ent["columns"]
        summ = {"status": "readable", "zip_bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(), "sheets_detail": detail, "alternative_candidate_sheets": alt_note}
    json.dump(summ, open(out, "w"), indent=1, default=str); print(json.dumps(summ, default=str)[:1500])

M6_IDS = ["vgb5k3bvpn", "7x5t3rxx5f", "dhgbssb8ns", "h66hb89k6z", "sb2gxwmt7y", "ssb5j8f5sz"]

def m6(out):
    """Reopened 2026-12-07 13:29 EET as PROFILING ONLY (the 00:24-03:03 502 outage has cleared; C1 read fine at 12:53).
    No engine run on these without its own approved spec."""
    import pandas as pd
    res = {}
    for i, mid in enumerate(M6_IDS):
        key = f"m{i+1}_{mid}"
        try:
            raw = get(f"https://data.mendeley.com/public-api/zip/{mid}/download/1", timeout=180)
            if raw[:4] != b"PK\x03\x04":
                res[key] = {"status": "INSUFFICIENT (unreadable)", "bytes": len(raw)}; continue
            z = zipfile.ZipFile(io.BytesIO(raw))
            files = []
            for n in z.namelist():
                if n.endswith("/"): continue
                ent = {"name": n, "size": z.getinfo(n).file_size}
                try:
                    if n.endswith(".csv") and ent["size"] < 200_000_000:
                        df = pd.read_csv(io.BytesIO(z.read(n)), nrows=100000)
                        ent["rows_capped100k"] = len(df); ent["columns"] = [str(c) for c in df.columns][:30]
                    elif n.endswith((".xlsx", ".xls")) and ent["size"] < 100_000_000:
                        xl = pd.ExcelFile(io.BytesIO(z.read(n)))
                        ent["sheets"] = {s: {"rows": len(xl.parse(s)), "columns": [str(c) for c in xl.parse(s, nrows=1).columns][:30]} for s in xl.sheet_names[:10]}
                except Exception as e:
                    ent["parse_error"] = str(e)[:120]
                files.append(ent)
            res[key] = {"status": "readable", "zip_bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(), "files": files[:50]}
        except Exception as e:
            res[key] = {"status": "INSUFFICIENT (unreadable)", "detail": str(e)[:200]}
    json.dump(res, open(out, "w"), indent=1, default=str)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "files"} for k, v in res.items()}, default=str)[:1500])

if __name__ == "__main__":
    globals()[sys.argv[1]](sys.argv[2])
