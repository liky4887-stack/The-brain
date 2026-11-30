"""Phase D: Dantzig-Wolfe column generation for the coupled cluster.

The user's architecture, exactly: parallel per-plant PRICING workers
(each solves its own bucket MIP with link prices) feed ONE master
problem. Two master forms, both linear:

  1. Restricted master LP (convexification form): one convexity row
     per plant + the shared-pool linking rows; columns = whole plant
     plans. Solved to convergence it attains the convexification
     bound, which EQUALS the Lagrangian dual bound (LP duality; the
     standard DW/LR equivalence, cf. docs/COUPLED-DESIGN.md). Unlike
     subgradient ascent it attains that bound exactly and certifies
     it (all reduced costs >= -tol). It is NOT a stronger bound than
     LR in theory; it is the same bound, reached exactly.
  2. Integer restricted master (one MIP, binary column selection):
     any incumbent is a FEASIBLE coupled plan = valid UB.

Honesty: per-iteration master values are NOT valid bounds until
convergence; the valid per-iteration lower bound recorded is the
Farley bound z_RMP + sum_p min(0, rc_p). If pricing hits the
iteration cap before convergence, lower_bound falls back to the last
Farley bound and status says NOT CONVERGED. Artificial columns keep
the restricted master feasible while the column pool is thin; a
master or integer master still using them is reported, never hidden.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .coupled import _base_objective, _plant_usage
from .two_level import solve_buckets, _recipe_data, _sku_data

# Master costs are multiplied by MASTER_COST_SCALE inside _solve_master and the
# objective and duals are scaled back: same solution, but the LP no longer
# mixes artificial costs 1e12 with column costs up to ~1e9 (measured: at
# pools 0.9 seed 0 iteration 178 all three HiGHS algorithms returned Status
# 15 'Unknown' unscaled; with scale 1e-4 the master is optimal, artificials 0).
MASTER_COST_SCALE = None   # None: derive from data = 1 / largest real column cost
# HiGHS feasibility tolerances for the master LP, on the SCALED problem
# (costs scaled to <= 1). The HiGHS default 1e-7 acts as an ABSOLUTE cost
# noise of ~1e-7 x largest column cost in original units (measured ~20-58
# on 1e8-scale columns: the restricted master, monotone in exact
# arithmetic, went UP).
MASTER_LP_TOL = 1e-10
BIGM_REL = 1e3       # artificial cost relative to the largest real cost
BIGM = 1e12          # artificial-column cost (real objectives ~1e8)
TOL = 1e-6


@dataclass
class DWResult:
    lower_bound: float | None          # converged LP bound, or last
                                       # Farley bound when capped
    upper_bound: float | None = None   # integer restricted master
    lb_series: list[float] = field(default_factory=list)   # Farley
    master_obj_at_stop: float | None = None  # primal master value, kept
    dual_bound_note: str = ""   # set only when DUAL_BOUND is on
    iter_times: list[float] = field(default_factory=list)
    ub_series: list[float] = field(default_factory=list)
    first_ub_s: float | None = None   # wall time of first valid plan
    master_series: list[float] = field(default_factory=list)
    iterations: int = 0
    columns_per_plant: list[int] = field(default_factory=list)
    converged: bool = False
    bound_certified: bool = False   # True only when the final pricing
                                    # round solved EVERY subproblem to
                                    # proven optimality: the converged
                                    # master value is then a certified
                                    # convexification bound. A
                                    # time-limited incumbent can fake
                                    # "no negative reduced cost", so
                                    # without this flag the value is a
                                    # measured number, not a bound.
    status: str = ""
    selected_qtys: list | None = None  # per-plant qty maps of the UB
    # integer master solve record (None until integer_master ran): the
    # solver status, gap, nodes and wall are reported, never dropped
    im_status: str | None = None
    im_gap: float | None = None
    im_nodes: int | None = None
    im_wall_s: float | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def proven_gap(self) -> float | None:
        if self.lower_bound is None or self.upper_bound is None:
            return None
        return (self.upper_bound - self.lower_bound) / \
            max(abs(self.upper_bound), 1e-9)


def _column(factory, hs, days, qty, inv0, weights):
    """(cost, usage_per_pool, qty) of one plant plan, all recomputed
    from the records."""
    from .coupled import _base_objective as base
    cost = base(factory, hs, days, qty, inv0, weights)
    mat, lab = _plant_usage(factory, qty)
    return {"cost": cost, "mat": mat, "lab": lab, "qty": qty}


def _proven_optimal(b) -> bool:
    """A bucket solve certifies pricing only when proven optimal (or
    trivially empty). A time-limit incumbent is a VALID COLUMN but
    proves nothing about the minimum reduced cost."""
    return b.objective is not None and \
        ("Optimal" in b.status or b.status == "no-demand")


# OPT-IN (default OFF, BRAIN_CG_MASTER_CHECK=1): after the restricted master
# LP, measure the most negative reduced cost over the master's OWN columns at
# the returned duals. For an optimal LP it is >= -MASTER_DUAL_TOL. MEASURED on
# seed 400012 with linking-M v3 (docs/SESSION-NOV29.md section 12): HiGHS with
# presolve returned status "optimal" with a column at -9.6e-5, and the same
# master re-solved with presolve off gave a lower objective and min reduced
# cost -9.5e-8. With the check on, a violation triggers one re-solve without
# presolve; the better result is used and the event is recorded in status.
import os as _os  # noqa: E402
MASTER_DUAL_CHECK = _os.environ.get("BRAIN_CG_MASTER_CHECK", "0") == "1"
MASTER_DUAL_TOL = 1e-6

# OPT-IN (default OFF, BRAIN_CG_DUAL_BOUND=1). When ON, the reported lower
# bound at a converged, exactly priced round is the Lagrangian bound
# L(u) = u.caps + sum_p min_plans(cost - u.usage)   (Luebbecke and Desrosiers
# 2005, eq. 16-18), computed from the returned duals u (<= 0) and the exact
# pricing objectives, NOT the primal master value `obj`. L(u) is a valid lower
# bound for ANY u <= 0, so it does not depend on HiGHS having solved the master
# to optimality (docs/CG-GAP-RESEARCH.md, candidate C1).
DUAL_BOUND = _os.environ.get("BRAIN_CG_DUAL_BOUND", "0") == "1"
DUAL_BOUND_SIGN_TOL = 1e-12


def lagrangian_bound(u, caps, priced_objectives):
    """L(u) = u.caps + sum of exactly priced plant minima of
    (cost - u.usage). Returns None if any u_r > DUAL_BOUND_SIGN_TOL (the
    pricing used u, a positive entry would make the formula not a bound for
    the <= rows), or if any priced objective is None. Never clips u: the
    pricing was done at the unclipped u."""
    if any(v is None for v in priced_objectives):
        return None
    if any(float(x) > DUAL_BOUND_SIGN_TOL for x in u):
        return None
    return float(sum(float(a) * float(b) for a, b in zip(u, caps))
                 + sum(float(v) for v in priced_objectives))


def _min_rc(res, c, A_ub, A_eq):
    import numpy as np
    rc = c - A_ub.T @ np.asarray(res.ineqlin.marginals) \
        - A_eq.T @ np.asarray(res.eqlin.marginals)
    return float(rc.min())


def _solve_master(colsets, pools, caps):
    """Restricted master LP. pools: ordered pool keys; caps: aligned.
    Returns (objective, link_duals (u_r <= 0), conv_duals (sigma_p),
    artificial_usage, status). scipy/HiGHS LP, sparse."""
    import numpy as np
    from scipy.optimize import linprog
    from scipy.sparse import lil_matrix
    n_pools = len(pools)
    n_plants = len(colsets)
    cols = []          # (plant or None, cost, usage vector)
    for p_i, cs in enumerate(colsets):
        for c in cs:
            cols.append((p_i, c["cost"],
                         np.array([c["mat"].get(k, 0.0) +
                                   c["lab"].get(k, 0.0)
                                   for k in pools])))
    art0 = len(cols)
    maxc = max([abs(cc) for _p, cc, _u in cols] + [1.0])
    scale = MASTER_COST_SCALE if MASTER_COST_SCALE else 1.0 / maxc
    big = BIGM if MASTER_COST_SCALE else BIGM_REL * maxc
    for r in range(n_pools):
        e = np.zeros(n_pools)
        e[r] = -1.0     # artificial = cap borrowing: usage - art <= cap
        cols.append((None, big, e))
    n = len(cols)
    c = np.array([cc for _p, cc, _u in cols]) * scale
    A_ub = lil_matrix((n_pools, n))
    for j, (_p, _cc, u) in enumerate(cols):
        for r in range(n_pools):
            if u[r]:
                A_ub[r, j] = u[r]
    A_eq = lil_matrix((n_plants, n))
    for j, (p_i, _cc, _u) in enumerate(cols):
        if p_i is not None:
            A_eq[p_i, j] = 1.0
    res = None
    # default HiGHS first; a numerical failure (observed: status 4
    # "model_status Unknown" late in CG with BIGM 1e12 next to costs
    # near 1e8) is retried with the other HiGHS algorithms. EVERY
    # attempt is recorded (method, status, message, seconds) together
    # with the master size at that moment, never silent.
    import time as _t
    size = (f"master size: {n_pools + n_plants} rows, {n} cols "
            f"({art0} real columns + {n_pools} artificial)")
    attempts = []
    for method in ("highs", "highs-ipm", "highs-ds"):
        t0 = _t.monotonic()
        res = linprog(c, A_ub=A_ub.tocsr(),
                      b_ub=np.array(caps, dtype=float),
                      A_eq=A_eq.tocsr(), b_eq=np.ones(n_plants),
                      bounds=(0.0, None), method=method,
                      options={"primal_feasibility_tolerance": MASTER_LP_TOL,
                               "dual_feasibility_tolerance": MASTER_LP_TOL}
                      if method != "highs-ipm" else
                      {"ipm_optimality_tolerance": MASTER_LP_TOL})
        attempts.append(f"{method}: status {res.status} "
                        f"({res.message}) {_t.monotonic() - t0:.2f}s")
        if res.status == 0:
            break
    dual_note = None
    if MASTER_DUAL_CHECK and res.status == 0:
        _A_ub, _A_eq = A_ub.tocsr(), A_eq.tocsr()
        rc0 = _min_rc(res, c, _A_ub, _A_eq) / scale
        if rc0 < -MASTER_DUAL_TOL:
            r2 = linprog(c, A_ub=_A_ub, b_ub=np.array(caps, dtype=float),
                         A_eq=_A_eq, b_eq=np.ones(n_plants),
                         bounds=(0.0, None), method="highs",
                         options={"primal_feasibility_tolerance": MASTER_LP_TOL,
                                  "dual_feasibility_tolerance": MASTER_LP_TOL,
                                  "presolve": False})
            rc1 = _min_rc(r2, c, _A_ub, _A_eq) / scale if r2.status == 0 \
                else None
            used = r2.status == 0 and rc1 > rc0
            dual_note = (f"dual check: min reduced cost {rc0:.3g} < "
                         f"-{MASTER_DUAL_TOL:g} with presolve; re-solve "
                         f"without presolve gave "
                         f"{'status ' + str(r2.status) if rc1 is None else format(rc1, '.3g')}"
                         f"{'; used' if used else '; NOT used'}")
            if used:
                res = r2
    first_msg = None if (len(attempts) == 1 and res.status == 0
                         and dual_note is None) else \
        "attempts: " + " | ".join(attempts) + f"; {size}" + \
        (f"; {dual_note}" if dual_note else "")
    if res.status != 0:
        return (None, None, None, None,
                f"master LP failed; retries highs-ipm/highs-ds also failed; "
                f"{first_msg}", None)
    u = np.asarray(res.ineqlin.marginals) / scale  # <= 0
    sigma = np.asarray(res.eqlin.marginals) / scale  # free
    art = float(res.x[art0:].sum())
    lam = np.asarray(res.x[:art0])             # column weights
    status = "optimal" if first_msg is None else \
        f"optimal after retry ({first_msg}; solved with {method})"
    return float(res.fun) / scale, u, sigma, art, status, lam


from ..guards.progress import DEFAULT_CG_PROGRESS_WINDOW  # noqa: E402


def column_generation(factories: list, horizon_start, days: int,
                      cap_min: float,
                      supplier_cap: dict[tuple[str, int], float],
                      labor_cap: dict[int, float] | None = None,
                      max_iter: int = 60, time_limit_s: float = 30.0,
                      inv0s: list | None = None, weights=None,
                      tol: float = TOL,
                      tol_rel: float = 0.0,
                      seed_qtys: list | None = None,
                      stab_alpha: float = 0.0,
                      exact_every: int = 5,
                      wall_s: float | None = None,
                      im_every: int = 0,
                      alloc_every: int = 0,
                      dive: bool = True,
                      progress_window: int | None = DEFAULT_CG_PROGRESS_WINDOW,
                      progress_rel_tol: float = 1e-9) -> DWResult:
    """Full CG loop: seed columns = uncoupled optima (or seed_qtys -
    e.g. a heuristic or monolithic coupled plan, one qty map per
    plant: warm start with an already-feasible coupled solution);
    each iteration solves the restricted master LP, prices every
    plant (the parallel worker step; sequential HERE, so wall = sum
    of plant solves per round - see docs/COUPLED-DESIGN.md), adds
    every negative reduced-cost column, stops when none price below
    -tol.

    Dual stabilization (Wentges smoothing): with stab_alpha in (0,1),
    pricing uses u_price = alpha*u_master + (1-alpha)*u_center; the
    center moves to u_master whenever the master objective improves.
    Columns from smoothed rounds are valid columns, but convergence
    and bounds are judged ONLY on exact rounds (priced at u_master):
    every exact_every-th round and the candidate-final round are
    priced exactly. The certificate rule is unchanged: an exact
    round certifies only if every subproblem is proven optimal."""
    from .two_level import DEFAULT_WEIGHTS
    weights = weights or DEFAULT_WEIGHTS
    labor_cap = labor_cap or {}
    inv0s = inv0s or [None] * len(factories)
    recipes = [_recipe_data(f) for f in factories]
    skus = [_sku_data(f) for f in factories]
    # mixed key types: (material, day) tuples and labor day
    # ints - order only needs determinism, not comparability
    pools = sorted(set(supplier_cap) | set(labor_cap), key=repr)
    caps = [supplier_cap.get(k, labor_cap.get(k)) for k in pools]
    res = DWResult(lower_bound=None)
    # seed: warm-start columns if given (one feasible coupled plan),
    # else uncoupled optima (u = 0)
    colsets: list[list[dict]] = []
    for p_i, f in enumerate(factories):
        if seed_qtys is not None and seed_qtys[p_i]:
            colsets.append([_column(f, horizon_start, days,
                                    seed_qtys[p_i], inv0s[p_i],
                                    weights)])
            continue
        b = solve_buckets(f, horizon_start, days, cap_min,
                          time_limit_s=time_limit_s,
                          inv0=inv0s[p_i])
        if b.objective is None:
            res.problems.append(f"seed plant {p_i}: bucket status "
                                f"{b.status!r}; plant skipped")
            colsets.append([])
            continue
        colsets.append([_column(f, horizon_start, days, b.qty,
                                inv0s[p_i], weights)])
    import time as _time
    t_start = _time.monotonic()
    u_center = None
    best_master = None
    force_exact_next = False
    next_alloc_it = 0
    _flat = None
    if progress_window:
        from ..guards.progress import FlatProgress
        _flat = FlatProgress(progress_window, progress_rel_tol,
                             False, "CG restricted-master objective")
    for it in range(max_iter):
        _it_t0 = _time.monotonic()
        obj, u, sigma, art, st, lam = _solve_master(colsets,
                                                      pools,
                                                      caps)
        if obj is None:
            res.problems.append(f"iter {it}: {st}")
            res.status = "master failed"
            break
        if st != "optimal":
            res.problems.append(f"iter {it}: {st}")
        if art > 1e-6:
            res.problems.append(f"iter {it}: master used artificial "
                                f"columns ({art:.3g}); column pool "
                                "does not yet span a feasible plan")
        res.master_series.append(obj)
        # pricing tolerance in ORIGINAL cost units (sigma and obj are scaled
        # back by _solve_master, so the master scaling does not change its
        # meaning). tol_rel > 0 adds a relative floor: pricing MIP objectives
        # are only accurate to ~1e-9 relative, so at costs near 1e8 an
        # absolute 1e-6 is below that noise and keeps admitting columns that
        # change nothing.
        tol_eff = max(tol, tol_rel * max(1.0, abs(obj)))
        if _flat is not None and _flat.update(obj):
            res.problems.append(f"iter {it}: {_flat.reason()}")
            res.status = "stalled: bound flat (progress guard)"
            break
        # Wentges stabilization: price at smoothed duals except on
        # exact rounds; move the center when the master improves.
        if u_center is None:
            u_center = u.copy()
        if best_master is None or obj < best_master - 1e-9:
            # minimization: the center moves when the master IMPROVES
            best_master = obj
            u_center = u.copy()
        at_master = (stab_alpha <= 0.0 or force_exact_next
                     or it % exact_every == 0)
        force_exact_next = False
        u_price = u if at_master else stab_alpha * u + \
            (1.0 - stab_alpha) * u_center
        if (alloc_every and at_master and art <= 1e-6
                and it >= next_alloc_it):
            # allocate-then-solve on the CURRENT master (colsets and
            # lam aligned - pricing below has not appended yet)
            at_cost, at_qtys, at_probs = allocate_solve(
                colsets, lam, factories, horizon_start, days,
                cap_min, inv0s=inv0s, weights=weights,
                time_limit_s=time_limit_s, pools=pools)
            res.problems.extend(at_probs)
            if at_cost is not None and not _ub_plan_valid(
                    res, at_qtys, factories, horizon_start, days,
                    cap_min, pools, caps, "allocate_solve"):
                at_cost = None
            if at_cost is not None and (
                    res.upper_bound is None
                    or at_cost < res.upper_bound - 1e-9):
                res.upper_bound = at_cost
                res.selected_qtys = at_qtys
                res.ub_series.append(at_cost)
                if res.first_ub_s is None:
                    res.first_ub_s = round(
                        _time.monotonic() - t_start, 2)
            next_alloc_it = it + alloc_every
            if dive:
                dv_cost, dv_qtys = diving_select(colsets, pools, caps)
                if dv_cost is not None and not _ub_plan_valid(
                        res, dv_qtys, factories, horizon_start, days,
                        cap_min, pools, caps, "diving"):
                    dv_cost = None
                if dv_cost is not None and (
                        res.upper_bound is None
                        or dv_cost < res.upper_bound - 1e-9):
                    res.upper_bound = dv_cost
                    res.selected_qtys = dv_qtys
                    res.ub_series.append(dv_cost)
                    if res.first_ub_s is None:
                        res.first_ub_s = round(
                            _time.monotonic() - t_start, 2)
        # price every plant (the worker step)
        new_cols = 0
        farley = obj
        priced_objs: list = []
        round_exact = True
        for p_i, f in enumerate(factories):
            # price only pools whose DAY matches t: a supplier pool
            # (material, day) or labor pool (day) binds production on
            # that day only
            per_day: dict[int, list[tuple[float, float]]] = {}
            for r_i, k in enumerate(pools):
                if k in supplier_cap:
                    mat, d0 = k
                    for s in skus[p_i]:
                        per = recipes[p_i].get(s, {}).get(mat, 0.0)
                        if per:
                            per_day.setdefault(d0, []).append(
                                (s, -u_price[r_i] * per))
                else:
                    for s in skus[p_i]:
                        rate = skus[p_i][s][0]
                        if rate:
                            per_day.setdefault(k, []).append(
                                (s, -u_price[r_i] / rate))
            extra: dict[tuple[str, int], float] = {}
            for t, entries in per_day.items():
                if not (0 <= t < days):
                    continue
                acc: dict[str, float] = {}
                for s, v in entries:
                    acc[s] = acc.get(s, 0.0) + v
                for s, v in acc.items():
                    if v:
                        extra[(s, t)] = v
            try:
                b = solve_buckets(f, horizon_start, days, cap_min,
                                  time_limit_s=time_limit_s,
                                  inv0=inv0s[p_i],
                                  unit_cost_extra=extra)
            except Exception as exc:
                # worker crash: recorded, round inexact, plant repriced
                # next round - recovery without duplicate columns
                res.problems.append(
                    f"iter {it} plant {p_i}: pricing worker CRASHED "
                    f"({type(exc).__name__}: {exc}); round inexact, "
                    "plant repriced next round")
                round_exact = False
                continue
            if b.objective is None:
                res.problems.append(f"iter {it} plant {p_i}: bucket "
                                    f"status {b.status!r}; priced "
                                    "column skipped")
                round_exact = False    # rc unknown for this plant
                continue
            if not _proven_optimal(b):
                res.problems.append(
                    f"iter {it} plant {p_i}: pricing NOT proven "
                    f"optimal ({b.status!r}); incumbent kept as a "
                    "valid column but this round certifies nothing")
                round_exact = False
            rc = b.objective - sigma[p_i]
            priced_objs.append(b.objective)
            farley += min(0.0, rc)
            if rc < -tol_eff:
                colsets[p_i].append(_column(f, horizon_start, days,
                                            b.qty, inv0s[p_i],
                                            weights))
                new_cols += 1
        # Farley bound is valid ONLY under exact pricing at the TRUE
        # master duals: rc from an incumbent upper-estimates the true
        # min reduced cost, which would overstate the bound; a
        # smoothed round's rc is not at u_master at all.
        lag = None
        if DUAL_BOUND and round_exact and at_master \
                and len(priced_objs) == len(factories):
            lag = lagrangian_bound(u, caps, priced_objs)
        res.lb_series.append(
            (lag if DUAL_BOUND and lag is not None else
             None if DUAL_BOUND else farley)
            if (round_exact and at_master) else None)
        res.master_obj_at_stop = obj
        res._lag_last = lag
        res.iter_times.append(round(_time.monotonic() - _it_t0, 3))
        res.iterations = it + 1
        if im_every and (it + 1) % im_every == 0:
            # periodic restricted integer master (primal side): the
            # pool refs live on res for the integer master to read
            res._colsets = colsets
            res._pools, res._caps = pools, caps
            res._cap_min = cap_min
            prev_ub = res.upper_bound
            integer_master(res, factories, horizon_start, days,
                           time_limit_s=time_limit_s)
            if (res.upper_bound is not None
                    and res.upper_bound != prev_ub):
                res.ub_series.append(res.upper_bound)
                if res.first_ub_s is None:
                    res.first_ub_s = round(
                        _time.monotonic() - t_start, 2)
        if (wall_s is not None
                and _time.monotonic() - t_start > wall_s):
            res.problems.append(f"iter {it}: wall budget "
                                f"{wall_s:.0f}s reached")
            break
        if new_cols == 0 and not at_master:
            # candidate convergence under smoothed pricing: re-price
            # at the true master duals before deciding
            force_exact_next = True
            continue
        if new_cols == 0:
            if round_exact and art > 1e-6:
                # converged only by borrowing capacity at BIGM: the pools
                # cannot be met by the column pool. NOT a certified bound.
                res.problems.append(f"iter {it}: converged_with_artificials "
                                    f"({art:.6g}): pools infeasible for the "
                                    "columns; not certified")
                res.status = ("stalled: converged_with_artificials - "
                              "bound NOT certified")
            elif round_exact:
                res.converged = True
                res.bound_certified = True
                res.lower_bound = obj   # certified convexification bd
                res.status = "converged (certified: exact pricing)"
                if DUAL_BOUND:
                    lag_f = getattr(res, "_lag_last", None)
                    import numpy as np
                    umax = float(np.max(u)) if len(u) else 0.0
                    if lag_f is None and umax > DUAL_BOUND_SIGN_TOL:
                        # candidate C1b: L(u) is a lower bound for ANY
                        # u <= 0 (Luebbecke and Desrosiers 2005, eq. 16-18).
                        # Clip the positive duals to 0 and price every
                        # plant EXACTLY at the clipped duals; never reuse
                        # the pricing done at the unclipped duals.
                        u_c = np.minimum(np.asarray(u, dtype=float), 0.0)
                        objs_c, exact_c = [], True
                        for p_c, f_c in enumerate(factories):
                            per_day_c: dict = {}
                            for r_c, k_c in enumerate(pools):
                                if k_c in supplier_cap:
                                    mat_c, d_c = k_c
                                    for s_c in skus[p_c]:
                                        per_c = recipes[p_c].get(
                                            s_c, {}).get(mat_c, 0.0)
                                        if per_c:
                                            per_day_c.setdefault(
                                                d_c, []).append(
                                                (s_c, -u_c[r_c] * per_c))
                                else:
                                    for s_c in skus[p_c]:
                                        rate_c = skus[p_c][s_c][0]
                                        if rate_c:
                                            per_day_c.setdefault(
                                                k_c, []).append(
                                                (s_c, -u_c[r_c] / rate_c))
                            extra_c: dict = {}
                            for t_c, ent_c in per_day_c.items():
                                if not (0 <= t_c < days):
                                    continue
                                acc_c: dict = {}
                                for s_c, v_c in ent_c:
                                    acc_c[s_c] = acc_c.get(s_c, 0.0) + v_c
                                for s_c, v_c in acc_c.items():
                                    if v_c:
                                        extra_c[(s_c, t_c)] = v_c
                            try:
                                b_c = solve_buckets(
                                    f_c, horizon_start, days, cap_min,
                                    time_limit_s=time_limit_s,
                                    inv0=inv0s[p_c],
                                    unit_cost_extra=extra_c)
                            except Exception:
                                exact_c = False
                                break
                            if b_c.objective is None or \
                                    not _proven_optimal(b_c):
                                exact_c = False
                                break
                            objs_c.append(b_c.objective)
                        if exact_c:
                            lag_f = lagrangian_bound(u_c, caps, objs_c)
                        res.dual_bound_note = (
                            f"max master dual {umax:.6g} > 0 (sign-"
                            f"infeasible); clipped to 0 and exactly "
                            f"re-priced; "
                            + ("pricing not proven exact"
                               if not exact_c else
                               f"L(u_clipped)={lag_f!r}")
                            + f"; master primal value {obj!r}")
                    if lag_f is None:
                        res.bound_certified = False
                        res.lower_bound = None
                        res.status = ("converged but dual bound not "
                                      "computable (u>0 and clipped "
                                      "re-pricing not proven exact, or "
                                      "inexact pricing): bound NOT "
                                      "certified")
                    else:
                        res.dual_bound_note = (res.dual_bound_note or (
                            f"dual bound L(u)={lag_f!r}; master primal "
                            f"value {obj!r}; difference "
                            f"{obj - lag_f:.6g}"))
                        res.lower_bound = lag_f
                        res.status = ("converged (certified: exact "
                                      "pricing, Lagrangian dual bound)")
            else:
                # no new columns but the no-column proof is not exact:
                # honest stop, NOT a certified convergence
                res.status = ("stalled: no new columns but final "
                              "pricing not proven exact - bound NOT "
                              "certified")
            break
    else:
        pass
    if not res.converged:
        certified = [v for v in res.lb_series if v is not None]
        if certified:
            res.lower_bound = max(certified)
            res.status = res.status or (
                f"NOT CONVERGED after {res.iterations} iterations; "
                "reporting best CERTIFIED Farley bound")
        elif res.lb_series:
            res.lower_bound = None
            res.status = res.status or (
                f"NOT CONVERGED after {res.iterations} iterations and "
                "no pricing round was exact - NO valid lower bound")
    res.columns_per_plant = [len(cs) for cs in colsets]
    res._colsets = colsets          # internal: for the integer master
    res._pools, res._caps = pools, caps
    res._cap_min = cap_min
    from ..guards.invariants import dw_bound_findings, enforce
    res.problems.extend(x for x in enforce(dw_bound_findings(res),
                                           "column_generation")
                        if x not in res.problems)
    return res


def diving_select(colsets, pools, caps, max_rounds: int = 200):
    """Diving: restricted master LP; fix the plant column whose LP
    weight is closest to 1; re-solve; repeat until every plant is
    fixed to one column. A fixed plant is represented by a singleton
    colset (convexity forces lambda=1). Returns (total_cost,
    selected_per_plant) when the final master needs NO artificial
    columns (a feasible coupled plan => valid UB), else (None, None).
    LP solves only - no per-plant MIP re-solves."""
    cur = [list(cs) for cs in colsets]
    for _ in range(min(max_rounds, len(cur))):
        obj, u, sigma, art, st, lam = _solve_master(cur, pools, caps)
        if obj is None:
            return None, None
        # all plants already fixed?
        if all(len(cs) == 1 for cs in cur):
            if art <= 1e-6:
                total = sum(cs[0]["cost"] for cs in cur)
                return total, [cs[0]["qty"] for cs in cur]
            return None, None
        # dive on the non-fixed plant column with lambda closest to 1
        best = None   # (1 - lam, plant, column_index)
        idx = 0
        for p_i, cs in enumerate(cur):
            for j, c in enumerate(cs):
                w = float(lam[idx])
                idx += 1
                if len(cs) <= 1:
                    continue
                score = abs(1.0 - w)
                if best is None or score < best[0]:
                    best = (score, p_i, j)
        if best is None:
            return None, None
        _sc, p_i, j = best
        cur[p_i] = [cur[p_i][j]]
    return None, None


def _ub_plan_valid(res, qtys, factories, horizon_start, days, cap_min,
                   pools, caps, source) -> bool:
    """Gate EVERY upper-bound write: the plan must pass the independent
    coupled validator (shared pools included). Failures are loud: a
    problem line is recorded and the plan is NOT used as a UB."""
    from .coupled import validate_coupled_plan
    if cap_min is None:
        cap_min = getattr(res, "_cap_min", None)
    sup = {k: c for k, c in zip(pools, caps) if isinstance(k, tuple)}
    lab = {k: c for k, c in zip(pools, caps) if not isinstance(k, tuple)}
    probs, _k = validate_coupled_plan(factories, qtys, horizon_start,
                                      days, cap_min, supplier_cap=sup,
                                      labor_cap=lab)
    if probs:
        res.problems.append(
            f"{source}: candidate UB plan REJECTED by the independent "
            f"validator ({len(probs)} problems, first: {probs[0]}); "
            "UB not updated")
        return False
    return True


def allocate_solve(colsets, lam, factories, horizon_start, days,
                   cap_min, inv0s=None, weights=None,
                   time_limit_s=30.0, pools=None):
    """Allocate-then-solve-exactly (primal heuristic): take each
    plant's share of every shared pool from the master LP convex
    combination (share_p[r] = sum_c lam_c * usage_c[r]), then solve
    each plant ALONE with its shares as hard limits. The union is a
    feasible coupled plan because sum_p share_p[r] <= cap[r] in the
    master; each per-plant solve re-optimizes within its allowance,
    so the total is a valid UB no worse than the master combination.
    Returns (total_cost, qtys, problems)."""
    from .two_level import solve_buckets
    inv0s = inv0s or [None] * len(factories)
    shares = [dict() for _ in factories]
    idx = 0
    for p_i, cs in enumerate(colsets):
        for c in cs:
            w = float(lam[idx])
            idx += 1
            if w <= 1e-9:
                continue
            for k, v in c["mat"].items():
                shares[p_i][k] = shares[p_i].get(k, 0.0) + w * v
            for k, v in c["lab"].items():
                shares[p_i][k] = shares[p_i].get(k, 0.0) + w * v
    # A pool a plant's columns never touch has share 0, NOT "no limit":
    # omitting the key left that plant unconstrained and the union
    # exceeded the shared cap (known failure f7ca2901b4bd)
    for k in (pools or ()):
        for sh in shares:
            sh.setdefault(k, 0.0)
    total = 0.0
    qtys = []
    problems = []
    for p_i, f in enumerate(factories):
        mat_cap = {k: v for k, v in shares[p_i].items()
                   if isinstance(k, tuple)}
        lab_cap = {k: v for k, v in shares[p_i].items()
                   if not isinstance(k, tuple)}
        b = solve_buckets(f, horizon_start, days, cap_min,
                          time_limit_s=time_limit_s,
                          inv0=inv0s[p_i], mat_cap=mat_cap,
                          lab_cap=lab_cap)
        if b.objective is None:
            problems.append(f"allocate_solve plant {p_i}: bucket "
                            f"status {b.status!r}")
            return None, None, problems
        total += b.objective
        qtys.append(b.qty)
    return total, qtys, problems


def integer_master(dw: DWResult, factories: list, horizon_start,
                   days: int, weights=None,
                   time_limit_s: float = 120.0) -> DWResult:
    """ONE integer restricted master over the generated columns:
    binary lambda, one column per plant. Any incumbent whose
    artificial usage is zero is a FEASIBLE coupled plan: its cost is
    a valid UB, recomputed here from the records. Mutates and returns
    dw."""
    import numpy as np
    from scipy.sparse import lil_matrix
    from ..solvers.highs_mip import MIP, solve_mip
    colsets = dw._colsets
    pools, caps = dw._pools, dw._caps
    n_pools, n_plants = len(pools), len(colsets)
    cols = []
    for p_i, cs in enumerate(colsets):
        for c in cs:
            cols.append((p_i, c["cost"],
                         np.array([c["mat"].get(k, 0.0) +
                                   c["lab"].get(k, 0.0)
                                   for k in pools])))
    art0 = len(cols)
    for r in range(n_pools):
        e = np.zeros(n_pools)
        e[r] = -1.0     # artificial = cap borrowing: usage - art <= cap
        cols.append((None, BIGM, e))
    n = len(cols)
    A = lil_matrix((n_pools + n_plants, n))
    for j, (p_i, _cc, u) in enumerate(cols):
        for r in range(n_pools):
            if u[r]:
                A[r, j] = u[r]
        if p_i is not None:
            A[n_pools + p_i, j] = 1.0
    sense = tuple(["L"] * n_pools + ["E"] * n_plants)
    rhs = np.concatenate([np.array(caps, dtype=float),
                          np.ones(n_plants)])
    c = np.array([cc for _p, cc, _u in cols])
    mip = MIP("dw-integer-master", c, A.tocsr(), sense, rhs,
              np.zeros(n), np.ones(n), np.ones(n))
    import time as _t_im
    _t0 = _t_im.monotonic()
    sol = solve_mip(mip, time_limit_s=time_limit_s)
    dw.im_wall_s = round(_t_im.monotonic() - _t0, 3)
    dw.im_status = str(sol["status"])
    dw.im_gap = sol.get("gap")
    dw.im_nodes = sol.get("node_count")
    if sol["x"] is None:
        dw.problems.append(f"integer master: status "
                           f"{sol['status']!r}; no incumbent, UB "
                           "stays UNKNOWN")
        return dw
    x = sol["x"]
    if x[art0:].sum() > 1e-6:
        dw.problems.append("integer master incumbent uses artificial "
                           "columns: not a feasible coupled plan, UB "
                           "stays UNKNOWN")
        return dw
    # recompute the UB from the selected columns, records-side
    total = 0.0
    selected = []
    for p_i, cs in enumerate(colsets):
        pick = next((j for j in range(len(cs))
                     if cols[sum(len(c) for c in colsets[:p_i]) + j][0]
                     == p_i and x[sum(len(c) for c in colsets[:p_i])
                                  + j] > 0.5), None)
        if pick is None:
            dw.problems.append(f"integer master: plant {p_i} has no "
                               "selected column; UB stays UNKNOWN")
            return dw
        total += cs[pick]["cost"]
        selected.append(cs[pick]["qty"])
    if not _ub_plan_valid(dw, selected, factories, horizon_start, days,
                          None, pools, caps, "integer_master"):
        return dw
    if dw.upper_bound is None or total < dw.upper_bound - 1e-9:
        dw.upper_bound = total
        dw.selected_qtys = selected
    # a worse integer-master incumbent never displaces a better UB
    # found by another primal path (e.g. allocate_solve)
    from ..guards.invariants import dw_bound_findings, enforce
    dw.problems.extend(x for x in enforce(dw_bound_findings(dw),
                                          "integer_master")
                       if x not in dw.problems)
    return dw
