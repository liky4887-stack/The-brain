#!/usr/bin/env python3
"""INDEPENDENT checker for RCPSP solutions. No solver imports.
Re-parses the raw .sm instance, verifies precedence and renewable-resource
capacity at every time unit, recomputes the makespan, and requires it to
equal the solver-reported objective exactly. Verdicts written to results/."""
import json, os, re, sys

def parse_sm(path):  # independent re-implementation, separate from the adapter
    txt = open(path).read()
    n_jobs = int(re.search(r"jobs \(incl\. supersource/sink \)\s*:\s*(\d+)", txt).group(1))
    horizon = int(re.search(r"horizon\s*:\s*(\d+)", txt).group(1))
    n_renew = int(re.search(r"-\s*renewable\s*:\s*(\d+)", txt).group(1))
    def sec(a, bs):
        i = txt.index(a) + len(a)
        j = min([txt.find(b, i) for b in bs if txt.find(b, i) != -1] or [len(txt)])
        return txt[i:j]
    succ, dur, dem, caps = {}, {}, {}, None
    for ln in sec("PRECEDENCE RELATIONS:", ["REQUESTS/DURATIONS:"]).splitlines():
        p = ln.split()
        if len(p) >= 3 and p[0].isdigit():
            succ[int(p[0])] = [int(x) for x in p[3:3 + int(p[2])]]
    for ln in sec("REQUESTS/DURATIONS:", ["RESOURCEAVAILABILITIES:"]).splitlines():
        p = ln.split()
        if len(p) >= 3 + n_renew and p[0].isdigit():
            dur[int(p[0])] = int(p[2])
            dem[int(p[0])] = [int(x) for x in p[3:3 + n_renew]]
    for ln in sec("RESOURCEAVAILABILITIES:", ["******"]).splitlines():
        p = ln.split()
        if len(p) >= n_renew and all(x.lstrip("-").isdigit() for x in p[:n_renew]):
            caps = [int(x) for x in p[:n_renew]]
            break
    return n_jobs, horizon, n_renew, succ, dur, dem, caps

def check(path, sol):
    n_jobs, horizon, n_renew, succ, dur, dem, caps = parse_sm(path)
    errs = []
    starts = sol["starts"]
    if starts is None:
        return {"verdict": "SKIP", "reason": "no solution claimed (status had no incumbent)"}
    for j in range(1, n_jobs + 1):
        if str(j) not in starts:
            errs.append(f"missing start for job {j}")
    if errs:
        return {"verdict": "FAIL", "errors": errs}
    st = {int(k): int(v) for k, v in starts.items()}
    for j in range(1, n_jobs + 1):
        if st[j] < 0 or st[j] + dur[j] > horizon:
            errs.append(f"job {j} out of horizon")
    for j, ss in succ.items():
        for k in ss:
            if st[k] < st[j] + dur[j]:
                errs.append(f"precedence violated {j}->{k}")
    for r in range(n_renew):
        usage = {}
        for j in range(1, n_jobs + 1):
            for t in range(st[j], st[j] + dur[j]):
                usage[t] = usage.get(t, 0) + dem[j][r]
        for t, u in usage.items():
            if u > caps[r]:
                errs.append(f"resource R{r+1} over capacity at t={t}: {u}>{caps[r]}")
                break
    recomputed = max(st[j] + dur[j] for j in range(1, n_jobs + 1))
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
    insts = [(f"j30/j301_{i}.sm", f"j301_{i}") for i in range(1, 11)] + \
            [(f"j60/j601_{i}.sm", f"j601_{i}") for i in range(1, 6)]
    for rel, name in insts:
        sol = json.load(open(os.path.join(args.results, f"{name}.json")))
        v = check(os.path.join(args.data, rel), sol)
        v["instance"] = name
        verdicts[name] = v
        print(name, v["verdict"], v.get("recomputed_makespan", "-"), flush=True)
    json.dump(verdicts, open(os.path.join(args.results, "rcpsp_check_verdicts.json"), "w"), indent=1)
