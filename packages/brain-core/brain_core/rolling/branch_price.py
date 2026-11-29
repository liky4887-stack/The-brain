"""Branch-and-price over the coupled Dantzig-Wolfe master (LABELLED TEST).

Master: one column per plant plan, pool rows (usage <= cap) plus one
convexity row per plant; no demand-cover row (lateness is inside the
column cost). A 0-1 coupled plan is one column per plant.

Branching (fixed by the user before the first result, not to be changed
before it): on the SETUP BINARY y[plant, sku, day] of the plant with the
most fractional aggregated setup value
    zbar[p, s, t] = sum_k lambda_k * z_k(s, t),   z_k(s, t) = 1 iff the
column's plan produces sku s on day t (qty > 1e-6).
The plant and the (s, t) are the ones with zbar closest to 0.5. A child
fixes y = 0 (no production of s on t) or y = 1 (at least 1 unit of s on
t) in that plant's pricing MIP and drops that plant's columns that do not
agree. Child order: the nearer value first (zbar >= 0.5 -> y = 1 first).
Depth first.

Leaf: when every zbar is integral the convex combination of each
plant's columns shares one setup pattern; for a fixed pattern the plant
polytope is convex, so the aggregated plan xbar = sum lambda_k x_k is a
valid plant plan. It is gated by the independent coupled validator and
its cost is recomputed from the records; only such a plan is an incumbent.

Bounds: a node LP is the CG master over the columns consistent with its
fixings, priced exactly (every pricing MIP proven optimal) until no
column has reduced cost < -tol. Node bound = converged master objective
(certified) or the best exact-round Farley bound (artificials 0).
A node whose converged master still needs artificial pool borrowing with
exact pricing is infeasible. A node whose pricing was not exact keeps the
parent bound and is counted as uncertified. The global lower bound is the
minimum over open, bound-pruned and leaf nodes, so it is rigorous when
every node is certified.

Exit texts: time or node limit without incumbent -> "no solution found
within limit" (never "infeasible"). "Infeasible" is written only when the
whole tree was exhausted with every node certified.
"""
from __future__ import annotations

import time as _time
from dataclasses import dataclass, field

from .coupled import _base_objective
from .coupled_dw import (TOL, _column, _proven_optimal, _recipe_data,
                         _sku_data, _solve_master, _ub_plan_valid,
                         column_generation)
from .two_level import solve_buckets

FRAC_TOL = 1e-6


@dataclass
class BPResult:
    status: str = ""
    upper_bound: float | None = None
    lower_bound: float | None = None
    gap: float | None = None
    nodes: int = 0
    first_incumbent: dict | None = None   # {node, wall_s, value}
    incumbent_qtys: list | None = None
    root_lp: float | None = None
    root_certified: bool = False
    root_frac_max: float | None = None
    uncertified_nodes: int = 0
    node_log: list = field(default_factory=list)
    problems: list = field(default_factory=list)
    wall_s: float = 0.0
    columns_total: int = 0
    int_violation: float | None = None    # max setup-binary fractionality of the incumbent
    lam_frac_max: float | None = None
    open_nodes_at_end: int = 0
    open_ub_minus_lb: list | None = None   # [min, max] of ub - lb over open nodes


def _z(col) -> frozenset:
    z = col.get("_z")
    if z is None:
        z = frozenset((s, t) for (s, t, _l), q in col["qty"].items()
                      if q > 1e-6)
        col["_z"] = z
    return z


def _sig(col):
    sg = col.get("_sig")
    if sg is None:
        sg = tuple(sorted((k, round(v, 6)) for k, v in col["qty"].items()))
        col["_sig"] = sg
    return sg


def _consistent(col, fix: dict) -> bool:
    z = _z(col)
    return all(((k in z) == bool(v)) for k, v in fix.items())


def _link_extra(p_i, pools, supplier_cap, skus, recipes, u, days):
    """Per-(sku, day) price from the pool duals; same construction as
    column_generation's pricing step."""
    per_day: dict[int, list] = {}
    for r_i, k in enumerate(pools):
        if k in supplier_cap:
            mat, d0 = k
            for s in skus[p_i]:
                per = recipes[p_i].get(s, {}).get(mat, 0.0)
                if per:
                    per_day.setdefault(d0, []).append((s, -u[r_i] * per))
        else:
            for s in skus[p_i]:
                rate = skus[p_i][s][0]
                if rate:
                    per_day.setdefault(k, []).append((s, -u[r_i] / rate))
    extra = {}
    for t, entries in per_day.items():
        if not (0 <= t < days):
            continue
        acc: dict = {}
        for s, v in entries:
            acc[s] = acc.get(s, 0.0) + v
        for s, v in acc.items():
            if v:
                extra[(s, t)] = v
    return extra


def _infeasible_status(b) -> bool:
    return b.objective is None and "nfeasible" in (b.status or "")


def node_lp(factories, hs, days, cap_min, supplier_cap, pools, caps, pool,
            fixes, weights, inv0s, time_limit_s, deadline, max_iter=200,
            tol_rel=1e-9):
    """Column generation at one node. `pool` (list per plant of columns)
    is the global column pool and grows. Returns a dict:
    status in {converged, infeasible, wall, failed}, lp, lb, certified,
    sets, lam, art, iters, new_cols."""
    recipes = [_recipe_data(f) for f in factories]
    skus = [_sku_data(f) for f in factories]
    n_p = len(factories)
    new_total = 0
    # seed plants that have no consistent column: price at zero duals
    def price(p_i, extra):
        return solve_buckets(factories[p_i], hs, days, cap_min,
                             time_limit_s=time_limit_s, inv0=inv0s[p_i],
                             weights=weights, unit_cost_extra=extra or None,
                             y_fix=fixes[p_i] or None)
    for p_i in range(n_p):
        if not any(_consistent(c, fixes[p_i]) for c in pool[p_i]):
            b = price(p_i, {})
            if _infeasible_status(b):
                return {"status": "infeasible", "why": f"plant {p_i} "
                        "pricing infeasible under the fixings",
                        "iters": 0, "new_cols": new_total}
            if b.objective is None:
                return {"status": "failed", "why": f"plant {p_i} seed "
                        f"pricing status {b.status!r}", "iters": 0,
                        "new_cols": new_total}
            pool[p_i].append(_column(factories[p_i], hs, days, b.qty,
                                     inv0s[p_i], weights))
            new_total += 1
    farley_best = None
    it = 0
    trace = []
    dups = 0
    while True:
        sets = [[c for c in pool[p] if _consistent(c, fixes[p])]
                for p in range(n_p)]
        obj, u, sigma, art, st, lam = _solve_master(sets, pools, caps)
        if obj is None:
            return {"status": "failed", "why": f"master: {st}",
                    "iters": it, "new_cols": new_total}
        if _time.monotonic() > deadline:
            return {"status": "wall", "iters": it, "new_cols": new_total,
                    "lb": farley_best}
        exact = True
        new = 0
        farley = obj
        rcs = []
        for p_i in range(n_p):
            extra = _link_extra(p_i, pools, supplier_cap, skus, recipes,
                                u, days)
            b = price(p_i, extra)
            if _infeasible_status(b):
                return {"status": "infeasible", "why": f"plant {p_i} "
                        "pricing infeasible under the fixings",
                        "iters": it + 1, "new_cols": new_total}
            if b.objective is None:
                exact = False
                continue
            if not _proven_optimal(b):
                exact = False
            rc = b.objective - sigma[p_i]
            rcs.append(round(rc, 6))
            farley += min(0.0, rc)
            if rc < -max(TOL, tol_rel * max(1.0, abs(obj))):
                col = _column(factories[p_i], hs, days, b.qty,
                              inv0s[p_i], weights)
                if not _consistent(col, fixes[p_i]):
                    # would be a silent branch violation: record loudly
                    return {"status": "failed", "why": f"plant {p_i} priced "
                            "a column that violates its own fixings",
                            "iters": it + 1, "new_cols": new_total}
                if any(_sig(c) == _sig(col) for c in sets[p_i]):
                    # a column already in the master cannot truly price
                    # negative: the pricing MIP tolerance (about 1e-9
                    # relative) produced it. Counted, not added, so a
                    # node cannot loop on one column.
                    dups += 1
                    continue
                pool[p_i].append(col)
                new += 1
        new_total += new
        it += 1
        trace.append((round(obj, 6), round(art, 6), rcs, new))
        if exact and art <= 1e-6:
            farley_best = farley if farley_best is None else \
                max(farley_best, farley)
        if new == 0:
            if exact and art > 1e-6:
                return {"status": "infeasible", "why": "converged with "
                        f"artificial {art:.4g} under exact pricing",
                        "iters": it, "new_cols": new_total}
            return {"status": "converged", "lp": obj, "lam": lam,
                    "dups": dups,
                    "sets": sets, "art": art, "certified": bool(exact),
                    "lb": obj if exact else farley_best,
                    "iters": it, "new_cols": new_total}
        if it >= max_iter:
            return {"status": "wall", "iters": it, "new_cols": new_total,
                    "lb": farley_best, "why": "max_iter",
                    "trace": trace[-12:]}


PRUNE_TOL_ABS = 1e-9


def _prunable(lb, ub, rel_gap) -> bool:
    """A node is closed when its bound reaches the incumbent (within the
    gap). Applied after a node LP AND when a node is popped with the bound
    it inherited from its parent: measured on the 0.9 gate row, 162 open
    nodes all had inherited bound > incumbent but were still solved one by
    one until the wall limit."""
    if ub is None or lb is None:
        return False
    return lb >= ub * (1.0 - rel_gap) - PRUNE_TOL_ABS


def _zbar(sets, lam):
    out = []
    idx = 0
    for cs in sets:
        zb: dict = {}
        for c in cs:
            w = float(lam[idx])
            idx += 1
            if w <= 1e-12:
                continue
            for k in _z(c):
                zb[k] = zb.get(k, 0.0) + w
        out.append(zb)
    return out


def _most_fractional(zbars):
    best = None   # (frac, plant, key, value)
    for p_i, zb in enumerate(zbars):
        for k, v in sorted(zb.items()):
            fr = min(v, 1.0 - v)
            if fr > FRAC_TOL and (best is None or fr > best[0] + 1e-12):
                best = (fr, p_i, k, v)
    return best


def _aggregate(sets, lam):
    qtys = []
    idx = 0
    for cs in sets:
        q: dict = {}
        for c in cs:
            w = float(lam[idx])
            idx += 1
            if w <= 1e-12:
                continue
            for k, v in c["qty"].items():
                q[k] = q.get(k, 0.0) + w * v
        qtys.append(q)
    return qtys


def _probe_candidates(factories, hs, days, cap_min, supplier_cap, pools,
                      caps, pool, fixes, weights, inv0s, time_limit_s,
                      tol_rel, zbars, lp, probe, chosen):
    cands = []
    for p_i, zb in enumerate(zbars):
        for k, v in sorted(zb.items()):
            fr = min(v, 1.0 - v)
            if fr > FRAC_TOL:
                cands.append((fr, p_i, k, v))
    cands.sort(key=lambda c: (-c[0], c[1], c[2]))
    k_top = probe.get("k_top", 5)
    sel = cands[:k_top]
    rest = cands[k_top:]
    n_sp = min(probe.get("k_spread", 3), len(rest))
    if n_sp:
        step = len(rest) / n_sp
        sel += [rest[int(i * step)] for i in range(n_sp)]
    out = []
    for fr, p_i, k, v in sel:
        row = {"plant": p_i, "sku": k[0], "day": k[1], "zbar": round(v, 6),
               "frac": round(fr, 6), "is_chosen": (p_i, k) == chosen,
               "children": {}}
        for val in (0, 1):
            fx = [dict(d) for d in fixes]
            fx[p_i][k] = val
            cp = [list(c) for c in pool]
            r = node_lp(factories, hs, days, cap_min, supplier_cap, pools,
                        caps, cp, fx, weights, inv0s, time_limit_s,
                        _time.monotonic() + probe.get("per_child_s", 60.0),
                        tol_rel=tol_rel)
            ch = {"status": r["status"], "certified": r.get("certified")}
            if r["status"] == "converged":
                ch["lp"] = r["lp"]
                ch["move"] = r["lp"] - lp
                ch["art"] = r["art"]
            row["children"][str(val)] = ch
        out.append(row)
    return out


def branch_and_price(factories, hs, days, cap_min, supplier_cap,
                     labor_cap=None, weights=None, wall_s=600.0,
                     rel_gap=0.01, max_nodes=10 ** 9, time_limit_s=30.0,
                     root_dw=None, root_kwargs=None, inv0s=None,
                     tol_rel=1e-9, node_select="dfs", probe=None):
    """See the module docstring. root_dw: an already converged
    column_generation result to reuse as the root column pool (its
    columns are valid for every node whose fixings they satisfy)."""
    from .two_level import DEFAULT_WEIGHTS
    weights = weights or DEFAULT_WEIGHTS
    labor_cap = labor_cap or {}
    inv0s = inv0s or [None] * len(factories)
    out = BPResult()
    t_all = _time.monotonic()
    if root_dw is None:
        root_dw = column_generation(factories, hs, days, cap_min,
                                    supplier_cap, labor_cap,
                                    weights=weights,
                                    time_limit_s=time_limit_s,
                                    **(root_kwargs or {}))
    pools, caps = root_dw._pools, root_dw._caps
    pool = [list(cs) for cs in root_dw._colsets]
    out.root_certified = bool(root_dw.bound_certified)
    out.root_lp = root_dw.lower_bound
    t0 = _time.monotonic()
    deadline = t0 + wall_s
    n_p = len(factories)
    ub = None
    lbs_closed: list[float] = []     # lbs of leaf / bound-pruned nodes
    # stack items: (fixes list-of-dict, parent_lb, depth, label)
    stack = [([{} for _ in range(n_p)], None, 0, "root", None, None)]
    node_id = 0
    exhausted = True
    limit_reason = None
    while stack:
        if _time.monotonic() > deadline:
            exhausted = False
            limit_reason = f"wall limit {wall_s:.0f}s"
            break
        if node_id >= max_nodes:
            exhausted = False
            limit_reason = f"node limit {max_nodes}"
            break
        if node_select == "best":
            # LABELLED VARIANT (not the design's depth first): open node
            # with the smallest valid bound; ties -> deeper first
            k = min(range(len(stack)), key=lambda i: (
                stack[i][1] if stack[i][1] is not None else -1e300,
                -stack[i][2]))
            stack[k], stack[-1] = stack[-1], stack[k]
        fixes, parent_lb, depth, label, parent_lp, bmeta = stack.pop()
        if _prunable(parent_lb, ub, rel_gap):
            node_id += 1
            out.node_log.append({"node": node_id, "depth": depth,
                                 "branch": label, "status": "not solved",
                                 "closed": "pruned at pop by inherited bound",
                                 "parent_lb": parent_lb})
            lbs_closed.append(parent_lb)
            continue
        node_id += 1
        tn = _time.monotonic()
        r = node_lp(factories, hs, days, cap_min, supplier_cap, pools, caps,
                    pool, fixes, weights, inv0s, time_limit_s, deadline,
                    tol_rel=tol_rel)
        rec = {"node": node_id, "depth": depth, "branch": label,
               "status": r["status"], "iters": r.get("iters"),
               "new_cols": r.get("new_cols"),
               "wall_s": round(_time.monotonic() - tn, 2),
               "parent_lb": parent_lb}
        if r["status"] == "infeasible":
            rec["why"] = r.get("why")
            out.node_log.append(rec)
            continue
        if r["status"] in ("failed", "wall"):
            rec["why"] = r.get("why")
            rec["trace_tail"] = r.get("trace")
            rec["lb"] = r.get("lb") if r.get("lb") is not None else parent_lb
            out.node_log.append(rec)
            out.problems.append(f"node {node_id}: {r['status']} "
                                f"{r.get('why', '')}")
            out.uncertified_nodes += 1
            # an unfinished node stays OPEN with its best valid bound
            stack.append((fixes, rec["lb"], depth, label, parent_lp, bmeta))
            exhausted = False
            limit_reason = ("wall limit inside node" if r["status"] == "wall"
                            else f"node failure: {r.get('why')}")
            break
        lp, lb, cert = r["lp"], r["lb"], r["certified"]
        if not cert:
            out.uncertified_nodes += 1
            lb = parent_lb if parent_lb is not None else lb
        if parent_lb is not None and lb is not None:
            lb = max(lb, parent_lb)
        if bmeta is not None:
            # INSTRUMENTATION ONLY: bound movement of the real child
            rec["branch_meta"] = bmeta
            rec["parent_lp"] = parent_lp
            rec["lp_move_vs_parent"] = (lp - parent_lp
                                        if parent_lp is not None else None)
        rec.update({"lp": lp, "lb": lb, "certified": cert,
                    "duplicate_column_events": r.get("dups", 0),
                    "art": r["art"]})
        zbars = _zbar(r["sets"], r["lam"])
        mf = _most_fractional(zbars)
        rec["frac_max"] = mf[0] if mf else 0.0
        rec["n_cols"] = [len(s) for s in r["sets"]]
        if node_id == 1:
            out.root_frac_max = rec["frac_max"]
        if _prunable(lb, ub, rel_gap):
            rec["closed"] = "pruned by bound"
            out.node_log.append(rec)
            lbs_closed.append(lb)
            continue
        if mf is None:
            # leaf: aggregated plan, validated, cost from records
            qtys = _aggregate(r["sets"], r["lam"])
            cost = sum(_base_objective(f, hs, days, q, inv0s[i], weights)
                       for i, (f, q) in enumerate(zip(factories, qtys)))
            ok = _ub_plan_valid(out, qtys, factories, hs, days, cap_min,
                                pools, caps, f"leaf node {node_id}")
            rec["leaf_cost"] = cost
            rec["leaf_valid"] = ok
            rec["closed"] = "leaf"
            out.node_log.append(rec)
            if not ok or r["art"] > 1e-6:
                out.problems.append(f"node {node_id}: integral leaf "
                                    "rejected (validator or artificial)")
                out.uncertified_nodes += 1
                lbs_closed.append(lb if lb is not None else lp)
                continue
            lbs_closed.append(cost)
            if ub is None or cost < ub - 1e-9:
                ub = cost
                out.incumbent_qtys = qtys
                # setup pattern integral at a leaf (zbar within 1e-6);
                # the column weights themselves may stay fractional
                out.int_violation = 0.0
                out.lam_frac_max = max(
                    [min(float(w), 1.0 - float(w)) for w in r["lam"]
                     if w > 1e-12] + [0.0])
                if out.first_incumbent is None:
                    out.first_incumbent = {
                        "node": node_id, "value": cost,
                        "wall_s": round(_time.monotonic() - t0, 2)}
            continue
        _fr, p_i, key, val = mf
        rec["branch_on"] = {"plant": p_i, "sku": key[0], "day": key[1],
                            "zbar": round(val, 6)}
        if probe and node_id <= probe.get("max_nodes", 0):
            # INSTRUMENTATION ONLY. Child LPs of candidate variables are
            # solved on COPIES of the column pool and do not touch the
            # search state; the probe time is added to the deadline so the
            # search keeps its full wall budget.
            tp = _time.monotonic()
            rec["probes"] = _probe_candidates(
                factories, hs, days, cap_min, supplier_cap, pools, caps,
                pool, fixes, weights, inv0s, time_limit_s, tol_rel, zbars,
                lp, probe, (p_i, key))
            deadline += _time.monotonic() - tp
            rec["probe_wall_s"] = round(_time.monotonic() - tp, 2)
        out.node_log.append(rec)
        first = 1 if val >= 0.5 else 0
        children = []
        for v in (first, 1 - first):
            fx = [dict(d) for d in fixes]
            fx[p_i][key] = v
            children.append((fx, lb, depth + 1,
                             f"plant {p_i} y[{key[0]},{key[1]}]={v}",
                             lp, {"plant": p_i, "sku": key[0],
                                  "day": key[1], "value": v}))
        # depth first: the preferred child is popped first
        stack.extend(reversed(children))
    out.nodes = node_id
    out.wall_s = round(_time.monotonic() - t0, 2)
    out.columns_total = sum(len(c) for c in pool)
    out.upper_bound = ub
    out.open_nodes_at_end = len(stack)
    if ub is not None and stack:
        d = [ub - x[1] for x in stack if x[1] is not None]
        out.open_ub_minus_lb = [min(d), max(d)] if d else None
    open_lbs = [x[1] for x in stack if x[1] is not None]
    cands = open_lbs + lbs_closed
    if cands:
        out.lower_bound = min(cands + ([ub] if ub is not None else []))
    if ub is not None and out.lower_bound is not None:
        out.gap = (ub - out.lower_bound) / max(abs(ub), 1e-9)
    if exhausted:
        if ub is not None:
            out.status = ("tree exhausted: incumbent proven within the "
                          f"{rel_gap:.0%} gap"
                          if out.uncertified_nodes == 0 else
                          "tree exhausted with UNCERTIFIED nodes: "
                          "optimality NOT proven")
        elif out.uncertified_nodes == 0:
            out.status = ("infeasible: tree exhausted, every node "
                          "certified, no 0-1 plan in the branched space")
        else:
            out.status = ("tree exhausted with UNCERTIFIED nodes, no "
                          "solution found (infeasibility NOT proven)")
    elif ub is None:
        out.status = f"no solution found within limit ({limit_reason})"
    elif out.gap is not None:
        out.status = (f"incumbent found, not proven within limit "
                      f"({limit_reason}); gap {out.gap:.4%}")
    else:
        out.status = f"incumbent found within limit ({limit_reason})"
    return out
