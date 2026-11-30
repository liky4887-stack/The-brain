"""SYNTHETIC v2: solve repeatability. Runs the digest N times as fresh processes on the SAME code, inputs and
settings (no seed, thread or solver change) and reports what differs between runs.
python benchmarks/synth_v2_repeat.py OUT.json WORKDIR N SEED UTIL WINDOW"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main(out, work, n, seed, util, window):
    runs = []
    for i in range(n):
        f = os.path.join(work, f"rep{i}.json")
        os.makedirs(work, exist_ok=True)
        subprocess.run([sys.executable, os.path.join(HERE, "synth_v2_digest.py"), f, os.path.join(work, f"in{i}"),
                        str(seed), str(util), str(window)], check=True, stdout=subprocess.DEVNULL)
        runs.append(json.load(open(f)))
    base = runs[0]
    rows = []
    for i, r in enumerate(runs):
        diff = [(a, b) for a, b in zip(base["assignments"], r["assignments"]) if a != b]
        rows.append({"run": i, "assignments_sha256": r["assignments_sha256"], "full_digest_sha256": r["digest_sha256"],
                     "lots": r["lots"], "bucket_qty_sha256_per_window": r["bucket_qty_sha256_per_window"], "windows": r["windows"], "kpis": r["kpis"],
                     "lots_differing_from_run0": len(diff) + abs(len(base["assignments"]) - len(r["assignments"])),
                     "first_differences_vs_run0": [[a, b] for a, b in diff[:4]],
                     "kpi_keys_differing_from_run0": [k for k in base["kpis"] if base["kpis"][k] != r["kpis"].get(k)]})
    variants = {}
    for r in runs:
        variants.setdefault(r["assignments_sha256"], {"assignments": r["assignments"], "bucket_qty": r["bucket_qty"], "runs": 0})["runs"] += 1
    summ = {"distinct_bucket_qty_digest_sets(HiGHS stage output)": len({json.dumps(r["bucket_qty_sha256_per_window"]) for r in runs}),
            "assignment_variants_full": variants,"n": n, "seed": seed, "util": util, "window": window,
            "distinct_assignment_digests": len({r["assignments_sha256"] for r in runs}),
            "distinct_window_records(status,objective,gap,seq_status)": len({json.dumps(r["windows"]) for r in runs}),
            "distinct_kpi_sets": len({json.dumps(r["kpis"], sort_keys=True) for r in runs}),
            "distinct_full_digests": len({r["digest_sha256"] for r in runs}), "runs": rows}
    json.dump(summ, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k not in ("runs", "assignment_variants_full")}))
    for r in rows:
        print(r["run"], r["assignments_sha256"][:12], [b[:8] for b in r["bucket_qty_sha256_per_window"]], "lots differing from run0:", r["lots_differing_from_run0"], "kpi keys differing:", r["kpi_keys_differing_from_run0"])


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], int(a[3]), int(a[4]), float(a[5]), int(a[6]))
