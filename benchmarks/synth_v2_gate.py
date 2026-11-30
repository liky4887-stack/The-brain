"""SYNTHETIC v2 verification gate for solve-path digests (decision 2026-11-30 22:11, narrow).

Hard gates on EVERY comparison: per-window bucket status, objective and gap, sequencing status, and KPIs
(equal to 1e-9 relative). Assignment digest: hard gate (bit-identical) EXCEPT for tied / time-limit-stopped
cases, where it is recorded as information only. Tied/time-limit class =
  label in TIED_LABELS (CP-SAT multi-worker day stage; measured 3 of 30 unpinned CI runs diverged on
  base-u80-s11-w7 with identical HiGHS bucket output and identical status/objective/gap), or
  any window whose bucket status is not OPTIMAL (stopped at a time limit).
No solver, default, weight or tolerance is changed by this module; it only compares digest files.
python benchmarks/synth_v2_gate.py LABEL A.json B.json [C.json ...]   (each later file is compared with the first)
"""
import json
import sys

TIED_LABELS = frozenset({"base-u80-s11-w7"})
KPI_RTOL = 1e-9


def kpis_close(x, y):
    return x.keys() == y.keys() and all(
        abs(float(x[k]) - float(y[k])) <= KPI_RTOL * max(1.0, abs(float(x[k]))) for k in x)


def tied_class(label, a, b):
    stopped = any("optimal" not in str(w[0]).lower() for d in (a, b) for w in d["windows"])
    return (label in TIED_LABELS) or stopped


def compare(label, a, b):
    hard, info = [], []
    if a["windows"] != b["windows"]:
        hard.append("window status/objective/gap/seq_status differ")
    if not kpis_close(a["kpis"], b["kpis"]):
        hard.append("KPIs differ beyond 1e-9 relative")
    if a["assignments_sha256"] != b["assignments_sha256"]:
        if tied_class(label, a, b):
            info.append("assignment digest differs (tied/time-limit class; information only)")
        else:
            hard.append("assignment digest differs (bit-identical gate)")
    return {"label": label, "ok": not hard, "hard_failures": hard, "info": info,
            "tied_class": tied_class(label, a, b)}


def main(argv):
    label, files = argv[1], argv[2:]
    ds = [json.load(open(f)) for f in files]
    res = [compare(label, ds[0], d) for d in ds[1:]]
    print(json.dumps(res))
    json.dump(res, open(files[0].rsplit("/", 1)[0] + "/gate.json", "w"), indent=1)
    return 0 if all(r["ok"] for r in res) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
