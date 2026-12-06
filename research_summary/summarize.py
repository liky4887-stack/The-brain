"""Research only. Download a public dataset (Zenodo record or Mendeley dataset) and write ONLY a JSON
summary per file: entries, columns, row counts, date range, units seen in headers, null counts.
The data is never committed. python summarize.py zenodo|mendeley ID OUTDIR"""
import csv, io, json, os, re, sys, urllib.request, zipfile, datetime as dt

CAP = 300 * 1024 * 1024
UA = {"User-Agent": "Mozilla/5.0 (research-summary)"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}([ T]\d{2}:\d{2}(:\d{2})?)?")


def get(url, path=None):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        if path is None:
            return r.read()
        n = 0
        with open(path, "wb") as f:
            while True:
                b = r.read(1 << 20)
                if not b:
                    break
                n += len(b)
                if n > CAP:
                    raise RuntimeError("over size cap")
                f.write(b)
        return n


def units(cols):
    out = {}
    for c in cols:
        m = re.search(r"[\(\[]([^\)\]]{1,20})[\)\]]", str(c))
        if m:
            out[str(c)] = m.group(1)
    return out


def summarize_rows(header, rows_iter):
    import statistics
    n, nulls, dmin, dmax = 0, [0] * len(header), {}, {}
    distinct = [set() for _ in header]
    over = [False] * len(header)
    nums = [[] for _ in header]
    kinds = [set() for _ in header]
    sample = []
    for row in rows_iter:
        n += 1
        if len(sample) < 3:
            sample.append([str(v)[:60] for v in row[: len(header)]])
        for i, v in enumerate(row[: len(header)]):
            if v is None or str(v).strip() == "" or str(v).strip().lower() in ("nan", "null", "na", "n/a"):
                nulls[i] += 1
                continue
            s = v.isoformat() if hasattr(v, "isoformat") else str(v)
            if hasattr(v, "isoformat") or DATE_RE.match(s):
                kinds[i].add("date")
                k = header[i]
                dmin[k] = min(dmin.get(k, s), s)
                dmax[k] = max(dmax.get(k, s), s)
                continue
            try:
                x = float(v)
                kinds[i].add("number")
                if len(nums[i]) < 2000000:
                    nums[i].append(x)
            except (TypeError, ValueError):
                kinds[i].add("text")
            if not over[i]:
                distinct[i].add(s)
                if len(distinct[i]) >= 500:
                    over[i] = True
    stats, dist = {}, {}
    for i, h in enumerate(header):
        if nums[i]:
            stats[h] = {"min": min(nums[i]), "median": statistics.median(nums[i]), "max": max(nums[i])}
        if "text" in kinds[i]:
            dist[h] = {"distinct": ">=500" if over[i] else len(distinct[i])}
            if not over[i] and len(distinct[i]) < 30:
                dist[h]["values"] = sorted(distinct[i])
    return {"columns": header, "row_count": n, "dtypes": {h: sorted(kinds[i]) for i, h in enumerate(header)},
            "null_counts": dict(zip(header, nulls)),
            "date_range": {k: [dmin[k], dmax[k]] for k in dmin}, "numeric_stats": stats,
            "text_distinct": dist, "units_in_headers": units(header), "sample_rows_max3": sample,
            "note_excel_serials": "numeric columns that are Excel serial dates are not converted here"}


def summ_bytes(name, data):
    low = name.lower()
    if low.endswith((".csv", ".tsv", ".txt", ".dat")):
        text = data.decode("utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:5000], delimiters=",;\t|")
        except Exception:
            dialect = csv.excel
        rd = csv.reader(io.StringIO(text), dialect)
        try:
            header = next(rd)
        except StopIteration:
            return {"note": "empty"}
        s = summarize_rows(header, rd)
        s["delimiter"] = getattr(dialect, "delimiter", ",")
        return s
    if low.endswith((".xlsx", ".xlsm")):
        import openpyxl
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheets = {}
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            try:
                header = [str(h) if h is not None else f"col{i}" for i, h in enumerate(next(it))]
            except StopIteration:
                sheets[ws.title] = {"note": "empty"}
                continue
            sheets[ws.title] = summarize_rows(header, it)
        return {"sheets": sheets}
    if low.endswith(".json"):
        try:
            j = json.loads(data)
            return {"json_top_type": type(j).__name__, "len": len(j), "keys": list(j)[:30] if isinstance(j, dict) else None}
        except Exception as e:
            return {"note": f"json parse failed: {e}"}
    return {"note": "not parsed (type)", "bytes": len(data)}


def handle_file(name, path, out, url=None):
    import hashlib
    size = os.path.getsize(path)
    rec = {"file": name, "url": url, "http_status": 200, "bytes": size, "md5": hashlib.md5(open(path, "rb").read()).hexdigest()}
    try:
        if name.lower().endswith(".zip"):
            z = zipfile.ZipFile(path)
            ent = []
            for zi in z.infolist():
                e = {"entry": zi.filename, "bytes": zi.file_size}
                if not zi.is_dir() and zi.file_size < 150 * 1024 * 1024:
                    try:
                        e.update(summ_bytes(zi.filename, z.read(zi)))
                    except Exception as ex:
                        e["error"] = repr(ex)[:300]
                ent.append(e)
            rec["entries"] = ent
        elif size < 150 * 1024 * 1024:
            rec.update(summ_bytes(name, open(path, "rb").read()))
        else:
            rec["note"] = "over 150 MB, not parsed"
    except Exception as ex:
        rec["error"] = repr(ex)[:300]
    out.append(rec)


def main(kind, rid, outdir):
    os.makedirs(outdir, exist_ok=True)
    res = {"source": kind, "id": rid, "files": [], "errors": []}
    tmp = "/tmp/dl"
    os.makedirs(tmp, exist_ok=True)
    try:
        if kind == "zenodo":
            meta = json.loads(get(f"https://zenodo.org/api/records/{rid}"))
            md = meta.get("metadata", {})
            res["title"], res["license"] = md.get("title"), (md.get("license") or {}).get("id")
            res["publication_date"], res["access"] = md.get("publication_date"), meta.get("metadata", {}).get("access_right")
            res["url"] = meta.get("links", {}).get("self_html")
            for f in meta.get("files", []):
                p = os.path.join(tmp, re.sub(r"[^\w.\-]", "_", f["key"]))
                try:
                    get(f["links"]["self"], p)
                    handle_file(f["key"], p, res["files"], f["links"]["self"])
                except Exception as ex:
                    res["errors"].append({"file": f["key"], "error": repr(ex)[:300]})
                finally:
                    if os.path.exists(p):
                        os.remove(p)
        else:
            got = False
            for v in range(1, 7):
                p = os.path.join(tmp, f"{rid}.zip")
                try:
                    get(f"https://data.mendeley.com/public-api/zip/{rid}/download/{v}", p)
                    if not zipfile.is_zipfile(p):
                        res["errors"].append({"version": v, "error": "response is not a zip (bytes=%d)" % os.path.getsize(p)})
                        continue
                    res.setdefault("mendeley_versions_downloaded", []).append(v)
                    handle_file(f"{rid}-v{v}.zip", p, res["files"], f"https://data.mendeley.com/public-api/zip/{rid}/download/{v}")
                    got = True
                except Exception as ex:
                    res["errors"].append({"version": v, "error": repr(ex)[:200]})
                finally:
                    if os.path.exists(p):
                        os.remove(p)
            res["downloaded"] = got
            try:
                res["landing"] = f"https://data.mendeley.com/datasets/{rid}"
            except Exception:
                pass
    except Exception as ex:
        res["errors"].append({"fatal": repr(ex)[:300]})
    json.dump(res, open(os.path.join(outdir, f"{kind}-{rid}.json"), "w"), indent=1, default=str)
    print(json.dumps({k: res[k] for k in ("source", "id", "errors")}, default=str)[:500], len(res["files"]), "files")


if __name__ == "__main__":
    main(*sys.argv[1:4])
