#!/usr/bin/env python3
"""INDEPENDENT checker for JSP solutions. No solver imports.
Re-parses the raw jobshop1.txt instance block, verifies per-job operation
order and machine non-overlap, recomputes the makespan, and requires it to
equal the solver-reported objective exactly."""
import json, os

PINNED = ["ft06", "ft10", "la01", "la02", "la16", "orb01"]

def parse_block(path, name):
    txt = open(path).read()
    for b in txt.split("+++"):
        lines = [l.strip() for l in b.splitlines() if l.strip()]
        for i, l in enumerate(lines):
            if l == f"instance {name}":
                for j in range(i + 1, len(lines)):
                    p = lines[j].split()
                    if len(p) == 2 and all(x.isdigit() for x in p):
                        n, m = int(p[0]), int(p[1])
                        rows = []
                        for k in range(j + 1, j + 1 + n):
                            v = [int(x) for x in lines[k].split()]
                            rows.append([(v[t], v[t + 1]) for t in range(0, 2 * m, 2)])
                        return n, m, rows
    raise KeyError(name)

def check(path, name, sol):
    n, m, rows = parse_block(path, name)
    if sol["starts"] is None:
        return {"verdict": "SKIP", "reason": "no solution claimed"}
    errs = []
    st = {}
    for j in range(n):
        for o in range(m):
            key = f"{j},{o}"
            if key not in sol["starts"]:
                errs.append(f"missing start {key}")
            else:
                st[(j, o)] = int(sol["starts"][key])
    if errs:
        return {"verdict": "FAIL", "errors": errs}
    for j in range(n):
        for o in range(m - 1):
            if st[(j, o + 1)] < st[(j, o)] + rows[j][o][1]:
                errs.append(f"job {j} order violated op {o}->{o+1}")
    per_machine = {}
    for j in range(n):
        for o in range(m):
            per_machine.setdefault(rows[j][o][0], []).append((j, o))
    for mach, ops in per_machine.items():
        seq = sorted(ops, key=lambda x: st[x])
        for a, b in zip(seq, seq[1:]):
            if st[b] < st[a] + rows[a[0]][a[1]][1]:
                errs.append(f"machine {mach} overlap {a} vs {b}")
    recomputed = max(st[(j, m - 1)] + rows[j][m - 1][1] for j in range(n))
    if recomputed != int(sol["objective"]):
        errs.append(f"makespan mismatch: recomputed {recomputed} vs reported {sol['objective']}")
    return {"verdict": "PASS" if not errs else "FAIL", "recomputed_makespan": recomputed,
            "errors": errs[:10]}

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--results", required=True)
    args = ap.parse_args()
    verdicts = {}
    for name in PINNED:
        sol = json.load(open(os.path.join(args.results, f"{name}.json")))
        v = check(os.path.join(args.data, "jobshop1.txt"), name, sol)
        v["instance"] = name
        verdicts[name] = v
        print(name, v["verdict"], v.get("recomputed_makespan", "-"), flush=True)
    json.dump(verdicts, open(os.path.join(args.results, "jsp_check_verdicts.json"), "w"), indent=1)
