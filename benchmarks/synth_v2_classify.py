"""SYNTHETIC v2: classify which solver/stage produced each output and the status of each solve (measurement).
python benchmarks/synth_v2_classify.py LABEL OUT.json FILE [FILE ...]  (digest files made with SYNTH_TRACE=1)"""
import json
import os
import sys
from collections import Counter


def key(c):
    return (c["solver"], c["caller"], str(c["status"]), c["objective"], c.get("best_bound"), c.get("mip_gap"))


def main(label, out, files):
    ds = [(os.path.basename(f), json.load(open(f))) for f in files]
    stages = Counter()
    for _, d in ds[:1]:
        for c in d["solver_trace"]:
            stages[(c["solver"], c["caller"], c["status"] if c["solver"] == "CP-SAT" else c["message"][-34:])] += 1
    ref_name, ref = ds[0]
    res = {"label": label, "stages_in_first_run": [[list(k), v] for k, v in stages.items()],
           "cpsat_statuses_all_runs": dict(Counter(c["status"] for _, d in ds for c in d["solver_trace"] if c["solver"] == "CP-SAT")),
           "cpsat_workers_param_values": sorted({c["num_workers_param"] for _, d in ds for c in d["solver_trace"] if c["solver"] == "CP-SAT"}),
           "highs_calls": [[n, [(c["message"][-30:], c["mip_gap"][:10], c["mip_node_count"], c["objective"][:14]) for c in d["solver_trace"] if c["solver"].startswith("HiGHS")]] for n, d in ds[:1]],
           "runs": []}
    for n, d in ds:
        tr, rt = d["solver_trace"], ref["solver_trace"]
        row = {"file": n, "assignments_sha": d["assignments_sha256"][:10], "calls": len(tr),
               "same_call_count_as_ref": len(tr) == len(rt), "bucket_qty_same_as_ref": d["bucket_qty_sha256_per_window"] == ref["bucket_qty_sha256_per_window"]}
        if len(tr) == len(rt):
            diff = [i for i, (x, y) in enumerate(zip(tr, rt)) if key(x) != key(y)]
            row["calls_differing_status_or_objective_or_gap"] = [[i, tr[i]["solver"], tr[i]["status"], tr[i]["objective"], rt[i]["status"], rt[i]["objective"]] for i in diff]
        cpsat_non_opt = [c["status"] for c in tr if c["solver"] == "CP-SAT" and c["status"] != "OPTIMAL"]
        row["cpsat_non_optimal_statuses"] = cpsat_non_opt
        res["runs"].append(row)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1)[:6000])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
