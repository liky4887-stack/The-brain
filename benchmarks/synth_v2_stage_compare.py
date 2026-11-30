"""SYNTHETIC v2: which stage differs between two digest files (same code run twice). Measurement only.
python benchmarks/synth_v2_stage_compare.py LABEL A.json B.json OUT.json"""
import json
import sys
from collections import Counter


def tot(asg):
    c = Counter()
    for t in asg:
        c[(t[1], t[2], t[0])] += float(t[3])
    return c


def main(label, fa, fb, out):
    a, b = json.load(open(fa)), json.load(open(fb))
    ta, tb = tot(a["assignments"]), tot(b["assignments"])
    diff_keys = sorted(k for k in set(ta) | set(tb) if abs(ta[k] - tb[k]) > 1e-6)
    r = {"label": label, "code_a": a["brain_core_path"], "code_b": b["brain_core_path"],
         "stage1_highs_bucket_qty_identical": a["bucket_qty_sha256_per_window"] == b["bucket_qty_sha256_per_window"],
         "bucket_status_objective_gap_seqstatus_identical": a["windows"] == b["windows"],
         "windows_a": a["windows"], "windows_b": b["windows"],
         "stage2_assignments_identical": a["assignments_sha256"] == b["assignments_sha256"],
         "lots_a": a["lots"], "lots_b": b["lots"],
         "lots_differing_positionwise": sum(1 for x, y in zip(a["assignments"], b["assignments"]) if x != y),
         "qty_per_day_sku_line_identical": not diff_keys, "differing_day_sku_line": [list(k) for k in diff_keys[:10]],
         "kpis_identical_exact": a["kpis"] == b["kpis"],
         "assignments_sha256_a": a["assignments_sha256"], "assignments_sha256_b": b["assignments_sha256"]}
    json.dump(r, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if not k.startswith("windows_")}))


if __name__ == "__main__":
    main(*sys.argv[1:5])
