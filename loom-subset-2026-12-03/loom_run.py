"""python bench/loom_subset/loom_run.py SUBSET.json OUT.json
Loom set (figshare 4982237, CC BY 4.0; real-derived by the authors' description; subset: top-5 typesettings, machines 0-79,
no splitting requested). Protocol: PROTOCOL-AMENDMENT-1.md. Engine defaults: solve_window(...) with its default weights,
chg_allowance, bucket_time_s=60, seq_time_s=10. No solver/default/weight/tolerance change. OUT.json holds aggregates only."""
import collections, hashlib, json, os, platform, random, subprocess, sys, time
from datetime import datetime, timedelta
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "packages", "brain-core"))
from brain_core.records.models import (Demand, Factory, Item, Location, Operation, OperationMaterial,  # noqa: E402
                                       OperationResource, Resource, SetupMatrix, SetupRule)
from brain_core.rolling.two_level import solve_window, linking_m_version  # noqa: E402

H0 = datetime(2000, 1, 3)
CAP = 47054.0  # authors' maximum machine load (min); one bucket of this length per machine (declared, not tuned)


def load(path):
    sub = json.load(open(path))
    O = {o["id"]: {"type": o["type"], "proc": {int(m): v for m, v in o["proc"].items()}} for o in sub["orders"]}
    setup = {tuple(k.split(">")): v for k, v in sub["setup_min"].items()}
    return sub, O, setup


def build(O, setup):
    """Engine-format mapping. DEVIATIONS (all disclosed): (1) the engine models processing rate per SKU, not per
    (SKU, machine): each order's rate = its BEST-machine time on every eligible machine; the checker re-scores with TRUE
    per-machine times. (2) unit = 1 minute of best-machine processing, so the engine may chunk long orders (splitting) and
    may place chunks on several machines. (3) same-type diagonal (1 min) is not modelled by the engine (from==to costs 0).
    (4) one bucket of CAP minutes per machine, all orders due at its end (no real due dates exist)."""
    types = sorted({o["type"] for o in O.values()})
    rules = [SetupRule(from_setup=a, to_setup=b, duration=timedelta(minutes=setup[(a, b)]))
             for a in types for b in types if a != b]
    machines = sorted({m for o in O.values() for m in o["proc"]})
    ops, dm, items = [], [], []
    for k, o in sorted(O.items()):
        best = min(o["proc"].values())
        n = f"O{k}"
        items.append(Item(name=n))
        ops.append(Operation(name=f"MAKE-{n}", item=n, location="P", duration_per=timedelta(minutes=1.0),
                             materials=[OperationMaterial(item=n, quantity=1.0)],
                             loads=[OperationResource(resource=f"M{m}", setup=o["type"]) for m in sorted(o["proc"])]))
        dm.append(Demand(name=f"D-{n}", item=n, location="P", due=H0 + timedelta(days=1), quantity=float(best)))
    fac = Factory(locations=[Location(name="P")], items=items, setup_matrices=[SetupMatrix(name="CHG", rules=rules)],
                  resources=[Resource(name=f"M{m}", location="P", setup_matrix="CHG") for m in machines],
                  operations=ops, demands=dm)
    p = fac.validate_references()
    if p:
        raise SystemExit(p)
    return fac


def check(sub, O, setup, asg):
    """Independent of the engine: rebuilds machine sequences from the assignments, recomputes eligibility, forbidden
    transitions, coverage, setup from the matrix and TRUE per-machine production time."""
    FORB = sub["forbidden_value"]
    otype = {k: o["type"] for k, o in O.items()}
    by_m = collections.defaultdict(list)
    for a in asg:
        by_m[int(a["line"][1:])].append(a)
    seqs, qty_by_order, machines_of = {}, collections.defaultdict(float), collections.defaultdict(set)
    chunks_of = collections.Counter()
    prod_true = prod_engine = 0.0
    load_true = {}
    for m, L in by_m.items():
        L.sort(key=lambda a: (a["day"], a["seq_pos"]))
        s = []
        for a in L:
            k = int(a["sku"].split("#")[0][1:])
            chunks_of[k] += 1
            qty_by_order[k] += a["qty"]
            machines_of[k].add(m)
            if k in O and m in O[k]["proc"]:
                best = min(O[k]["proc"].values())
                t = a["qty"] / best * O[k]["proc"][m]
                prod_true += t; prod_engine += a["qty"]
                load_true[m] = load_true.get(m, 0.0) + t
            if not s or s[-1] != k:
                s.append(k)
        seqs[m] = s
    forb = inel = su = pairs = chg = 0
    su_m = {}
    for m, s in seqs.items():
        for k in s:
            if k not in O or m not in O[k]["proc"]:
                inel += 1
        for a, b in zip(s, s[1:]):
            pairs += 1
            if otype[a] != otype[b]:
                chg += 1
                v = setup[(otype[a], otype[b])]
                if v >= FORB:
                    forb += 1
                else:
                    su += v; su_m[m] = su_m.get(m, 0) + v
    missing = [k for k in O if k not in qty_by_order]
    qty_bad = [k for k in O if k in qty_by_order and abs(qty_by_order[k] - min(O[k]["proc"].values())) > 1e-3]
    full = {m: load_true.get(m, 0.0) + su_m.get(m, 0) for m in set(load_true) | set(su_m)}
    # baselines on the SAME machine assignment (same orders per machine): random order mean, index order, type-grouped order
    def chg_of(s):
        t = 0
        for a, b in zip(s, s[1:]):
            if otype[a] != otype[b]:
                t += setup[(otype[a], otype[b])]
        return t
    rng = random.Random(0); rnd = []
    for _ in range(200):
        tot = 0
        for s in seqs.values():
            s2 = list(s); rng.shuffle(s2); tot += chg_of(s2)
        rnd.append(tot)
    idx = sum(chg_of(sorted(s)) for s in seqs.values())
    grp = sum(chg_of(sorted(s, key=lambda k: (otype[k], k))) for s in seqs.values())
    maxsetup = max(v for v in setup.values() if v < FORB)
    ub_su = pairs * maxsetup  # every consecutive pair at the max finite setup (hard ceiling for this machine assignment)
    return {
        "changeover_upper_bound": {"pairs": pairs, "max_finite_setup_min": maxsetup, "ub_setup_min": ub_su,
                                   "ub_share_of_true_prod_plus_ub": round(ub_su / (prod_true + ub_su), 4) if prod_true else None,
                                   "note": "ceiling for this machine assignment only, not a result; full-set ceiling 40.8% (protocol)"},
        "orders_expected": len(O), "orders_seen": len(qty_by_order), "orders_missing": len(missing),
        "orders_qty_mismatch": len(qty_bad),
        "orders_on_more_than_one_machine": sum(1 for v in machines_of.values() if len(v) > 1),
        "orders_split_into_chunks": sum(1 for v in chunks_of.values() if v > 1), "chunks_total": sum(chunks_of.values()),
        "ineligible": inel, "forbidden_transitions": forb,
        "machines_used": len(seqs), "consecutive_pairs": pairs, "type_changes": chg,
        "production_min_true": round(prod_true, 1), "production_min_engine_rate": round(prod_engine, 1),
        "setup_min_recomputed": su,
        "setup_share_true": round(su / (prod_true + su), 4) if prod_true else None,
        "setup_share_engine_rate": round(su / (prod_engine + su), 4) if prod_engine else None,
        "makespan_true_min": round(max(full.values()), 1) if full else None,
        "machines_over_47054_true": sum(1 for v in full.values() if v > CAP + 1e-6),
        "makespan_lower_bound_prod_only_min": 37892,
        "setup_min_random_order_mean_200": round(sum(rnd) / len(rnd), 1),
        "setup_min_index_order": idx, "setup_min_type_grouped_order": grp,
        "authors_baseline_share_indicative": 0.0545,
    }


def main(path, out):
    sub, O, setup = load(path)
    if os.environ.get("LOOM_SMOKE"):
        keep = sorted(O)[::int(os.environ["LOOM_SMOKE"])]; O = {k: O[k] for k in keep}
    t0 = time.perf_counter()
    fac = build(O, setup)
    plan = solve_window(fac, H0, 1, CAP)
    wall = time.perf_counter() - t0
    asg = [{"line": a.line, "day": a.day, "sku": a.sku, "qty": a.qty, "seq_pos": a.seq_pos} for a in plan.assignments]
    chk = check(sub, O, setup, asg)
    try:
        sha_git = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=HERE).strip()
    except Exception:
        sha_git = "?"
    b = plan.bucket
    row = {"label": "real-derived (authors' description), subset (top-5 typesettings, machines 0-79), smoke run, limited; NOT validation",
           "source": "figshare 4982237, CC BY 4.0, Eroglu & Ozmutlu 2017, DOI 10.1080/00405000.2017.1316177",
           "subset_sha256": hashlib.sha256(open(path, "rb").read()).hexdigest(), "smoke": bool(os.environ.get("LOOM_SMOKE")),
           "git_head": sha_git, "linking_m": linking_m_version(), "python": platform.python_version(), "machine": platform.platform(),
           "cpus": os.cpu_count(), "wall_s": round(wall, 1), "engine_defaults": {"bucket_time_s": 60.0, "seq_time_s": 10.0},
           "bucket": {"status": b.status if b else None, "objective": b.objective if b else None, "gap": b.mip_gap if b else None,
                      "n_binaries": b.n_binaries if b else None, "n_vars": b.n_vars if b else None, "n_rows": b.n_rows if b else None},
           "plan_status": getattr(plan, "seq_status", None), "engine_problems": list(plan.problems)[:30], "n_engine_problems": len(plan.problems),
           "kpis": {k: v for k, v in (plan.kpis or {}).items() if isinstance(v, (int, float, str, type(None)))},
           "restricted_days": (plan.kpis or {}).get("restricted_days"), "checker": chk}
    json.dump(row, open(out, "w"), indent=1, default=str)
    print(json.dumps(row, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
