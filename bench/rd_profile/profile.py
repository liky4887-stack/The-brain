"""Research-only profiling of candidate real datasets (item 4 follow-up, owner 2026-12-07 12:44).
Descriptive summaries only: NO verdict, NO engine run, downloads never committed. CC0 / CC BY 4.0 only.
python profile.py {z1|t1|l1|c1} OUT.json"""
import hashlib, io, json, sys, urllib.request, zipfile
UA = {"User-Agent": "curl/8.5.0"}
def get(u, timeout=300): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=timeout).read()

def z1(out):
    import numpy as np, pandas as pd
    url = "https://zenodo.org/records/24548679/files/Dataset.zip"
    raw = get(url); md5 = hashlib.md5(raw).hexdigest()
    z = zipfile.ZipFile(io.BytesIO(raw))
    files = [{"name": n, "size": z.getinfo(n).file_size} for n in z.namelist() if not n.endswith("/")]
    def rd_csv(frag):
        return pd.read_csv(io.BytesIO(z.read([n for n in z.namelist() if frag in n and n.endswith(".csv")][0])))
    def rd_npy(frag):
        return np.load(io.BytesIO(z.read([n for n in z.namelist() if frag in n and n.endswith(".npy")][0])))
    summ = {"md5_ok": md5 == "7b61808dfba811506e20f152b302d545", "md5": md5, "files": files}
    scopes = {}
    for sc in ("4M", "7M", "16M"):
        try:
            prods = rd_csv(f"Basic Info/{sc}/products")
            subs = rd_csv(f"Basic Info/{sc}/sub_parts")
            scopes[sc] = {"products": len(prods), "sub_parts": len(subs)}
        except Exception as e:
            scopes[sc] = {"error": str(e)[:200]}
    summ["scopes"] = scopes
    # changeover matrices
    mats = {}
    for frag, key in (("changeover_time", "changeover_time"), ("changeover_cost", "changeover_cost"), ("crane_occupation", "crane_time")):
        try:
            m = rd_npy(frag)
            off = m[~np.eye(m.shape[0], dtype=bool)]
            asym = float(np.mean(~np.isclose(m, m.T)))
            mats[key] = {"shape": list(m.shape), "distinct_values": int(len(np.unique(np.round(m, 6)))),
                         "zero_offdiag_share": float(np.mean(off == 0)), "asymmetry_share": asym,
                         "nonzero_share": float(np.mean(m != 0)),
                         "templated_lt10_distinct": bool(len(np.unique(np.round(m, 6))) < 10)}
        except Exception as e:
            mats[key] = {"error": str(e)[:200]}
    summ["matrices"] = mats
    summ["label_note"] = "matrices with <10 distinct values => INFERRED-STANDARD per worker spec 4.2"
    # demands per epoch
    dem_files = [n for n in z.namelist() if "demand" in n.lower() and n.endswith(".csv")]
    epochs = {}
    for n in sorted(dem_files):
        d = pd.read_csv(io.BytesIO(z.read(n)))
        cols = {c.lower(): c for c in d.columns}
        qty = cols.get("qty"); req = [c for c in d.columns if "req_time" in c]
        row = {"rows": len(d)}
        if req:
            rq = d[req[0]].astype(float)
            row["due_in_14d_share"] = float(np.mean(rq <= 14 * 86400))
            row["due_range_sec"] = [float(rq.min()), float(rq.max())]
        epochs[n.split("/")[-1]] = row
    summ["demands"] = {"n_files": len(dem_files), "per_file_sample": dict(list(epochs.items())[:8]), "total_rows": int(sum(v["rows"] for v in epochs.values()))}
    # snapshot-to-snapshot demand change share (same product across consecutive snapshots of one period)
    chg = []
    try:
        per_period = {}
        for n in dem_files:
            key = n.split("/")[-2] if "/" in n else "root"
            per_period.setdefault(key, []).append(n)
        for key, ns in per_period.items():
            ns = sorted(ns)
            for a, b in zip(ns, ns[1:]):
                da = pd.read_csv(io.BytesIO(z.read(a))); db = pd.read_csv(io.BytesIO(z.read(b)))
                pa = da.groupby(da.columns[0])[da.columns[1]].sum(); pb = db.groupby(db.columns[0])[db.columns[1]].sum()
                added = len(set(pb.index) - set(pa.index)); removed = len(set(pa.index) - set(pb.index))
                both = set(pa.index) & set(pb.index); changed = sum(1 for i in both if pa[i] != pb[i])
                chg.append({"period": key, "added": added, "removed": removed, "qty_changed": changed, "common": len(both)})
    except Exception as e:
        chg = [{"error": str(e)[:200]}]
    summ["snapshot_demand_changes"] = chg
    # tooling shared across machines + executed-start-time check
    try:
        tool = rd_csv("toolings_info")
        tc = [c for c in tool.columns if "machine" in c.lower()]
        shared = int(sum(tool[c].astype(str).str.contains(r"[,;/| ]", regex=True).sum() for c in tc)) if tc else None
        summ["tooling_shared_rows"] = shared if shared else int(tool.astype(str).apply(lambda s: s.str.contains(r"[,;/]").any()).any(axis=1).sum())
    except Exception as e:
        summ["tooling_shared_rows"] = f"error: {str(e)[:150]}"
    startish = [n for n in z.namelist() for c in [n.lower()] if "execut" in c or "actual" in c or "start" in c.replace("earliest", "")]
    summ["executed_start_columns_found"] = sorted(set(startish))[:10]
    json.dump(summ, open(out, "w"), indent=1, default=str); print(json.dumps({k: v for k, v in summ.items() if k != "files"}, default=str)[:1800])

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
    import urllib.error
    try:
        raw = get("https://data.mendeley.com/public-api/zip/kg63y3j7pd/download/1", timeout=90)
        ok = raw[:4] == b"PK\x03\x04"
    except Exception as e:
        raw = b""; ok = False
    if not ok:
        summ = {"status": "INSUFFICIENT (unreadable)", "detail": "Mendeley public-api/zip still not returning a zip (HTTP 502 outage since 2026-12-07 00:24 EET)"}
    else:
        z = zipfile.ZipFile(io.BytesIO(raw))
        import pandas as pd
        sheets = {}
        for n in z.namelist():
            try:
                if n.endswith((".xlsx", ".xls")):
                    xl = pd.ExcelFile(io.BytesIO(z.read(n)))
                    sheets[n] = {s: len(xl.parse(s)) for s in xl.sheet_names}
                elif n.endswith(".csv"):
                    sheets[n] = {"csv_rows": len(pd.read_csv(io.BytesIO(z.read(n))))}
            except Exception as e:
                sheets[n] = {"error": str(e)[:120]}
        summ = {"status": "readable", "zip_bytes": len(raw), "md5": hashlib.md5(raw).hexdigest(), "sheets": sheets}
    json.dump(summ, open(out, "w"), indent=1, default=str); print(json.dumps(summ, default=str)[:1500])

if __name__ == "__main__":
    globals()[sys.argv[1]](sys.argv[2])
