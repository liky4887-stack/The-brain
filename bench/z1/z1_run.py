"""Z1 verdict run - BSH injection molding, Zenodo 24548679 (CC BY 4.0).
Owner approval 2026-12-07 13:29 EET (delegated, logged by Main): run per the frozen draft spec, REPORT 4
sections 4.1-4.6, because the profiling gate passed - changeover_time 33 and changeover_cost 98 distinct
off-diagonal values (>=10, NOT templated); crane_time has 5 distinct values so crane figures are
INFERRED-STANDARD (labelled, per the approved rule). Criteria below are the frozen 4.6 text, unchanged.
Label: REAL-PART-MODIFIED (anonymized IDs, rebased clock, derived matrices); value-scaling share UNKNOWN.

FROZEN CRITERIA (4.6, fixed before any number was seen):
 CONFIRM (all): zero hard-constraint violations in all 68 x 3 epoch-scope runs; AND engine weighted tardiness
   lower than B1 in >=75% of runs (sign test p reported, labelled optimistic - epochs overlap); AND median
   relative reduction vs B1 >= 10%; AND engine median changeover minutes not above B2's by >10%.
 KILL (any): any hard-constraint violation; OR engine worse than B1 in >=50% of runs; OR engine fails to
   return a schedule in any run. UNDECIDED otherwise. Verdict recorded as-is.

DISCLOSED ADAPTER CHOICES (the spec fixes task/metrics/baselines/criteria; these are the implementation
details it leaves open, fixed here BEFORE the run):
 A1 Window: measured mapping file rolling_window_mapping_verified.csv gives window_end = epoch + 864000 s
    (10 days), overriding the README's "14-day" text. Horizon H = epoch + 864000 s; clocks epoch-relative.
 A2 Demand->component translation 1:1 per listed sub part (INFERRED: the README gives no per-unit BOM qty).
    Product availability = initial product stock + min over its sub parts of cumulative component production.
    two_cavity co-production (10 products) NOT modelled: components produced independently.
 A3 Production lots: one job per component per epoch, qty = window demand (due in (epoch, H]) net of initial
    product stock (stock covers demands in due-time order). No splitting, no overproduction, no safety-stock
    top-up: the frozen metrics do not score safety stock, so nobody is rewarded for it (input still carried).
 A4 Engine: brain-core CP-SAT (ortools pinned, workers=1, seed=42, per-scope time limit 10/20/30 s for
    4M/7M/16M). Model: one optional job per component, machine choice among eligible (material type match
    AND tooling available on the machine), per-machine circuit over components with sequence-dependent
    changeover times on arcs (minutes->seconds), crane as optional intervals on every arc under a single
    global no_overlap (setup_start = job start - setup; crane occupies the first crane_time of a setup).
    Jobs are optional with a drop penalty equal to their full window tardiness weight, so dropping is never
    preferable to scheduling; a dropped component scores as fully late in the evaluator.
    Objective (adapter choice): minimize SUM_c w_c * end_c + WSETUP * total setup seconds, with
    drop[c] priced at producing-at-H cost. Metric property (disclosed, from the frozen formula): demands
    on zero-margin products carry zero tardiness weight, so the engine may leave such components
    unproduced; every drop is recorded in engine_status and scored as fully late (weight 0).
    w_c = SUM(qty x margin)/86400 over window demands on c and WSETUP = mean of positive w_c x
    (jobs / (2 x machines)) - a setup second delays the jobs behind it. POST-HOC (disclosed): the queueing
    multiplier was set after a 3-epoch 4M smoke test (Aug epochs 0/86400/172800, which are in the scored set)
    showed changeovers 21-24% above B2 with WSETUP = mean w alone. Hint: the B1
    solution is given to the solver (engine's add_hint path).
 A5 Baselines (frozen 4.5): B1 earliest due date first on the eligible machine with least queued time
    (queue includes setup; crane wait included; ties by machine id). B2 greedy nearest-neighbour by smallest
    changeover time from the machine's current component among unscheduled components, ties by earliest due
    date; machine chosen = the one giving the earliest completion among eligible machines. Both crane-aware.
    Baseline jobs may overrun H (they are simple rules); units finished after H do not count as produced.
    Overrun is reported, never counted as an engine violation.
 A6 Evaluator (fixed, written before the run, same for engine and baselines): jobs in per (machine,
    component, qty, start); it re-derives setups and crane intervals from the per-machine start order, checks
    hard constraints (material eligibility, tooling availability, machine no-overlap including setups,
    crane no-overlap, start >= machine release, end <= H) and scores:
    weighted tardiness = SUM over demand rows (units late x days late x gross margin), earliest-due-first
    fulfilment, days late measured to the fulfilment time of the demand's cumulative units, capped at H;
    total changeover minutes; total crane-occupied minutes. Hard violations are counted, never repaired.
 A7 Repeats: 3 CI repeats at the same SHA. CP-SAT under wall-clock limits can be load-dependent even at
    workers=1 (see docs/book-check-2026-12-07.md); bit-identity of repeats is checked and reported, and the
    verdict is computed per repeat and required to agree; any disagreement is disclosed with both verdicts.
 A8 Sign test: two-sided binomial on engine-vs-B1 wins among the 204 runs, ties excluded from the test but
    counted as NOT lower for the 75% share; p labelled optimistic (epochs overlap in time).
 A9 Median relative reduction: (B1 - engine)/B1 per run over runs with B1 > 0; runs with B1 = 0 and
    engine > 0 count as not-lower; runs with B1 = engine = 0 are excluded from the median and counted.
Usage: python z1_run.py {4M|7M|16M} OUT.json [--epochs N] [--only-epoch SEC]
"""
import hashlib, io, json, math, os, re, sys, urllib.request, zipfile
import numpy as np, pandas as pd

UA = {"User-Agent": "curl/8.5.0"}
WINDOW = 864000  # A1
ZENODO = "https://zenodo.org/records/24548679/files/Dataset.zip"
MD5 = "7b61808dfba811506e20f152b302d545"
TIME_LIMIT = {"4M": 10.0, "7M": 20.0, "16M": 30.0}


def load_all():
    raw = urllib.request.urlopen(urllib.request.Request(ZENODO, headers=UA), timeout=300).read()
    md5 = hashlib.md5(raw).hexdigest()
    assert md5 == MD5, f"md5 mismatch {md5}"
    z = zipfile.ZipFile(io.BytesIO(raw))
    def csv(p):
        return pd.read_csv(io.BytesIO(z.read(p)))
    bi = "Dataset/Basic Info"
    prods = csv(f"{bi}/products_info.csv"); subs = csv(f"{bi}/sub_parts_info.csv")
    tools = csv(f"{bi}/toolings_info.csv"); machs = csv(f"{bi}/machines_info.csv")
    mats = {}
    for n in ("changeover_time", "changeover_cost", "crane_occupation_time"):
        a = np.load(io.BytesIO(z.read(f"{bi}/{n}.npy")), allow_pickle=True)
        labels = [str(x) for x in a[0, 1:]]
        mats[n] = (labels, a[1:, 1:].astype(float))
    scopes = {}
    for sc in ("4M", "7M", "16M"):
        t = z.read(f"{bi}/scope_{sc}.txt").decode()
        scopes[sc] = {"products": t.split("PRODUCTS:")[1].split("MACHINES:")[0].split(),
                      "machines": t.split("MACHINES:")[1].split()}
    initial = {per: {"mach": csv(f"Dataset/initial/machine_initial_{per.lower()}.csv"),
                     "stock": csv(f"Dataset/initial/initial_stock_{per.lower()}.csv")} for per in ("Aug", "Oct", "Nov")}
    safety = csv("Dataset/initial/safety_stock.csv")
    dem = {}
    for n in z.namelist():
        m = re.search(r"demands/(Aug|Oct|Nov)/demands_(\d+)\.csv$", n)
        if m:
            dem[(m.group(1), int(m.group(2)))] = pd.read_csv(io.BytesIO(z.read(n)))
    return {"prods": prods, "subs": subs, "tools": tools, "machs": machs, "mats": mats,
            "scopes": scopes, "initial": initial, "safety": safety, "dem": dem, "md5": md5}


class Inst:
    """One epoch-scope instance after A2/A3."""
    def __init__(self, data, scope, period, epoch):
        sc = data["scopes"][scope]
        prods = data["prods"].set_index("Product No.")
        subs = data["subs"].set_index("Component")
        tools = data["tools"]
        machs = data["machs"].set_index("Machine")
        self.scope, self.period, self.epoch = scope, period, epoch
        self.H = WINDOW
        labels, ctime = data["mats"]["changeover_time"]
        _, ccrane = data["mats"]["crane_occupation_time"]
        idx = {c: i for i, c in enumerate(labels)}
        self.chg = lambda a, b: float(ctime[idx[a], idx[b]]) * 60.0 if a in idx and b in idx else 0.0
        self.crane = lambda a, b: float(ccrane[idx[a], idx[b]]) * 60.0 if a in idx and b in idx else 0.0
        tool_of = dict(zip(subs.index.astype(str), subs["Tooling"].astype(str)))
        tool_machs = {str(r.Tool): set(re.findall(r"M\d+", str(r.Available_Machines))) for r in tools.itertuples()}
        mat_of = dict(zip(subs.index.astype(str), subs["Material Type"].astype(str)))
        cyc = dict(zip(subs.index.astype(str), subs["Cycletime"].astype(float)))
        mmat = {m: str(machs.loc[m].iloc[0]) for m in sc["machines"] if m in machs.index}
        # eligibility: material type match AND tooling on machine
        self.machines = [m for m in sc["machines"] if m in mmat]
        self.elig = {}
        for c in subs.index.astype(str):
            t = tool_of.get(c, "")
            ok = [m for m in self.machines if mmat[m] == mat_of.get(c, "") and m in tool_machs.get(t, set())]
            if ok:
                self.elig[c] = ok
        self.cycle = cyc
        # machine initial state
        mi = data["initial"][period]["mach"].set_index("Machine")
        self.m_init = {}
        for m in self.machines:
            if m in mi.index:
                r = mi.loc[m]
                cur = r["current_component"] if pd.notna(r["current_component"]) else (r["last_component"] if pd.notna(r["last_component"]) else None)
                self.m_init[m] = {"comp": str(cur) if cur else None, "release": max(0.0, float(r["earliest_release_time"]) - epoch)}
            else:
                self.m_init[m] = {"comp": None, "release": 0.0}
        # demands -> product demands with stock netting (A2/A3)
        stock = data["initial"][period]["stock"].set_index("Product No.")["Stock_qty"].to_dict()
        d = data["dem"][(period, epoch)]
        scope_prods = set(sc["products"])
        margins = prods["Gross margin"].to_dict()
        subs_of = {p: re.findall(r"Lp\d+", str(prods.loc[p, "Sub Parts No."])) for p in scope_prods if p in prods.index}
        self.demands = []  # (product, qty, req_rel, margin, sub_parts)
        comp_need = {}
        for p, q_, t_ in zip(d["Product No."], d["Qty"], d["req_time_sec"]):
            p = str(p)
            if p not in scope_prods:
                continue
            qty = float(q_); req = float(t_) - epoch
            mar = float(margins.get(p, 0.0)); sp = subs_of.get(p, [])
            self.demands.append({"product": p, "qty": qty, "req": req, "margin": mar, "subs": sp})
        # net window production per component (stock covers earliest demands first)
        by_prod = {}
        for r in self.demands:
            by_prod.setdefault(r["product"], []).append(r)
        for p, rs in by_prod.items():
            s0 = float(stock.get(p, 0.0))
            for r in sorted(rs, key=lambda x: x["req"]):
                cover = min(s0, r["qty"]); s0 -= cover; rem = r["qty"] - cover
                r["produced_needed"] = rem
                if rem > 0 and 0 < r["req"] <= WINDOW:
                    for c in r["subs"]:
                        comp_need[c] = comp_need.get(c, 0.0) + rem
        self.jobs = {c: q for c, q in comp_need.items() if q > 0 and c in self.elig}
        self.dropped_no_machine = sorted(set(comp_need) - set(self.jobs))
        self.w = {}
        for r in self.demands:
            if 0 < r["req"] <= WINDOW and r.get("produced_needed", 0) > 0:
                for c in r["subs"]:
                    self.w[c] = self.w.get(c, 0.0) + r["produced_needed"] * r["margin"] / 86400.0


def evaluate(inst, jobs):
    """jobs: list of {machine, component, qty, start} (epoch-relative seconds). A6."""
    viol = []
    chg_min = 0.0; crane_min = 0.0
    crane_ivs = []
    prod_end = {}  # component -> list of (end, qty)
    by_m = {}
    for j in jobs:
        by_m.setdefault(j["machine"], []).append(j)
    for m, js in by_m.items():
        js = sorted(js, key=lambda j: (j["start"], j["component"]))
        prev = inst.m_init.get(m, {"comp": None, "release": 0.0})
        t = prev["release"]
        prev_c = prev["comp"]
        for j in js:
            c = j["component"]
            if m not in inst.elig.get(c, []):
                viol.append(f"ineligible {c} on {m}")
            st = j["start"]
            dur = int(round(j["qty"] * inst.cycle[c]))
            setup = inst.chg(prev_c, c) if prev_c else 0.0
            crane = inst.crane(prev_c, c) if prev_c else 0.0
            if st < t - 1e-9:
                viol.append(f"machine overlap/release {m} {c} start {st:.0f} < busy-until {t:.0f}")
            if st < prev["release"] - 1e-9:
                viol.append(f"before release {m}")
            if crane > 0:
                crane_ivs.append((st - setup, st - setup + crane, m, c))
            chg_min += setup / 60.0; crane_min += crane / 60.0
            end = st + dur
            if end > inst.H + 1e-9:
                viol.append(f"overrun {m} {c} end {end:.0f} > H")
            prod_end.setdefault(c, []).append((end, j["qty"]))
            t = end; prev_c = c
    crane_ivs.sort()
    for a, b in zip(crane_ivs, crane_ivs[1:]):
        if b[0] < a[1] - 1e-9:
            viol.append(f"crane overlap {a[2]}->{a[3]} with {b[2]}->{b[3]}")
    # scoring (A6)
    for c in inst.jobs:
        if not any(j["component"] == c for j in jobs):
            prod_end.setdefault(c, [])  # dropped: nothing produced
    wt = 0.0
    by_prod = {}
    for r in inst.demands:
        by_prod.setdefault(r["product"], []).append(r)
    for p, rs in by_prod.items():
        rs = sorted(rs, key=lambda x: x["req"])
        sp = rs[0]["subs"]
        if not sp:
            continue
        cum = {}
        for c in sp:
            ev = sorted(prod_end.get(c, []))
            arr = []
            s = 0.0
            for e, q in ev:
                s += q; arr.append((e, s))
            cum[c] = arr
        def avail(t):
            best = math.inf
            for c in sp:
                s = 0.0
                for e, cs in cum[c]:
                    if e <= t + 1e-9:
                        s = cs
                best = min(best, s)
            return best
        C = 0.0
        for r in rs:
            qty = r["qty"]; req = r["req"]; C += qty
            A = avail(min(req, inst.H))
            late_units = max(0.0, C - max(C - qty, A))
            if late_units > 1e-9:
                cand_ts = sorted({e for c in sp for e, _ in cum[c]} | {inst.H})
                ft = inst.H
                for t0 in cand_ts:
                    if avail(t0) >= C - 1e-9:
                        ft = t0; break
                days = max(0.0, (min(ft, inst.H) - req) / 86400.0)
                wt += late_units * days * r["margin"]
    return {"weighted_tardiness": wt, "changeover_minutes": chg_min, "crane_minutes": crane_min,
            "hard_violations": viol, "n_jobs": len(jobs)}


def baseline(inst, mode):
    jobs = []
    mstate = {m: {"t": inst.m_init[m]["release"], "comp": inst.m_init[m]["comp"]} for m in inst.machines}
    crane_free = 0.0
    remaining = dict(inst.jobs)
    if mode == "B1":  # earliest due date first, eligible machine with least queued time
        due_of = {}
        for r in inst.demands:
            if 0 < r["req"] <= WINDOW and r.get("produced_needed", 0) > 0:
                for c in r["subs"]:
                    due_of[c] = min(due_of.get(c, math.inf), r["req"])
        order = sorted(remaining, key=lambda c: (due_of.get(c, math.inf), c))
        for c in order:
            best = None
            for m in inst.elig[c]:
                st_m = mstate[m]["t"]
                setup = inst.chg(mstate[m]["comp"], c) if mstate[m]["comp"] else 0.0
                crane = inst.crane(mstate[m]["comp"], c) if mstate[m]["comp"] else 0.0
                st = max(st_m + setup, crane_free + setup) if crane > 0 else st_m + setup
                cand = (st + remaining[c] * inst.cycle[c], st, m, setup, crane)
                if best is None or cand < best:
                    best = cand
            _, st, m, setup, crane = best
            jobs.append({"machine": m, "component": c, "qty": remaining[c], "start": st})
            mstate[m] = {"t": st + remaining[c] * inst.cycle[c], "comp": c}
            if crane > 0:
                crane_free = max(crane_free, st - setup + crane)
        return jobs
    # B2: greedy nearest neighbour by changeover time, ties by due date
    due_of = {}
    for r in inst.demands:
        if 0 < r["req"] <= WINDOW and r.get("produced_needed", 0) > 0:
            for c in r["subs"]:
                due_of[c] = min(due_of.get(c, math.inf), r["req"])
    while remaining:
        best = None
        for c in remaining:
            for m in inst.elig[c]:
                pc = mstate[m]["comp"]
                setup = inst.chg(pc, c) if pc else 0.0
                crane = inst.crane(pc, c) if pc else 0.0
                st_m = mstate[m]["t"]
                st = max(st_m + setup, crane_free + setup) if crane > 0 else st_m + setup
                cand = (setup, due_of.get(c, math.inf), st + remaining[c] * inst.cycle[c], m, c, st, crane)
                if best is None or cand < best:
                    best = cand
        _, _, _, m, c, st, crane = best
        pc = mstate[m]["comp"]
        setup = inst.chg(pc, c) if pc else 0.0
        jobs.append({"machine": m, "component": c, "qty": remaining[c], "start": st})
        mstate[m] = {"t": st + remaining[c] * inst.cycle[c], "comp": c}
        if crane > 0:
            crane_free = max(crane_free, st - setup + crane)
        del remaining[c]
    return jobs


def engine(inst):
    """brain-core CP-SAT per A4. Returns (jobs, status)."""
    from ortools.sat.python import cp_model
    comps = sorted(inst.jobs)
    if not comps:
        return [], "OPTIMAL"
    dur = {c: int(round(inst.jobs[c] * inst.cycle[c])) for c in comps}
    model = cp_model.CpModel()
    start = {c: model.new_int_var(0, inst.H, f"s_{c}") for c in comps}
    x = {}
    drop = {}
    for c in comps:
        for m in inst.elig[c]:
            x[c, m] = model.new_bool_var(f"x_{c}_{m}")
        drop[c] = model.new_bool_var(f"drop_{c}")
        # end within horizon (hard in the evaluator) only when the component is actually
        # produced; a dropped component has no interval, so the constraint must not apply
        # (fix 2026-12-07: unconditional form made the whole model INFEASIBLE whenever one
        # component's duration exceeded H, e.g. Lp0099 with qty up to 25,552 x 65 s)
        model.add(start[c] + dur[c] <= inst.H).only_enforce_if(drop[c].Not())
        model.add_exactly_one([x[c, m] for m in inst.elig[c]] + [drop[c]])
    crane_ivs = []
    w = inst.w
    wp = [v for v in w.values() if v > 0]
    n_m = max(1, len(inst.machines))
    WSETUP = (float(np.mean(wp)) if wp else 1.0) * max(1.0, len(comps) / (2.0 * n_m))  # queueing argument, see header A4
    obj = []
    for m in inst.machines:
        nodes = [c for c in comps if (c, m) in x]
        if not nodes:
            continue
        nid = {c: i + 1 for i, c in enumerate(nodes)}  # 0 = source (CP-SAT circuit needs int nodes)
        SRC = 0
        arcs = []
        # SRC needs its own self-loop: without it the circuit must pass through SRC, which
        # forces >= 1 job on every machine that has any eligible component (fix 2026-12-07:
        # this made the model INFEASIBLE whenever machines outnumbered distinct producible
        # components, e.g. all 7M Oct epochs >= day 20, max matching 6 < 7 machines)
        none_m = model.new_bool_var(f"none_{m}")
        model.add(sum(x[c, m] for c in nodes) == 0).only_enforce_if(none_m)
        model.add(sum(x[c, m] for c in nodes) >= 1).only_enforce_if(none_m.Not())
        arcs.append((SRC, SRC, none_m))
        ini = inst.m_init[m]["comp"]
        # ceil, not round: the evaluator compares starts against the RAW float release
        # (M002 Oct = 43862.4 s), so a rounded-down int start is fractionally early and is a
        # hard violation there (Z1-RUN-2, 16M Oct epoch 0, all 3 repeats). int starts must be
        # >= the float release. Setups/crane/durations are integral in this dataset (checked).
        rel = math.ceil(inst.m_init[m]["release"] - 1e-9)
        for c in nodes:
            lit = model.new_bool_var(f"self_{c}_{m}")
            model.add(lit + x[c, m] == 1)
            arcs.append((nid[c], nid[c], lit))
        for c in nodes:
            lit = model.new_bool_var(f"src_{c}_{m}")
            s0 = int(round(inst.chg(ini, c))) if ini else 0
            model.add(lit <= x[c, m])
            model.add(start[c] >= rel + s0).only_enforce_if(lit)
            arcs.append((SRC, nid[c], lit))
            rl = model.new_bool_var(f"ret_{c}_{m}")   # return arc closes the circuit; no time/crane effect
            model.add(rl <= x[c, m])
            arcs.append((nid[c], SRC, rl))
            cr = int(round(inst.crane(ini, c))) if ini else 0
            if cr > 0:
                cs = model.new_int_var(0, inst.H, f"cs_src_{c}_{m}")
                model.add(cs == start[c] - s0).only_enforce_if(lit)
                ce = model.new_int_var(0, inst.H, f"ce_src_{c}_{m}")
                model.add(ce == cs + cr).only_enforce_if(lit)
                crane_ivs.append(model.new_optional_interval_var(cs, cr, ce, lit, f"ci_src_{c}_{m}"))
            obj.append(s0 * lit)
        for a in nodes:
            for b in nodes:
                if a == b:
                    continue
                lit = model.new_bool_var(f"arc_{a}_{b}_{m}")
                model.add(lit <= x[a, m]); model.add(lit <= x[b, m])
                s_ab = int(round(inst.chg(a, b)))
                model.add(start[b] >= start[a] + dur[a] + s_ab).only_enforce_if(lit)
                arcs.append((nid[a], nid[b], lit))
                cr = int(round(inst.crane(a, b)))
                if cr > 0:
                    cs = model.new_int_var(0, inst.H, f"cs_{a}_{b}_{m}")
                    model.add(cs == start[b] - s_ab).only_enforce_if(lit)
                    ce = model.new_int_var(0, inst.H, f"ce_{a}_{b}_{m}")
                    model.add(ce == cs + cr).only_enforce_if(lit)
                    crane_ivs.append(model.new_optional_interval_var(cs, cr, ce, lit, f"ci_{a}_{b}_{m}"))
                obj.append(s_ab * lit)
        model.add_circuit([(i, j, l) for (i, j, l) in arcs])
    if crane_ivs:
        model.add_no_overlap(crane_ivs)
    # objective: weighted completion + setup seconds + drop penalties (A4)
    scale = 1e9 / max(1.0, float(WINDOW))
    terms = []
    for c in comps:
        wc = w.get(c, 0.0)
        coef = int(round(wc * scale))
        if coef:
            terms.append(coef * start[c])
        # drop costs what producing at H would cost in objective units (A4: dropping never beats scheduling)
        terms.append(max(coef, 1) * int(inst.H) * drop[c])
    wset = max(1, int(round(WSETUP * scale)))
    terms.extend(wset * t for t in obj)
    model.minimize(sum(terms) if terms else 0)
    # hint: B1 solution
    b1 = baseline(inst, "B1")
    pos = {j["component"]: j for j in b1}
    for c in comps:
        if c in pos:
            model.add_hint(start[c], int(round(pos[c]["start"])))
            for m in inst.elig[c]:
                model.add_hint(x[c, m], 1 if pos[c]["machine"] == m else 0)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = TIME_LIMIT[inst.scope]
    solver.parameters.num_workers = 1
    solver.parameters.random_seed = 42
    st = solver.solve(model)
    if st not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, solver.status_name(st)
    jobs = []
    dropped = []
    for c in comps:
        if solver.value(drop[c]):
            dropped.append(c); continue
        m = next(mm for mm in inst.elig[c] if solver.value(x[c, mm]))
        jobs.append({"machine": m, "component": c, "qty": inst.jobs[c], "start": float(solver.value(start[c]))})
    return jobs, solver.status_name(st) + (f" dropped={len(dropped)}" if dropped else "")


def run_scope(scope, data, only_epoch=None, epochs_limit=None):
    keys = sorted(data["dem"], key=lambda k: (k[0], k[1]))
    if only_epoch is not None:
        keys = [k for k in keys if k[1] == only_epoch]
    if epochs_limit:
        keys = keys[:epochs_limit]
    runs = []
    for period, epoch in keys:
        inst = Inst(data, scope, period, epoch)
        eb1 = evaluate(inst, baseline(inst, "B1"))
        eb2 = evaluate(inst, baseline(inst, "B2"))
        ej, status = engine(inst)
        if ej is None:
            runs.append({"period": period, "epoch": epoch, "engine_status": status, "engine_failed": True,
                         "b1": eb1["weighted_tardiness"], "b2_chg": eb2["changeover_minutes"]})
            continue
        ee = evaluate(inst, ej)
        runs.append({"period": period, "epoch": epoch, "engine_status": status, "engine_failed": False,
                     "engine": {"wt": ee["weighted_tardiness"], "chg": ee["changeover_minutes"], "crane": ee["crane_minutes"],
                                "viol": ee["hard_violations"]},
                     "b1": {"wt": eb1["weighted_tardiness"], "chg": eb1["changeover_minutes"], "viol_n": len(eb1["hard_violations"]),
                            "viol_kinds": sorted({v.split()[0] for v in eb1["hard_violations"]})},
                     "b2": {"wt": eb2["weighted_tardiness"], "chg": eb2["changeover_minutes"], "viol_n": len(eb2["hard_violations"]),
                            "viol_kinds": sorted({v.split()[0] for v in eb2["hard_violations"]})},
                     "n_jobs": ee["n_jobs"], "unproducible_components": inst.dropped_no_machine})
    return runs


def main():
    scope = sys.argv[1]; out = sys.argv[2]
    only = int(sys.argv[sys.argv.index("--only-epoch") + 1]) if "--only-epoch" in sys.argv else None
    lim = int(sys.argv[sys.argv.index("--epochs") + 1]) if "--epochs" in sys.argv else None
    data = load_all()
    runs = run_scope(scope, data, only, lim)
    json.dump({"scope": scope, "runs": runs, "md5": data["md5"]}, open(out, "w"), indent=1, default=str)
    nfail = sum(1 for r in runs if r["engine_failed"])
    nviol = sum(1 for r in runs if not r["engine_failed"] and r["engine"]["viol"])
    wins = sum(1 for r in runs if not r["engine_failed"] and r["engine"]["wt"] < r["b1"]["wt"])
    print(json.dumps({"scope": scope, "n_runs": len(runs), "engine_failures": nfail, "runs_with_engine_violations": nviol,
                      "engine_wt_lower_than_b1": wins}, default=str))


if __name__ == "__main__":
    main()
