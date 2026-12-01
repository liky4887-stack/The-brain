"""DIAGNOSIS ONLY (Spec C rev 2, bf2f412). Not a benchmark row, no product file edited. Wrappers record the day-stage calls of
T.solve_window; probes call the ORIGINAL T.solve_day_exact on COPIES of the captured inputs."""
import sys, json, copy, math, platform
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1] / "packages" / "brain-core"))
import run_one, gen_instances
from brain_core.rolling import two_level as T
BUDGET = 30
CASES = [(106, 0.15), (107, 0.15), (109, 0.15), (104, 0.0)]   # same valid cases/margins as Spec A; 103 excluded (void in Spec A)
_day = T.solve_day_exact
CAP = []

def day_w(factory, chunks, day, *a, **k):
    snap = (copy.deepcopy(list(chunks)), day, a, copy.copy(k))
    asg, probs = _day(factory, chunks, day, *a, **k)
    if k.get("fixed") is None:
        CAP.append(dict(chunks=snap[0], day=day, args=a, kwargs={x: v for x, v in k.items() if x != "notes"}, probs=list(probs), n_asg=len(asg)))
    return asg, probs

def capture(seed, margin):
    p = run_one.make_instance("S", seed)
    ref = next(r for r in json.loads((HERE / "instances.json").read_text())["instances"] if r["class"] == "S" and r["seed"] == seed)["digest"]
    assert gen_instances.digest(p) == ref
    CAP.clear(); T.solve_day_exact = day_w
    try:
        plan = T.solve_window(p.factory, p.params.horizon_start, p.params.days, p.day_capacity_minutes,
                              chg_allowance=margin, bucket_time_s=0.8 * BUDGET, seq_time_s=0.2 * BUDGET)
    finally:
        T.solve_day_exact = _day
    return p, plan, list(CAP)

def status_of(probs, asg):
    if asg: return "FEASIBLE"
    s = " ".join(probs)
    return "INFEASIBLE" if "INFEASIBLE" in s else ("UNKNOWN" if probs else "?")

def probe(factory, c, chunks=None, fac=None, kwargs_over=None):
    k = dict(c["kwargs"]); k.update(kwargs_over or {})
    asg, probs = _day(fac or factory, chunks if chunks is not None else copy.deepcopy(c["chunks"]), c["day"], *c["args"], **k)
    return status_of(probs, asg), asg

def bound_factory(factory):
    f = copy.deepcopy(factory); mi = T._min_incoming_changeover(factory)
    for m in f.setup_matrices:
        for r in m.rules:
            r.duration = type(r.duration)(minutes=mi.get(r.to_setup, r.duration.total_seconds() / 60.0))
    return f

def true_chg_by_line(plan, t):
    out = {}
    for a in plan.assignments:
        if a.day == t: out[a.line] = out.get(a.line, 0.0) + a.chg_from_prev_min
    return out

def run_case(seed, margin):
    p, plan, cap = capture(seed, margin)
    _, plan2, cap2 = capture(seed, margin)
    key = lambda pl, cp: (sorted((a.sku, a.line, a.day, round(a.qty, 6)) for a in pl.assignments), pl.kpis.get("repair_moves"),
                         [(c["day"], c["chunks"], c["probs"]) for c in cp])
    k1, k2 = key(plan, cap), key(plan2, cap2)
    grid_same = k1 == k2
    f = p.factory; sku = T._sku_data(f); capm = p.day_capacity_minutes
    seen, first_inf = set(), []
    for c in cap:
        if c["day"] in seen: continue
        seen.add(c["day"])
        if status_of(c["probs"], [None] * c["n_asg"]) == "INFEASIBLE": first_inf.append(c)
    bf = bound_factory(f); days = []
    for c in first_inf:
        t = c["day"]; kw = c["kwargs"]
        d = dict(day=t, n_chunks=len(c["chunks"]), logged="INFEASIBLE", link_bom_active=bool(kw.get("link_bom")) and bool(kw.get("bom_timing")))
        r0, _ = probe(f, c); d["R0"] = r0
        if r0 != "INFEASIBLE": d["VOID"] = "R0 did not reproduce INFEASIBLE"; days.append(d); continue
        # slack decomposition
        prod_min = sum(math.ceil(q / sku[n.split("#")[0]][0] - 1e-9) for n, q in c["chunks"])
        elig = sorted({l for n, _ in c["chunks"] for l in sku[n.split("#")[0]][1]})
        tc = true_chg_by_line(plan, t)
        d["decomp"] = dict(prod_minutes_first_attempt=prod_min, eligible_lines=elig, capacity_minutes_per_line=capm,
                           capacity_total=capm * len(elig), flat_allowance_reserved_by_bucket=margin * capm * len(elig),
                           true_changeover_final_plan_by_line=tc, true_changeover_total=sum(tc.values()),
                           lines_empty_in_final_plan=[l for l in elig if l not in tc],
                           overflow=prod_min + sum(tc.values()) - capm * len(elig))
        # bucket line sets vs day-stage eligible
        bl = {}
        for (s, tt, l), q in plan.bucket.qty.items():
            if tt == t: bl.setdefault(s, set()).add(l)
        d["line_mismatch_skus"] = sorted(s for s, ls in bl.items() if not ls <= set(sku[s][1]))
        # probes
        if d["link_bom_active"]: d["R1"], _ = probe(f, c, kwargs_over=dict(link_bom=False, bom_timing=None))
        else: d["R1"] = "n/a (BOM timing not active)"
        merged = {}
        for n, q in c["chunks"]: s = n.split("#")[0]; merged[s] = merged.get(s, 0.0) + q
        d["R2"], _ = probe(f, c, chunks=[(f"{s}#0", q) for s, q in sorted(merged.items())])
        d["R3"], _ = probe(f, c, fac=bf)
        base = dict(kw.get("cap_min_by_line") or {}); newcap = {l: capm + tc.get(l, 0.0) for l in elig}
        d["R4_capacity_before_after"] = {l: [base.get(l, capm), newcap[l]] for l in elig}
        d["R4"], _ = probe(f, c, kwargs_over=dict(cap_min_by_line=newcap))
        # POST-HOC (added after seeing run 1, not used for verdicts): uniform extra capacity per line until the day is FEASIBLE
        step = 30
        d["POSTHOC_R5_min_uniform_extra_minutes_per_line_to_flip"] = None
        for extra in range(step, 721, step):
            st_, _ = probe(f, c, kwargs_over=dict(cap_min_by_line={l: capm + extra for l in elig}))
            if st_ == "FEASIBLE": d["POSTHOC_R5_min_uniform_extra_minutes_per_line_to_flip"] = extra; break
        days.append(d)
    return dict(seed=seed, margin=margin, grid_bit_identical_between_two_captures=grid_same, repair_moves=plan.kpis.get("repair_moves"),
                n_first_infeasible_days=len(first_inf), days=days, bucket_status=plan.bucket.status if plan.bucket else None)

out = dict(env=dict(python=sys.version.split()[0], machine=platform.platform(), harness_sha="ad5411fd1993cc488d229137a3f72141a5540ff0",
                    linking_m=T.linking_m_version(), budget_s=BUDGET), cases=[])
for seed, margin in CASES:
    r = run_case(seed, margin); out["cases"].append(r)
    print(seed, margin, "grid_same", r["grid_bit_identical_between_two_captures"], "infeasible days", r["n_first_infeasible_days"],
          [(d["day"], d.get("R0"), d.get("R1"), d.get("R2"), d.get("R3"), d.get("R4")) for d in r["days"]], flush=True)
    Path(__file__).with_name("why_trace_posthoc_r5.json").write_text(json.dumps(out, indent=1, default=str))
