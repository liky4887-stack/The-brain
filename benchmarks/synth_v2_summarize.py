"""SYNTHETIC v2: summarize many digest files (measurement only).
python benchmarks/synth_v2_summarize.py OUT.json FILE [FILE ...]   (file name stem = tag, e.g. base-1, head-2, cap-1)"""
import json
import os
import sys


def main(out, files):
    rows = []
    for f in files:
        d = json.load(open(f))
        rows.append({"file": os.path.basename(f), "assignments_sha256": d["assignments_sha256"],
                     "bucket_qty_sha256": d["bucket_qty_sha256_per_window"],
                     "windows": d["windows"], "kpis_sha": __import__("hashlib").sha256(json.dumps(d["kpis"], sort_keys=True).encode()).hexdigest(),
                     "node_cap": d.get("node_cap"), "code": os.path.dirname(d["brain_core_path"])})
    groups = {}
    for r in rows:
        g = r["file"].split("-")[0]
        groups.setdefault(g, []).append(r)
    summ = {}
    for g, rs in groups.items():
        summ[g] = {"runs": len(rs),
                   "distinct_assignment_digests": sorted({r["assignments_sha256"][:10] for r in rs}),
                   "distinct_bucket_qty_digests": len({json.dumps(r["bucket_qty_sha256"]) for r in rs}),
                   "distinct_window_records": len({json.dumps(r["windows"]) for r in rs}),
                   "per_run": [[r["file"], r["assignments_sha256"][:10], [w[1][:14] for w in r["windows"]], [w[2][:10] for w in r["windows"]], [w[0][-26:] for w in r["windows"]]] for r in rs]}
    json.dump({"summary": summ, "rows": rows}, open(out, "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
