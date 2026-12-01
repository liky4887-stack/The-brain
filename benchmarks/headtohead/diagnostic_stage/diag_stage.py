"""DIAGNOSTIC (Spec A), not a benchmark row and not the product default. Pass-through wrappers around the product's
chunk_lots and solve_day_exact record inputs/outputs and return the original result unchanged. Same call as the harness."""
import sys, json
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
from brain_core.rolling import two_level as T
BUDGET = 30
CASES = [(106, 0.15, "results/S-106-A-r1.lots.json"), (107, 0.15, "results/S-107-A-r1.lots.json"), (109, 0.15, "results/S-109-A-r1.lots.json"),
         (103, 0.0, "ablation/results/S-103-A-m0-r1.lots.json"), (104, 0.0, "ablation/results/S-104-A-m0-r1.lots.json")]
REC = {}
_chunk, _day = T.chunk_lots, T.solve_day_exact

def chunk_w(*a, **k):
    r = _chunk(*a, **k)
    REC["chunk_out"] = {t: [(n, q) for n, q in v] for t, v in r.items()}
    return r

def day_w(factory, chunks, day, *a, **k):
    snap = [(n, q) for n, q in chunks]
    asg, probs = _day(factory, chunks, day, *a, **k)
    REC.setdefault("calls", []).append(dict(day=day, chunks_in=snap, problems=list(probs), n_assigned=len(asg), qty_assigned=sum(x.qty for x in asg)))
    return asg, probs

def grid_from_lots(lots):  # list of (sku, day, qty)
    g = {}
    for s, t, q in lots: g[(s, t)] = g.get((s, t), 0.0) + q
    return g

def leaving(a, b):  # units leaving cells going from grid a to grid b
    return sum(max(0.0, a.get(k, 0.0) - b.get(k, 0.0)) for k in set(a) | set(b))

def solve(seed, margin, instrument):
    p = run_one.make_instance("S", seed)
    ref = next(r for r in json.loads((HERE / "instances.json").read_text())["instances"] if r["class"] == "S" and r["seed"] == seed)["digest"]
    assert gen_instances.digest(p) == ref
    REC.clear()
    if instrument: T.chunk_lots, T.solve_day_exact = chunk_w, day_w
    try:
        plan = T.solve_window(p.factory, p.params.horizon_start, p.params.days, p.day_capacity_minutes,
                              chg_allowance=margin, bucket_time_s=0.8 * BUDGET, seq_time_s=0.2 * BUDGET)
    finally:
        T.chunk_lots, T.solve_day_exact = _chunk, _day
    return p, plan

_day = _day  # keep original reference for the wrapper
out = []
for seed, margin, refpath in CASES:
    ref = [(a["sku"], a["line"], a["day"], round(a["qty"], 6), a["seq_pos"]) for a in json.loads((HERE / refpath).read_text())]
    key = lambda lots: sorted((a.sku, a.line, a.day, round(a.qty, 6), a.seq_pos) for a in lots)
    _, plan_u = solve(seed, margin, False)          # uninstrumented rerun
    p, plan = solve(seed, margin, True)             # instrumented run
    _, plan2 = solve(seed, margin, True)            # determinism repeat (instrumented)
    fin = key(plan.assignments)
    same_ref = fin == sorted(ref); same_unins = fin == key(plan_u.assignments); same_rep = fin == key(plan2.assignments)
    B = grid_from_lots([(s, t, q) for (s, t, l), q in plan.bucket.qty.items()])
    C = grid_from_lots([(n.split("#")[0], t, q) for t, v in REC["chunk_out"].items() for n, q in v])
    # day-model final inputs: the last attempt per day = last call recorded for that day
    last = {}
    for c in REC["calls"]: last[c["day"]] = c
    D = grid_from_lots([(n.split("#")[0], t, q) for t, c in last.items() for n, q in c["chunks_in"]])
    F = grid_from_lots([(a.sku, a.day, a.qty) for a in plan.assignments])
    L = dict(S2_chunk_lots=leaving(B, C), S1_repair=leaving(C, D), S3_sequencing=leaving(D, F))
    tot = sum(L.values())
    shares = {k: (v / tot if tot > 1e-9 else None) for k, v in L.items()}
    ledger = dict(bucket=sum(B.values()), chunked=sum(C.values()), day_model_inputs=sum(D.values()), final=sum(F.values()))
    first_attempt_status = {c["day"]: c["problems"] for c in REC["calls"] if c is next(x for x in REC["calls"] if x["day"] == c["day"])}
    out.append(dict(seed=seed, margin=margin, valid_instrumentation=dict(final_equals_pushed_row_lots=same_ref, equals_uninstrumented_rerun=same_unins,
                    equals_instrumented_repeat=same_rep), ledger=ledger, units_leaving_cell_by_stage=L, shares=shares,
                    repair_moves=plan.kpis.get("repair_moves"), seq_status=plan.seq_status, plan_problems=plan.problems,
                    first_attempt_problems_by_day={str(k): v for k, v in first_attempt_status.items() if v},
                    calls=[dict(day=c["day"], n_chunks=len(c["chunks_in"]), problems=c["problems"]) for c in REC["calls"]],
                    grids=dict(B={f"{k[0]}@{k[1]}": v for k, v in B.items()}, F={f"{k[0]}@{k[1]}": v for k, v in F.items()})))
    print(seed, margin, "valid:", same_ref, same_unins, same_rep, "ledger", {k: round(v) for k, v in ledger.items()}, "shares", shares, "repair", plan.kpis.get("repair_moves"), flush=True)
Path(__file__).with_name("stage_trace.json").write_text(json.dumps(out, indent=1, default=str))
